"""MCP server exposing agent-relevant b-roll tools."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from broll_downloader.application.use_cases import BrollService
from broll_downloader.composition import build_service

mcp = MCPServer("broll-downloader")
_service: BrollService | None = None


def get_service() -> BrollService:
    global _service
    if _service is None:
        _service = build_service()
    return _service


def set_service(service: BrollService) -> None:
    """Override the wired service (tests / custom composition)."""
    global _service
    _service = service


@mcp.tool()
def search_videos(query: str, platform: str = "vecteezy") -> list[dict[str, Any]]:
    """Search stock video platforms. Returns videos meeting min resolution."""
    videos = get_service().search_videos(query, platform)
    return [_video_dict(v) for v in videos]


@mcp.tool()
def get_thumbnail(video_id: str) -> dict[str, Any]:
    """
    Return thumbnail reference for a searched video.

    Includes thumbnail_url and, when the asset is a local fixture path,
    a small base64 preview payload so agents can inspect imagery offline.
    """
    video = get_service().get_video(video_id)
    result: dict[str, Any] = {
        "video_id": video.id,
        "title": video.title,
        "thumbnail_url": video.thumbnail_url,
    }
    local = _resolve_local_thumbnail(video.thumbnail_url)
    if local and local.exists():
        data = local.read_bytes()
        result["thumbnail_base64"] = base64.b64encode(data).decode("ascii")
        result["mime_type"] = "image/svg+xml" if local.suffix == ".svg" else "image/jpeg"
    return result


@mcp.tool()
def mark_for_download(video_id: str) -> dict[str, Any]:
    """Mark a video to be downloaded later."""
    video = get_service().mark_for_download(video_id)
    return _video_dict(video)


@mcp.tool()
def unmark(video_id: str) -> dict[str, str]:
    """Remove a video from the download queue."""
    get_service().unmark(video_id)
    return {"status": "unmarked", "video_id": video_id}


@mcp.tool()
def list_marked() -> list[dict[str, Any]]:
    """List videos currently marked for download."""
    return [_video_dict(v) for v in get_service().list_marked()]


@mcp.tool()
def start_downloads() -> list[dict[str, Any]]:
    """Download all marked videos (mock in default mode). Respects pause setting."""
    jobs = get_service().start_downloads()
    return [
        {
            "video_id": j.video_id,
            "status": j.status.value,
            "output_path": str(j.output_path) if j.output_path else None,
            "error": j.error,
        }
        for j in jobs
    ]


@mcp.tool()
def get_video_info(video_id: str) -> dict[str, Any]:
    """
    Technical info for a downloaded video:
    duration, resolution, aspect ratio, encoding, audio channels.
    """
    info = get_service().get_video_info(video_id)
    return {
        "video_id": info.video_id,
        "path": str(info.path),
        "duration_seconds": info.duration_seconds,
        "width": info.width,
        "height": info.height,
        "aspect_ratio": info.aspect_ratio,
        "encoding": info.encoding,
        "audio_channels": info.audio_channels,
        "frame_rate": info.frame_rate,
    }


@mcp.tool()
def get_frame_at_percent(video_id: str, percent: float = 25.0) -> dict[str, Any]:
    """Extract a snapshot frame at a percentage of the video duration (0–100)."""
    path = get_service().get_frame_at_percent(video_id, percent)
    data = path.read_bytes()
    return {
        "video_id": video_id,
        "percent": percent,
        "path": str(path),
        "frame_base64": base64.b64encode(data).decode("ascii"),
        "mime_type": "image/jpeg",
    }


@mcp.tool()
def get_settings() -> dict[str, Any]:
    """Return current download folder, min resolution, and platform pause."""
    s = get_service().get_settings()
    return {
        "download_folder": str(s.download_folder),
        "min_resolution": s.min_resolution.label(),
        "pause_between_downloads_seconds": s.platform.pause_between_downloads_seconds,
        "mock_mode": s.mock_mode,
        "platform": s.platform.platform,
    }


@mcp.tool()
def update_settings(
    download_folder: str | None = None,
    min_resolution: str | None = None,
    pause_between_downloads_seconds: float | None = None,
) -> dict[str, Any]:
    """Update global settings."""
    s = get_service().update_settings(
        download_folder=download_folder,
        min_resolution=min_resolution,
        pause_between_downloads_seconds=pause_between_downloads_seconds,
    )
    return {
        "download_folder": str(s.download_folder),
        "min_resolution": s.min_resolution.label(),
        "pause_between_downloads_seconds": s.platform.pause_between_downloads_seconds,
        "mock_mode": s.mock_mode,
        "platform": s.platform.platform,
    }


@mcp.tool()
def open_video_in_browser(video_id: str) -> dict[str, str]:
    """Open the video page in a browser for human preview."""
    url = get_service().open_video_in_browser(video_id)
    return {"url": url}


def _video_dict(v: Any) -> dict[str, Any]:
    return {
        "id": v.id,
        "title": v.title,
        "page_url": v.page_url,
        "thumbnail_url": v.thumbnail_url,
        "resolution_height": v.resolution_height,
        "duration_seconds": v.duration_seconds,
        "platform": v.platform,
        "aspect_ratio": v.aspect_ratio,
    }


def _resolve_local_thumbnail(thumbnail_url: str) -> Path | None:
    from broll_downloader.composition import PROJECT_ROOT

    if thumbnail_url.startswith("/fixtures/"):
        return PROJECT_ROOT / thumbnail_url.lstrip("/")
    return None


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
