"""Port for opening a video page in a browser for preview."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class BrowserOpener(Protocol):
    def open(self, url: str) -> None:
        """Open `url` in the user's browser."""
        ...

    def open_path(self, path: Path | str) -> None:
        """Open a local folder/file in the system file manager."""
        ...
