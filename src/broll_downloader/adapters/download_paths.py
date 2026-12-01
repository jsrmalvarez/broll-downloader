"""Shared destination path naming for download adapters."""

from __future__ import annotations

from pathlib import Path

from broll_downloader.domain.models import Video


def video_filename(video: Video, *, suffix: str = ".mp4") -> str:
    safe_title = "".join(
        c if c.isalnum() or c in ("-", "_") else "_" for c in video.title
    )[:60]
    return f"{video.id}_{safe_title}{suffix}"


def video_target_path(
    video: Video, destination: Path, *, suffix: str = ".mp4"
) -> Path:
    return destination / video_filename(video, suffix=suffix)
