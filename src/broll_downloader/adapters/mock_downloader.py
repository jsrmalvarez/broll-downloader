"""Mock downloader — writes a tiny placeholder file, no network."""

from __future__ import annotations

from pathlib import Path

from broll_downloader.adapters.download_paths import video_target_path
from broll_downloader.domain.models import Video


class MockDownloader:
    """Simulate a successful download by writing a placeholder file."""

    def target_path(self, video: Video, destination: Path) -> Path:
        return video_target_path(video, destination, suffix=".mp4.mock")

    def download(self, video: Video, destination: Path) -> Path:
        destination.mkdir(parents=True, exist_ok=True)
        path = self.target_path(video, destination)
        path.write_text(
            f"MOCK DOWNLOAD\n"
            f"id={video.id}\n"
            f"title={video.title}\n"
            f"page_url={video.page_url}\n"
            f"resolution={video.resolution_height}p\n",
            encoding="utf-8",
        )
        return path
