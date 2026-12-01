from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from broll_downloader.adapters.json_settings_store import JsonSettingsStore
from broll_downloader.adapters.mock_downloader import MockDownloader
from broll_downloader.adapters.mock_media_analyzer import MockMediaAnalyzer
from broll_downloader.adapters.mock_vecteezy_search import MockVecteezySearch
from broll_downloader.adapters.rest.app import create_app
from broll_downloader.adapters.webbrowser_opener import RecordingBrowserOpener
from broll_downloader.application.use_cases import BrollService
from broll_downloader.domain.models import Resolution, Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "videos.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    store = JsonSettingsStore(tmp_path / "settings.json")
    store.save(
        Settings(
            download_folder=tmp_path / "downloads",
            min_resolution=Resolution.P1080,
            mock_mode=True,
        )
    )
    service = BrollService(
        search=MockVecteezySearch(FIXTURES),
        downloader=MockDownloader(),
        media=MockMediaAnalyzer(),
        settings_store=store,
        browser=RecordingBrowserOpener(),
        sleep=lambda _s: None,
    )
    app = create_app(service)
    return TestClient(app)


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_search_and_mark_download_flow(client: TestClient):
    search = client.post("/api/search", json={"query": "loop cassette"})
    assert search.status_code == 200
    videos = search.json()
    assert len(videos) >= 1
    assert all(v["resolution_height"] >= 1080 for v in videos)

    vid = videos[0]["id"]
    mark = client.post("/api/mark", json={"video_id": vid})
    assert mark.status_code == 200

    marked = client.get("/api/marked")
    assert any(v["id"] == vid for v in marked.json())

    jobs = client.post("/api/downloads")
    assert jobs.status_code == 200
    assert jobs.json()[0]["status"] == "completed"

    info = client.get(f"/api/videos/{vid}/info")
    assert info.status_code == 200
    assert "encoding" in info.json()

    frame = client.post(f"/api/videos/{vid}/frame", json={"percent": 50})
    assert frame.status_code == 200
    assert frame.json()["percent"] == 50


def test_settings_roundtrip(client: TestClient):
    updated = client.put(
        "/api/settings",
        json={"min_resolution": "720p", "pause_between_downloads_seconds": 5},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["min_resolution"] == "720p"
    assert body["pause_between_downloads_seconds"] == 5


def test_downloads_stream_emits_progress(client: TestClient):
    search = client.post("/api/search", json={"query": "loop cassette"})
    videos = search.json()
    assert len(videos) >= 2
    for video in videos[:2]:
        client.post("/api/mark", json={"video_id": video["id"]})

    client.put("/api/settings", json={"pause_between_downloads_seconds": 10})
    res = client.post("/api/downloads/stream")
    assert res.status_code == 200
    events = [line for line in res.text.splitlines() if line.strip()]
    kinds = [__import__("json").loads(line)["event"] for line in events]
    assert kinds == [
        "started",
        "completed",
        "pause",
        "started",
        "completed",
        "done",
    ]
    pause = __import__("json").loads(events[2])
    assert pause["seconds"] == 10


def test_download_one_and_skip(client: TestClient):
    search = client.post("/api/search", json={"query": "loop cassette"})
    vid = search.json()[0]["id"]
    client.post("/api/mark", json={"video_id": vid})

    first = client.post("/api/downloads/one", json={"video_id": vid})
    assert first.status_code == 200
    assert first.json()["status"] == "completed"

    again = client.post("/api/downloads/one", json={"video_id": vid})
    assert again.status_code == 200
    assert again.json()["status"] == "skipped"


def test_search_stream_reports_progress(client: TestClient):
    res = client.post("/api/search/stream", json={"query": "loop cassette"})
    assert res.status_code == 200
    events = [
        __import__("json").loads(line)
        for line in res.text.splitlines()
        if line.strip()
    ]
    kinds = [e["event"] for e in events]
    assert kinds[0] == "start"
    assert "listed" in kinds
    assert "done" in kinds
    assert kinds[-1] == "result"
    assert isinstance(events[-1]["videos"], list)
    assert events[-1]["videos"]


def test_unmark_all_and_open_folder(client: TestClient):
    search = client.post("/api/search", json={"query": "loop cassette"})
    for video in search.json()[:2]:
        client.post("/api/mark", json={"video_id": video["id"]})
    assert len(client.get("/api/marked").json()) == 2

    cleared = client.post("/api/unmark-all")
    assert cleared.status_code == 200
    assert client.get("/api/marked").json() == []

    opened = client.post("/api/settings/open-folder")
    assert opened.status_code == 200
    assert opened.json()["path"]


def test_gui_served(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    assert "B-roll" in res.text


def test_fixture_thumbnail_served(client: TestClient):
    res = client.get("/fixtures/thumbnails/cassette_01.svg")
    assert res.status_code == 200
    assert b"<svg" in res.content
