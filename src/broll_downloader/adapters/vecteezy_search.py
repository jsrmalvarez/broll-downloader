"""Live Vecteezy search adapter."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Sequence

import httpx

from broll_downloader.adapters.vecteezy_parsing import (
    BASE_URL,
    max_free_height,
    parse_download_options,
    parse_search_videos,
    search_slug,
)
from broll_downloader.domain.models import SearchQuery, Video
from broll_downloader.ports.search import SearchProgress

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


class VecteezySearch:
    """Fetch Vecteezy free-video search results over HTTP."""

    def __init__(
        self,
        *,
        timeout: float = 30.0,
        enrich_workers: int = 6,
        max_enrich: int = 40,
    ) -> None:
        self._timeout = timeout
        self._enrich_workers = enrich_workers
        self._max_enrich = max_enrich

    def search(
        self,
        query: SearchQuery,
        on_progress: SearchProgress | None = None,
    ) -> Sequence[Video]:
        def emit(event: dict) -> None:
            if on_progress is not None:
                on_progress(event)

        slug = search_slug(query.text)
        url = f"{BASE_URL}/free-videos/{slug}"
        emit({"event": "fetching_listing", "url": url})
        with httpx.Client(
            follow_redirects=True, timeout=self._timeout, headers=DEFAULT_HEADERS
        ) as client:
            response = client.get(url, headers={**DEFAULT_HEADERS, "Accept": "text/html"})
            response.raise_for_status()
            videos = parse_search_videos(response.text)
        emit({"event": "listed", "count": len(videos)})
        return self._enrich_resolutions(videos, emit)

    def _enrich_resolutions(
        self,
        videos: list[Video],
        emit,
    ) -> list[Video]:
        targets = videos[: self._max_enrich]
        total = len(targets)
        if total == 0:
            return videos

        emit({"event": "enriching_start", "total": total})
        enriched: dict[str, Video] = {}
        done = 0

        def enrich(video: Video) -> Video:
            with httpx.Client(
                follow_redirects=True,
                timeout=self._timeout,
                headers=DEFAULT_HEADERS,
            ) as client:
                detail = client.get(
                    video.page_url, headers={**DEFAULT_HEADERS, "Accept": "text/html"}
                )
                detail.raise_for_status()
                options = parse_download_options(detail.text, video.page_url)
                height = max_free_height(options)
            return Video(
                id=video.id,
                title=video.title,
                page_url=video.page_url,
                thumbnail_url=video.thumbnail_url,
                resolution_height=height,
                duration_seconds=video.duration_seconds,
                platform=video.platform,
                aspect_ratio=video.aspect_ratio,
            )

        with ThreadPoolExecutor(max_workers=self._enrich_workers) as pool:
            futures = {pool.submit(enrich, video): video for video in targets}
            for future in as_completed(futures):
                video = futures[future]
                done += 1
                try:
                    enriched[video.id] = future.result()
                    height = enriched[video.id].resolution_height
                    emit(
                        {
                            "event": "enriching",
                            "done": done,
                            "total": total,
                            "video_id": video.id,
                            "title": video.title,
                            "resolution_height": height,
                            "ok": True,
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    emit(
                        {
                            "event": "enriching",
                            "done": done,
                            "total": total,
                            "video_id": video.id,
                            "title": video.title,
                            "ok": False,
                            "error": str(exc),
                        }
                    )

        emit({"event": "enriched", "count": len(enriched), "total": total})
        return [enriched.get(video.id, video) for video in videos]
