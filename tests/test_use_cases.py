from pathlib import Path

import pytest

from broll_downloader.application.use_cases import BrollService
from broll_downloader.domain.models import DownloadEventKind, DownloadStatus, Resolution


def test_search_filters_below_min_resolution(service: BrollService):
    results = service.search_videos("loop cassette")
    ids = {v.id for v in results}
    assert "vz-loop-cassette-01" in ids
    assert "vz-loop-cassette-02" in ids
    # 720p cassette and 480p SD filtered out at default 1080p
    assert "vz-loop-cassette-03" not in ids
    assert "vz-sd-only-01" not in ids


def test_search_respects_lower_min_resolution(service: BrollService):
    service.update_settings(min_resolution="720p")
    results = service.search_videos("loop cassette")
    ids = {v.id for v in results}
    assert "vz-loop-cassette-03" in ids
    assert "vz-sd-only-01" not in ids


def test_mark_unmark_list(service: BrollService):
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    assert len(service.list_marked()) == 1
    service.unmark("vz-loop-cassette-01")
    assert service.list_marked() == []


def test_unmark_all(service: BrollService):
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    service.mark_for_download("vz-loop-cassette-02")
    service.unmark_all()
    assert service.list_marked() == []


def test_default_pause_is_ten_seconds(service: BrollService):
    assert service.get_settings().platform.pause_between_downloads_seconds == 10.0


def test_open_download_folder(service: BrollService, browser, tmp_path: Path):
    service.update_settings(download_folder=tmp_path / "broll-out")
    path = service.open_download_folder()
    assert Path(path).is_dir()
    assert browser.opened_paths == [path]


def test_open_video_in_browser(service: BrollService, browser):
    service.search_videos("loop cassette")
    url = service.open_video_in_browser("vz-loop-cassette-01")
    assert "vecteezy.com" in url
    assert browser.opened == [url]


def test_start_downloads_mock_and_pause(service: BrollService, clock, tmp_path: Path):
    service.update_settings(
        download_folder=tmp_path / "out",
        pause_between_downloads_seconds=60,
    )
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    service.mark_for_download("vz-loop-cassette-02")

    jobs = service.start_downloads()
    assert len(jobs) == 2
    assert all(j.status is DownloadStatus.COMPLETED for j in jobs)
    assert all(j.output_path and j.output_path.exists() for j in jobs)
    # one pause between two downloads
    assert clock.sleeps == [60.0]


def test_iter_downloads_order_pause_between(service: BrollService, clock, tmp_path: Path):
    service.update_settings(
        download_folder=tmp_path / "out",
        pause_between_downloads_seconds=10,
    )
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    service.mark_for_download("vz-loop-cassette-02")

    kinds = []
    sleeps_when_pause = []
    for event in service.iter_downloads():
        kinds.append(event.kind)
        if event.kind is DownloadEventKind.PAUSE:
            # sleep has not run yet when pause is yielded
            sleeps_when_pause.append(list(clock.sleeps))

    assert kinds == [
        DownloadEventKind.STARTED,
        DownloadEventKind.COMPLETED,
        DownloadEventKind.PAUSE,
        DownloadEventKind.STARTED,
        DownloadEventKind.COMPLETED,
        DownloadEventKind.DONE,
    ]
    assert sleeps_when_pause == [[]]
    assert clock.sleeps == [10.0]


def test_download_one_skips_existing(service: BrollService, tmp_path: Path):
    out = tmp_path / "out"
    service.update_settings(download_folder=out, pause_between_downloads_seconds=0)
    service.search_videos("loop cassette")
    first = service.download_one("vz-loop-cassette-01")
    assert first.status is DownloadStatus.COMPLETED
    assert first.output_path and first.output_path.exists()

    second = service.download_one("vz-loop-cassette-01")
    assert second.status is DownloadStatus.SKIPPED
    assert second.output_path == first.output_path


def test_skipped_existing_does_not_pause(service: BrollService, clock, tmp_path: Path):
    out = tmp_path / "out"
    service.update_settings(download_folder=out, pause_between_downloads_seconds=10)
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    service.mark_for_download("vz-loop-cassette-02")
    # Pre-create first target so it is skipped without waiting.
    service.download_one("vz-loop-cassette-01")
    clock.sleeps.clear()

    kinds = [event.kind for event in service.iter_downloads()]
    assert DownloadEventKind.SKIPPED in kinds
    assert DownloadEventKind.COMPLETED in kinds
    assert DownloadEventKind.PAUSE not in kinds
    assert clock.sleeps == []


def test_single_download_no_pause(service: BrollService, clock):
    service.search_videos("ocean")
    service.mark_for_download("vz-ocean-waves-01")
    service.start_downloads()
    assert clock.sleeps == []


def test_video_info_and_frame(service: BrollService):
    service.search_videos("loop cassette")
    service.mark_for_download("vz-loop-cassette-01")
    service.start_downloads()

    info = service.get_video_info("vz-loop-cassette-01")
    assert info.height == 1080
    assert info.encoding == "h264"
    assert info.audio_channels == 2
    assert info.aspect_ratio == "16:9"

    frame = service.get_frame_at_percent("vz-loop-cassette-01", 25)
    assert frame.exists()
    assert frame.read_bytes().startswith(b"\xff\xd8")


def test_frame_requires_download(service: BrollService):
    service.search_videos("ocean")
    with pytest.raises(KeyError):
        service.get_video_info("vz-ocean-waves-01")


def test_update_settings_persists(service: BrollService, tmp_settings):
    service.update_settings(min_resolution=Resolution.P720, download_folder="/tmp/broll")
    loaded = tmp_settings.load()
    assert loaded.min_resolution is Resolution.P720
    assert str(loaded.download_folder) == "/tmp/broll"
