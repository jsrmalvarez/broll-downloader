"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from broll_downloader.adapters.json_settings_store import JsonSettingsStore
from broll_downloader.adapters.mock_downloader import MockDownloader
from broll_downloader.adapters.mock_media_analyzer import MockMediaAnalyzer
from broll_downloader.adapters.mock_vecteezy_search import MockVecteezySearch
from broll_downloader.adapters.webbrowser_opener import RecordingBrowserOpener
from broll_downloader.application.use_cases import BrollService
from broll_downloader.domain.models import Resolution, Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "videos.json"


class FakeClock:
    """Injectable sleep that records delays without waiting."""

    def __init__(self) -> None:
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def tmp_settings(tmp_path: Path) -> JsonSettingsStore:
    store = JsonSettingsStore(tmp_path / "settings.json")
    store.save(
        Settings(
            download_folder=tmp_path / "downloads",
            min_resolution=Resolution.P1080,
            mock_mode=True,
        )
    )
    return store


@pytest.fixture
def browser() -> RecordingBrowserOpener:
    return RecordingBrowserOpener()


@pytest.fixture
def service(
    tmp_settings: JsonSettingsStore, browser: RecordingBrowserOpener, clock: FakeClock
) -> BrollService:
    return BrollService(
        search=MockVecteezySearch(FIXTURES),
        downloader=MockDownloader(),
        media=MockMediaAnalyzer(
            catalog={
                "vz-loop-cassette-01": {
                    "width": 1920,
                    "height": 1080,
                    "duration_seconds": 12.5,
                    "aspect_ratio": "16:9",
                    "encoding": "h264",
                    "audio_channels": 2,
                }
            }
        ),
        settings_store=tmp_settings,
        browser=browser,
        sleep=clock.sleep,
    )
