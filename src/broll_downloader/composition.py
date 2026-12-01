"""Composition root — wires adapters into the application service."""

from __future__ import annotations

from pathlib import Path

from broll_downloader.adapters.json_settings_store import JsonSettingsStore
from broll_downloader.adapters.mock_downloader import MockDownloader
from broll_downloader.adapters.mock_media_analyzer import MockMediaAnalyzer
from broll_downloader.adapters.mock_vecteezy_search import MockVecteezySearch
from broll_downloader.adapters.stub_downloader import StubDownloader
from broll_downloader.adapters.stub_vecteezy_search import StubVecteezySearch
from broll_downloader.adapters.webbrowser_opener import WebBrowserOpener
from broll_downloader.application.use_cases import BrollService

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_SETTINGS_PATH = DEFAULT_DATA_DIR / "settings.json"
DEFAULT_FIXTURES = PROJECT_ROOT / "fixtures" / "videos.json"


def build_service(
    *,
    mock_mode: bool | None = None,
    settings_path: Path | None = None,
    fixtures_path: Path | None = None,
    data_dir: Path | None = None,
) -> BrollService:
    data = data_dir or DEFAULT_DATA_DIR
    data.mkdir(parents=True, exist_ok=True)
    store = JsonSettingsStore(settings_path or DEFAULT_SETTINGS_PATH)
    settings = store.load()

    use_mock = settings.mock_mode if mock_mode is None else mock_mode
    if use_mock != settings.mock_mode:
        settings.mock_mode = use_mock
        store.save(settings)

    if use_mock:
        search = MockVecteezySearch(fixtures_path or DEFAULT_FIXTURES)
        downloader = MockDownloader()
    else:
        search = StubVecteezySearch()
        downloader = StubDownloader()

    media = MockMediaAnalyzer()
    browser = WebBrowserOpener()
    return BrollService(
        search=search,
        downloader=downloader,
        media=media,
        settings_store=store,
        browser=browser,
    )
