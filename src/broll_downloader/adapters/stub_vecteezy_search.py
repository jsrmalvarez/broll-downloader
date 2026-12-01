"""Stub for real Vecteezy search — next phase (network scraping)."""

from __future__ import annotations

from typing import Sequence

from broll_downloader.domain.models import SearchQuery, Video
from broll_downloader.ports.search import SearchProgress


class StubVecteezySearch:
    """Placeholder kept for reference; live search is VecteezySearch."""

    def search(
        self,
        query: SearchQuery,
        on_progress: SearchProgress | None = None,
    ) -> Sequence[Video]:
        raise NotImplementedError(
            "Real Vecteezy search is not implemented yet. "
            f"Use mock mode. Query was: {query.text!r}"
        )
