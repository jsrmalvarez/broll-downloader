from pathlib import Path

from broll_downloader.adapters.mock_vecteezy_search import MockVecteezySearch
from broll_downloader.domain.models import SearchQuery

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "videos.json"


def test_search_loop_cassette_finds_matches():
    search = MockVecteezySearch(FIXTURES)
    results = search.search(SearchQuery("loop cassette"))
    ids = {v.id for v in results}
    assert "vz-loop-cassette-01" in ids
    assert "vz-loop-cassette-02" in ids
    assert "vz-sd-only-01" in ids
    assert "vz-city-traffic-01" not in ids


def test_empty_query_returns_nothing():
    search = MockVecteezySearch(FIXTURES)
    assert list(search.search(SearchQuery(""))) == []


def test_ocean_query():
    search = MockVecteezySearch(FIXTURES)
    results = search.search(SearchQuery("ocean"))
    assert len(results) == 1
    assert results[0].id == "vz-ocean-waves-01"
