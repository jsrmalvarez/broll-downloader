from broll_downloader.domain.models import Resolution, SearchQuery, Video


def test_resolution_parse_and_label():
    assert Resolution.parse("1080p") is Resolution.P1080
    assert Resolution.parse(1440) is Resolution.P1440
    assert Resolution.P720.label() == "720p"


def test_resolution_from_height_buckets():
    assert Resolution.from_height(1080) is Resolution.P1080
    assert Resolution.from_height(1200) is Resolution.P1080
    assert Resolution.from_height(2160) is Resolution.P2160
    assert Resolution.from_height(300) is Resolution.P480


def test_video_meets_min_resolution():
    video = Video(
        id="1",
        title="t",
        page_url="http://x",
        thumbnail_url="/t.svg",
        resolution_height=1080,
    )
    assert video.meets_min_resolution(Resolution.P1080)
    assert video.meets_min_resolution(Resolution.P720)
    assert not video.meets_min_resolution(Resolution.P1440)


def test_search_query_slug():
    assert SearchQuery("loop cassette").slug() == "loop-cassette"
