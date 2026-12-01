"""REST routes mapping HTTP to use cases."""

from __future__ import annotations

import json
import queue
import threading
from typing import Iterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from broll_downloader.adapters.rest.schemas import (
    DownloadJobOut,
    FrameOut,
    FrameRequest,
    MarkRequest,
    SearchRequest,
    SettingsOut,
    SettingsUpdate,
    VideoInfoOut,
    VideoOut,
)
from broll_downloader.application.use_cases import BrollService
from broll_downloader.domain.models import (
    DownloadEvent,
    DownloadEventKind,
    DownloadJob,
    Settings,
    Video,
    VideoInfo,
)


def create_router() -> APIRouter:
    router = APIRouter(prefix="/api")

    def service(request: Request) -> BrollService:
        return request.app.state.service

    @router.get("/health")
    def health(request: Request) -> dict:
        settings = service(request).get_settings()
        return {
            "status": "ok",
            "mode": "mock" if settings.mock_mode else "live",
        }

    @router.post("/search", response_model=list[VideoOut])
    def search(body: SearchRequest, request: Request) -> list[VideoOut]:
        videos = service(request).search_videos(body.query, body.platform)
        return [_video_out(v) for v in videos]

    @router.post("/search/stream")
    def search_stream(body: SearchRequest, request: Request) -> StreamingResponse:
        """NDJSON progress for search (listing → enrich → filter → results)."""
        svc = service(request)
        events: queue.Queue[dict | None] = queue.Queue()

        def on_progress(event: dict) -> None:
            events.put(event)

        def worker() -> None:
            try:
                videos = svc.search_videos(
                    body.query, body.platform, on_progress=on_progress
                )
                events.put(
                    {
                        "event": "result",
                        "videos": [_video_out(v).model_dump() for v in videos],
                    }
                )
            except Exception as exc:  # noqa: BLE001
                events.put({"event": "error", "message": str(exc)})
            finally:
                events.put(None)

        def event_stream() -> Iterator[str]:
            threading.Thread(target=worker, daemon=True).start()
            while True:
                item = events.get()
                if item is None:
                    break
                yield json.dumps(item) + "\n"

        return StreamingResponse(
            event_stream(),
            media_type="application/x-ndjson",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/mark", response_model=VideoOut)
    def mark(body: MarkRequest, request: Request) -> VideoOut:
        try:
            video = service(request).mark_for_download(body.video_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return _video_out(video)

    @router.post("/unmark")
    def unmark(body: MarkRequest, request: Request) -> dict:
        service(request).unmark(body.video_id)
        return {"ok": True}

    @router.post("/unmark-all")
    def unmark_all(request: Request) -> dict:
        service(request).unmark_all()
        return {"ok": True}

    @router.get("/marked", response_model=list[VideoOut])
    def list_marked(request: Request) -> list[VideoOut]:
        return [_video_out(v) for v in service(request).list_marked()]

    @router.post("/settings/open-folder")
    def open_download_folder(request: Request) -> dict:
        path = service(request).open_download_folder()
        return {"path": path}

    @router.post("/downloads", response_model=list[DownloadJobOut])
    def start_downloads(request: Request) -> list[DownloadJobOut]:
        jobs = service(request).start_downloads()
        return [_job_out(j) for j in jobs]

    @router.post("/downloads/one", response_model=DownloadJobOut)
    def download_one(body: MarkRequest, request: Request) -> DownloadJobOut:
        """Download a single video (skip if file already exists)."""
        try:
            job = service(request).download_one(body.video_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return _job_out(job)

    @router.post("/downloads/stream")
    def start_downloads_stream(request: Request) -> StreamingResponse:
        """NDJSON progress: start → finish → pause → next (pause only between)."""
        svc = service(request)

        def event_stream() -> Iterator[str]:
            for event in svc.iter_downloads():
                yield json.dumps(_event_out(event)) + "\n"

        return StreamingResponse(
            event_stream(),
            media_type="application/x-ndjson",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @router.get("/downloads", response_model=list[DownloadJobOut])
    def list_downloads(request: Request) -> list[DownloadJobOut]:
        return [_job_out(j) for j in service(request).list_jobs()]

    @router.post("/open/{video_id}")
    def open_video(video_id: str, request: Request) -> dict:
        try:
            url = service(request).open_video_in_browser(video_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"url": url}

    @router.get("/settings", response_model=SettingsOut)
    def get_settings(request: Request) -> SettingsOut:
        return _settings_out(service(request).get_settings())

    @router.put("/settings", response_model=SettingsOut)
    def update_settings(body: SettingsUpdate, request: Request) -> SettingsOut:
        settings = service(request).update_settings(
            download_folder=body.download_folder,
            min_resolution=body.min_resolution,
            pause_between_downloads_seconds=body.pause_between_downloads_seconds,
            mock_mode=body.mock_mode,
        )
        return _settings_out(settings)

    @router.get("/videos/{video_id}/info", response_model=VideoInfoOut)
    def video_info(video_id: str, request: Request) -> VideoInfoOut:
        try:
            info = service(request).get_video_info(video_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return _info_out(info)

    @router.post("/videos/{video_id}/frame", response_model=FrameOut)
    def video_frame(
        video_id: str, body: FrameRequest, request: Request
    ) -> FrameOut:
        try:
            path = service(request).get_frame_at_percent(video_id, body.percent)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return FrameOut(video_id=video_id, percent=body.percent, path=str(path))

    return router


def _video_out(v: Video) -> VideoOut:
    return VideoOut(
        id=v.id,
        title=v.title,
        page_url=v.page_url,
        thumbnail_url=v.thumbnail_url,
        resolution_height=v.resolution_height,
        duration_seconds=v.duration_seconds,
        platform=v.platform,
        aspect_ratio=v.aspect_ratio,
    )


def _job_out(j: DownloadJob) -> DownloadJobOut:
    return DownloadJobOut(
        video_id=j.video_id,
        status=j.status.value,
        output_path=str(j.output_path) if j.output_path else None,
        error=j.error,
    )


def _event_out(event: DownloadEvent) -> dict:
    payload: dict = {"event": event.kind.value}
    if event.video_id is not None:
        payload["video_id"] = event.video_id
    if event.title is not None:
        payload["title"] = event.title
    if event.seconds is not None:
        payload["seconds"] = event.seconds
    if event.job is not None:
        job = _job_out(event.job)
        payload["job"] = job.model_dump()
    if event.kind is DownloadEventKind.DONE and event.jobs is not None:
        payload["jobs"] = [_job_out(j).model_dump() for j in event.jobs]
    return payload


def _settings_out(s: Settings) -> SettingsOut:
    return SettingsOut(
        download_folder=str(s.download_folder),
        min_resolution=s.min_resolution.label(),
        pause_between_downloads_seconds=s.platform.pause_between_downloads_seconds,
        mock_mode=s.mock_mode,
        platform=s.platform.platform,
    )


def _info_out(i: VideoInfo) -> VideoInfoOut:
    return VideoInfoOut(
        video_id=i.video_id,
        path=str(i.path),
        duration_seconds=i.duration_seconds,
        width=i.width,
        height=i.height,
        aspect_ratio=i.aspect_ratio,
        encoding=i.encoding,
        audio_channels=i.audio_channels,
        frame_rate=i.frame_rate,
    )
