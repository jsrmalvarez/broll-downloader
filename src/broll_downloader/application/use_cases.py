"""Application use cases — orchestrates ports; no I/O details."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Sequence

from broll_downloader.domain.models import (
    DownloadEvent,
    DownloadEventKind,
    DownloadJob,
    DownloadStatus,
    Resolution,
    SearchQuery,
    Settings,
    Video,
    VideoInfo,
)
from broll_downloader.ports.browser import BrowserOpener
from broll_downloader.ports.download import VideoDownloader
from broll_downloader.ports.media import MediaAnalyzer
from broll_downloader.ports.search import SearchProgress, VideoSearchPort
from broll_downloader.ports.settings import SettingsStore

SleepFn = Callable[[float], None]


class BrollService:
    """Facade exposing all MVP use cases."""

    def __init__(
        self,
        search: VideoSearchPort,
        downloader: VideoDownloader,
        media: MediaAnalyzer,
        settings_store: SettingsStore,
        browser: BrowserOpener,
        sleep: SleepFn = __import__("time").sleep,
    ) -> None:
        self._search = search
        self._downloader = downloader
        self._media = media
        self._settings_store = settings_store
        self._browser = browser
        self._sleep = sleep
        self._catalog: Dict[str, Video] = {}
        self._marked: Dict[str, Video] = {}
        self._jobs: Dict[str, DownloadJob] = {}
        self._downloaded_paths: Dict[str, Path] = {}

    # --- settings ---

    def get_settings(self) -> Settings:
        return self._settings_store.load()

    def update_settings(
        self,
        *,
        download_folder: Optional[str | Path] = None,
        min_resolution: Optional[str | int | Resolution] = None,
        pause_between_downloads_seconds: Optional[float] = None,
        mock_mode: Optional[bool] = None,
    ) -> Settings:
        settings = self._settings_store.load()
        if download_folder is not None:
            settings.download_folder = Path(download_folder).expanduser()
        if min_resolution is not None:
            if isinstance(min_resolution, Resolution):
                settings.min_resolution = min_resolution
            else:
                settings.min_resolution = Resolution.parse(min_resolution)
        if pause_between_downloads_seconds is not None:
            settings.platform.pause_between_downloads_seconds = float(
                pause_between_downloads_seconds
            )
        if mock_mode is not None:
            settings.mock_mode = mock_mode
        self._settings_store.save(settings)
        return settings

    # --- search / mark ---

    def search_videos(
        self,
        text: str,
        platform: str = "vecteezy",
        on_progress: SearchProgress | None = None,
    ) -> List[Video]:
        settings = self.get_settings()

        def emit(event: dict) -> None:
            if on_progress is not None:
                on_progress(event)

        emit(
            {
                "event": "start",
                "query": text,
                "mode": "mock" if settings.mock_mode else "live",
                "min_resolution": settings.min_resolution.label(),
            }
        )
        query = SearchQuery(text=text, platform=platform)
        results = list(self._search.search(query, on_progress=on_progress))
        emit(
            {
                "event": "filtering",
                "candidates": len(results),
                "min_resolution": settings.min_resolution.label(),
            }
        )
        filtered = [
            v for v in results if v.meets_min_resolution(settings.min_resolution)
        ]
        for video in filtered:
            self._catalog[video.id] = video
        emit({"event": "done", "count": len(filtered)})
        return filtered

    def mark_for_download(self, video_id: str) -> Video:
        video = self._require_video(video_id)
        self._marked[video_id] = video
        return video

    def unmark(self, video_id: str) -> None:
        self._marked.pop(video_id, None)

    def unmark_all(self) -> None:
        self._marked.clear()

    def list_marked(self) -> List[Video]:
        return list(self._marked.values())

    def get_video(self, video_id: str) -> Video:
        return self._require_video(video_id)

    # --- browser ---

    def open_video_in_browser(self, video_id: str) -> str:
        video = self._require_video(video_id)
        self._browser.open(video.page_url)
        return video.page_url

    def open_download_folder(self) -> str:
        settings = self.get_settings()
        settings.download_folder.mkdir(parents=True, exist_ok=True)
        self._browser.open_path(settings.download_folder)
        return str(settings.download_folder.resolve())

    # --- downloads ---

    def download_one(self, video_id: str) -> DownloadJob:
        """Download a single marked/catalog video. Skips if the target file exists."""
        video = self._require_video(video_id)
        settings = self.get_settings()
        settings.download_folder.mkdir(parents=True, exist_ok=True)
        return self._run_download(video, settings.download_folder)

    def iter_downloads(self) -> Iterator[DownloadEvent]:
        """
        Download marked videos one by one.

        Order per video: start → finish → (pause if more remain) → next.
        Pause happens only between downloads, never before the first.
        """
        settings = self.get_settings()
        settings.download_folder.mkdir(parents=True, exist_ok=True)
        marked = list(self._marked.values())
        jobs: List[DownloadJob] = []
        pause = settings.platform.pause_between_downloads_seconds

        for index, video in enumerate(marked):
            yield DownloadEvent(
                kind=DownloadEventKind.STARTED,
                video_id=video.id,
                title=video.title,
            )
            job = self._run_download(video, settings.download_folder)
            jobs.append(job)
            if job.status is DownloadStatus.SKIPPED:
                kind = DownloadEventKind.SKIPPED
            elif job.status is DownloadStatus.FAILED:
                kind = DownloadEventKind.FAILED
            else:
                kind = DownloadEventKind.COMPLETED
            yield DownloadEvent(
                kind=kind,
                video_id=video.id,
                title=video.title,
                job=job,
            )

            # Pause only after a real download; skips move on immediately.
            if (
                index < len(marked) - 1
                and pause > 0
                and job.status is DownloadStatus.COMPLETED
            ):
                yield DownloadEvent(kind=DownloadEventKind.PAUSE, seconds=pause)
                self._sleep(pause)

        yield DownloadEvent(kind=DownloadEventKind.DONE, jobs=tuple(jobs))

    def start_downloads(self) -> List[DownloadJob]:
        """Download all marked videos sequentially with platform pause."""
        jobs: List[DownloadJob] = []
        for event in self.iter_downloads():
            if event.kind is DownloadEventKind.DONE and event.jobs is not None:
                jobs = list(event.jobs)
        return jobs

    def _run_download(self, video: Video, destination: Path) -> DownloadJob:
        target = self._downloader.target_path(video, destination)
        if target.exists():
            job = DownloadJob(
                video_id=video.id,
                status=DownloadStatus.SKIPPED,
                output_path=target,
            )
            self._jobs[video.id] = job
            self._downloaded_paths[video.id] = target
            return job

        job = DownloadJob(video_id=video.id, status=DownloadStatus.IN_PROGRESS)
        self._jobs[video.id] = job
        try:
            path = self._downloader.download(video, destination)
            job.status = DownloadStatus.COMPLETED
            job.output_path = path
            self._downloaded_paths[video.id] = path
        except Exception as exc:  # noqa: BLE001 — surface failure on job
            job.status = DownloadStatus.FAILED
            job.error = str(exc)
        return job

    def list_jobs(self) -> Sequence[DownloadJob]:
        return list(self._jobs.values())

    def get_downloaded_path(self, video_id: str) -> Optional[Path]:
        return self._downloaded_paths.get(video_id)

    # --- media ---

    def get_video_info(self, video_id: str) -> VideoInfo:
        path = self._downloaded_paths.get(video_id)
        if path is None:
            raise KeyError(f"Video not downloaded: {video_id}")
        return self._media.get_info(video_id, path)

    def get_frame_at_percent(self, video_id: str, percent: float) -> Path:
        if not 0.0 <= percent <= 100.0:
            raise ValueError("percent must be between 0 and 100")
        path = self._downloaded_paths.get(video_id)
        if path is None:
            raise KeyError(f"Video not downloaded: {video_id}")
        settings = self.get_settings()
        frames_dir = settings.download_folder / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        output = frames_dir / f"{video_id}_{int(percent)}.jpg"
        return self._media.get_frame_at_percent(path, percent, output)

    # --- helpers ---

    def _require_video(self, video_id: str) -> Video:
        if video_id in self._marked:
            return self._marked[video_id]
        if video_id in self._catalog:
            return self._catalog[video_id]
        raise KeyError(f"Unknown video id: {video_id}")

    def seed_catalog(self, videos: Sequence[Video]) -> None:
        """Test helper: register videos without searching."""
        for video in videos:
            self._catalog[video.id] = video
