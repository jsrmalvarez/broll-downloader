"""Port for searching videos on a platform."""

from __future__ import annotations

from typing import Any, Callable, Protocol, Sequence

from broll_downloader.domain.models import SearchQuery, Video

SearchProgress = Callable[[dict[str, Any]], None]


class VideoSearchPort(Protocol):
    """Search a stock-video platform and return candidate videos."""

    def search(
        self,
        query: SearchQuery,
        on_progress: SearchProgress | None = None,
    ) -> Sequence[Video]:
        """Return videos matching the query (unfiltered by resolution)."""
        ...
