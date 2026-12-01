"""Mock Vecteezy search — offline fixtures, no network."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from broll_downloader.domain.models import SearchQuery, Video
from broll_downloader.ports.search import SearchProgress

DEFAULT_FIXTURES = (
    Path(__file__).resolve().parents[3] / "fixtures" / "videos.json"
)


class MockVecteezySearch:
    """Filter fixture videos by keyword overlap with the query."""

    def __init__(self, fixtures_path: Path | None = None) -> None:
        self._fixtures_path = fixtures_path or DEFAULT_FIXTURES
        self._entries = self._load()

    def _load(self) -> list[dict]:
        with self._fixtures_path.open(encoding="utf-8") as fh:
            return json.load(fh)

    def search(
        self,
        query: SearchQuery,
        on_progress: SearchProgress | None = None,
    ) -> Sequence[Video]:
        def emit(event: dict) -> None:
            if on_progress is not None:
                on_progress(event)

        emit({"event": "fetching_listing", "source": "fixtures"})
        tokens = set(query.text.strip().lower().split())
        if not tokens:
            emit({"event": "listed", "count": 0})
            return []

        matched: list[Video] = []
        for entry in self._entries:
            keywords = {k.lower() for k in entry.get("keywords", [])}
            title_tokens = set(entry["title"].lower().split())
            haystack = keywords | title_tokens
            if tokens & haystack:
                matched.append(self._to_video(entry))
        emit({"event": "listed", "count": len(matched)})
        return matched

    @staticmethod
    def _to_video(entry: dict) -> Video:
        return Video(
            id=entry["id"],
            title=entry["title"],
            page_url=entry["page_url"],
            thumbnail_url=entry["thumbnail_url"],
            resolution_height=int(entry["resolution_height"]),
            duration_seconds=float(entry.get("duration_seconds", 0)),
            platform=entry.get("platform", "vecteezy"),
            aspect_ratio=entry.get("aspect_ratio", "16:9"),
        )
