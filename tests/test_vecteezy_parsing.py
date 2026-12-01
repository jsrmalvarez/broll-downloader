from pathlib import Path

from broll_downloader.adapters.vecteezy_parsing import (
    choose_download_option,
    extract_csrf,
    max_free_height,
    parse_download_options,
    parse_search_videos,
    search_slug,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "vecteezy"


def test_search_slug():
    assert search_slug("loop cassette") == "loop-cassette"


def test_parse_search_skips_pro():
    html = (FIXTURES / "search_loop_cassette.html").read_text(encoding="utf-8")
    videos = parse_search_videos(html)
    assert videos
    assert all(v.id.startswith("vz-") for v in videos)
    assert all(v.thumbnail_url.startswith("http") for v in videos)
    # first listing item in full page was pro; fixture should not include only that
    assert "vz-71640060" not in {v.id for v in videos}


def test_parse_download_options_and_choose():
    html = (FIXTURES / "video_free_detail.html").read_text(encoding="utf-8")
    options = parse_download_options(html, "https://www.vecteezy.com/video/x")
    assert max_free_height(options) == 1440
    chosen = choose_download_option(options, min_height=1080)
    assert chosen is not None
    assert chosen.size == "medium"
    assert chosen.height == 1080
    assert "size=medium" in chosen.url
    assert extract_csrf(html)
