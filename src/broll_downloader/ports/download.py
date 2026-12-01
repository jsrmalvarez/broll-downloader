"""Port for downloading a video file."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from broll_downloader.domain.models import Video


class VideoDownloader(Protocol):
    """Download a single video into an isolated session."""

    def target_path(self, video: Video, destination: Path) -> Path:
        """Return the path that `download` would write (without downloading)."""
        ...

    def download(self, video: Video, destination: Path) -> Path:
        """
        Download `video` into `destination` (directory).

        Returns the path of the written file.
        Each call should use its own HTTP session (platform requirement).
        """
        ...
