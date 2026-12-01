"""Adapters that switch mock/live implementations from settings."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

from broll_downloader.domain.models import SearchQuery, Video
from broll_downloader.ports.download import VideoDownloader
from broll_downloader.ports.search import SearchProgress, VideoSearchPort
from broll_downloader.ports.settings import SettingsStore


class ModeAwareSearch:
    def __init__(
        self,
        settings_store: SettingsStore,
        mock: VideoSearchPort,
        live: VideoSearchPort,
    ) -> None:
        self._settings_store = settings_store
        self._mock = mock
        self._live = live

    def search(
        self,
        query: SearchQuery,
        on_progress: SearchProgress | None = None,
    ) -> Sequence[Video]:
        settings = self._settings_store.load()
        backend = self._mock if settings.mock_mode else self._live
        return backend.search(query, on_progress=on_progress)


class ModeAwareDownloader:
    def __init__(
        self,
        settings_store: SettingsStore,
        mock: VideoDownloader,
        live_factory: Callable[[int], VideoDownloader],
    ) -> None:
        self._settings_store = settings_store
        self._mock = mock
        self._live_factory = live_factory

    def _backend(self) -> VideoDownloader:
        settings = self._settings_store.load()
        if settings.mock_mode:
            return self._mock
        return self._live_factory(settings.min_resolution.value)

    def target_path(self, video: Video, destination: Path) -> Path:
        return self._backend().target_path(video, destination)

    def download(self, video: Video, destination: Path) -> Path:
        return self._backend().download(video, destination)
