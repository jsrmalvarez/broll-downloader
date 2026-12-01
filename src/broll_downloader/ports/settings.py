"""Port for persisting application settings."""

from __future__ import annotations

from typing import Protocol

from broll_downloader.domain.models import Settings


class SettingsStore(Protocol):
    def load(self) -> Settings:
        ...

    def save(self, settings: Settings) -> None:
        ...
