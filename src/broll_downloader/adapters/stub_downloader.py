"""Stub for real Vecteezy downloads — next phase."""

from __future__ import annotations

from pathlib import Path

from broll_downloader.adapters.download_paths import video_target_path
from broll_downloader.domain.models import Video


class StubDownloader:
    """Placeholder for live HTTP download with cookie/session isolation."""

    def target_path(self, video: Video, destination: Path) -> Path:
        return video_target_path(video, destination, suffix=".mp4")

    def download(self, video: Video, destination: Path) -> Path:
        raise NotImplementedError(
            "Real Vecteezy download is not implemented yet. "
            f"Use mock mode. Video was: {video.id}"
        )
