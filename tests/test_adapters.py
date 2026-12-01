from pathlib import Path

import pytest

from broll_downloader.adapters.json_settings_store import JsonSettingsStore
from broll_downloader.adapters.mock_downloader import MockDownloader
from broll_downloader.adapters.mock_media_analyzer import MockMediaAnalyzer
from broll_downloader.adapters.stub_downloader import StubDownloader
from broll_downloader.adapters.stub_vecteezy_search import StubVecteezySearch
from broll_downloader.domain.models import Resolution, SearchQuery, Settings, Video


def test_json_settings_store_roundtrip(tmp_path: Path):
    store = JsonSettingsStore(tmp_path / "s.json")
    settings = Settings(
        download_folder=tmp_path / "dl",
        min_resolution=Resolution.P1440,
        mock_mode=True,
    )
    settings.platform.pause_between_downloads_seconds = 12.5
    store.save(settings)
    loaded = store.load()
    assert loaded.min_resolution is Resolution.P1440
    assert loaded.platform.pause_between_downloads_seconds == 12.5
    assert loaded.download_folder == tmp_path / "dl"


def test_mock_downloader_writes_placeholder(tmp_path: Path):
    video = Video(
        id="abc",
        title="Hello World!",
        page_url="http://x",
        thumbnail_url="/t",
        resolution_height=1080,
    )
    path = MockDownloader().download(video, tmp_path)
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "MOCK DOWNLOAD" in text
    assert "abc" in text


def test_mock_media_analyzer_frame(tmp_path: Path):
    src = tmp_path / "clip.mp4.mock"
    src.write_text("x")
    out = tmp_path / "frame.jpg"
    path = MockMediaAnalyzer().get_frame_at_percent(src, 25, out)
    assert path == out
    assert out.read_bytes()[:2] == b"\xff\xd8"


def test_stubs_raise():
    with pytest.raises(NotImplementedError):
        StubVecteezySearch().search(SearchQuery("loop cassette"))
    video = Video(
        id="x",
        title="t",
        page_url="u",
        thumbnail_url="t",
        resolution_height=1080,
    )
    with pytest.raises(NotImplementedError):
        StubDownloader().download(video, Path("/tmp"))
