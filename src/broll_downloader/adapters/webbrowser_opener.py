"""Open URLs / local paths with stdlib helpers."""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path


class WebBrowserOpener:
    def open(self, url: str) -> None:
        webbrowser.open(url)

    def open_path(self, path: Path | str) -> None:
        target = Path(path).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        resolved = str(target.resolve())
        if sys.platform == "darwin":
            subprocess.Popen(["open", resolved])
        elif sys.platform == "win32":
            os.startfile(resolved)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", resolved])


class RecordingBrowserOpener:
    """Test double that records opened URLs/paths instead of launching a browser."""

    def __init__(self) -> None:
        self.opened: list[str] = []
        self.opened_paths: list[str] = []

    def open(self, url: str) -> None:
        self.opened.append(url)

    def open_path(self, path: Path | str) -> None:
        target = Path(path).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        self.opened_paths.append(str(target.resolve()))
