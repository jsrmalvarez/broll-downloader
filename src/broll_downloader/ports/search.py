"""Port for searching videos on a platform."""

from __future__ import annotations

from typing import Protocol, Sequence

from broll_downloader.domain.models import SearchQuery, Video


class VideoSearchPort(Protocol):
    """Search a stock-video platform and return candidate videos."""

    def search(self, query: SearchQuery) -> Sequence[Video]:
        """Return videos matching the query (unfiltered by resolution)."""
        ...
