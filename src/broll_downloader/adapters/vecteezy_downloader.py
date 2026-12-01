"""Live Vecteezy downloader — one isolated HTTP session per download."""

from __future__ import annotations

from pathlib import Path

import httpx

from broll_downloader.adapters.download_paths import video_target_path
from broll_downloader.adapters.vecteezy_parsing import (
    choose_download_option,
    extract_csrf,
    parse_download_options,
)
from broll_downloader.domain.models import Video

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


class VecteezyDownloader:
    """
    Download a Vecteezy free video at/above the requested minimum height.

    Each `download` call uses a fresh HTTP client (cookies not reused).
    """

    def __init__(self, *, min_height: int = 1080, timeout: float = 120.0) -> None:
        self._min_height = min_height
        self._timeout = timeout

    def with_min_height(self, min_height: int) -> "VecteezyDownloader":
        return VecteezyDownloader(min_height=min_height, timeout=self._timeout)

    def target_path(self, video: Video, destination: Path) -> Path:
        return video_target_path(video, destination, suffix=".mp4")

    def download(self, video: Video, destination: Path) -> Path:
        destination.mkdir(parents=True, exist_ok=True)
        path = self.target_path(video, destination)

        with httpx.Client(
            follow_redirects=True, timeout=self._timeout, headers=DEFAULT_HEADERS
        ) as client:
            page = client.get(
                video.page_url, headers={**DEFAULT_HEADERS, "Accept": "text/html"}
            )
            page.raise_for_status()
            csrf = extract_csrf(page.text)
            options = parse_download_options(page.text, video.page_url)
            chosen = choose_download_option(options, min_height=self._min_height)
            if chosen is None:
                raise RuntimeError(
                    f"No free Vecteezy download >= {self._min_height}p for {video.id}"
                )

            api_headers = {
                **DEFAULT_HEADERS,
                "Referer": video.page_url,
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/javascript",
            }
            if csrf:
                api_headers["X-CSRF-Token"] = csrf

            api_response = client.get(chosen.url, headers=api_headers)
            api_response.raise_for_status()
            payload = api_response.json()
            if payload.get("type") != "download" or not payload.get("url"):
                raise RuntimeError(
                    f"Vecteezy download API failed for {video.id}: {payload}"
                )

            file_response = client.get(
                payload["url"],
                headers={
                    **DEFAULT_HEADERS,
                    "Referer": video.page_url,
                    "Accept": "*/*",
                },
            )
            file_response.raise_for_status()
            if not file_response.content.startswith(b"\x00\x00\x00"):
                # ftyp boxes vary; still require non-trivial payload
                if len(file_response.content) < 1024:
                    raise RuntimeError(f"Download payload too small for {video.id}")

            path.write_bytes(file_response.content)
            return path
