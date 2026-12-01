"""Stub for real Vecteezy search — next phase (network scraping)."""

from __future__ import annotations

from typing import Sequence

from broll_downloader.domain.models import SearchQuery, Video


class StubVecteezySearch:
    """Placeholder for live Vecteezy HTTP search. Not implemented yet."""

    def search(self, query: SearchQuery) -> Sequence[Video]:
        raise NotImplementedError(
            "Real Vecteezy search is not implemented yet. "
            f"Use mock mode. Query was: {query.text!r}"
        )
