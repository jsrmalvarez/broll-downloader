"""JSON-file settings persistence."""

from __future__ import annotations

import json
from pathlib import Path

from broll_downloader.domain.models import PlatformSettings, Resolution, Settings


class JsonSettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Settings:
        if not self._path.exists():
            settings = Settings()
            self.save(settings)
            return settings
        data = json.loads(self._path.read_text(encoding="utf-8"))
        platform_data = data.get("platform", {})
        return Settings(
            download_folder=Path(data.get("download_folder", Settings().download_folder)),
            min_resolution=Resolution.parse(
                data.get("min_resolution", Resolution.P1080.label())
            ),
            platform=PlatformSettings(
                platform=platform_data.get("platform", "vecteezy"),
                pause_between_downloads_seconds=float(
                    platform_data.get("pause_between_downloads_seconds", 10.0)
                ),
                isolated_http_session=bool(
                    platform_data.get("isolated_http_session", True)
                ),
            ),
            mock_mode=bool(data.get("mock_mode", True)),
        )

    def save(self, settings: Settings) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "download_folder": str(settings.download_folder),
            "min_resolution": settings.min_resolution.label(),
            "mock_mode": settings.mock_mode,
            "platform": {
                "platform": settings.platform.platform,
                "pause_between_downloads_seconds": (
                    settings.platform.pause_between_downloads_seconds
                ),
                "isolated_http_session": settings.platform.isolated_http_session,
            },
        }
        self._path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
