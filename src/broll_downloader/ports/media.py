"""Port for inspecting downloaded media and extracting frames."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from broll_downloader.domain.models import VideoInfo


class MediaAnalyzer(Protocol):
    """Inspect video files and extract snapshot frames."""

    def get_info(self, video_id: str, path: Path) -> VideoInfo:
        """Return technical metadata for the video at `path`."""
        ...

    def get_frame_at_percent(self, path: Path, percent: float, output: Path) -> Path:
        """
        Extract a still frame at `percent` (0–100) of duration.

        Writes an image to `output` and returns that path.
        """
        ...
