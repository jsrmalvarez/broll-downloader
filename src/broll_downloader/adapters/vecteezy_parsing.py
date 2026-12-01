"""Parse Vecteezy HTML for search results and download options."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html import unescape
from math import gcd
from typing import Iterable
from urllib.parse import urljoin

from broll_downloader.domain.models import Video

BASE_URL = "https://www.vecteezy.com"

_ISO_DURATION = re.compile(
    r"PT(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?",
    re.I,
)
_SIZE_OPTION = re.compile(
    r"<button(?P<attrs>[^>]*data-test-id="
    r'"(?P<size>original|x-large|large|medium|small)"[^>]*)>'
    r"(?P<body>[\s\S]*?)</button>",
    re.I,
)
_PRO_FLAG = re.compile(
    r'data-resource-id="(?P<id>\d+)"(?P<body>[\s\S]{0,250}?data-pro="(?P<pro>true|false)")'
    r'|data-pro="(?P<pro2>true|false)"(?P<body2>[\s\S]{0,250}?data-resource-id="(?P<id2>\d+)")',
    re.I,
)


@dataclass(frozen=True)
class DownloadSizeOption:
    size: str
    label: str
    height: int
    url: str
    free: bool


def search_slug(text: str) -> str:
    return "-".join(text.strip().lower().split())


def parse_iso_duration(value: str | None) -> float:
    if not value:
        return 0.0
    match = _ISO_DURATION.fullmatch(value.strip())
    if not match:
        return 0.0
    hours = float(match.group("hours") or 0)
    minutes = float(match.group("minutes") or 0)
    seconds = float(match.group("seconds") or 0)
    return hours * 3600 + minutes * 60 + seconds


def label_to_height(label: str) -> int:
    text = label.lower()
    if "2160" in text or "4k" in text:
        return 2160
    if "1440" in text:
        return 1440
    if "1080" in text:
        return 1080
    if "720" in text:
        return 720
    if "480" in text:
        return 480
    return 0


def aspect_ratio(width: int, height: int) -> str:
    g = gcd(width, height) or 1
    return f"{width // g}:{height // g}"


def parse_pro_flags(html: str) -> dict[str, bool]:
    flags: dict[str, bool] = {}
    for match in _PRO_FLAG.finditer(html):
        video_id = match.group("id") or match.group("id2")
        pro = match.group("pro") or match.group("pro2")
        if video_id and pro:
            flags[video_id] = pro.lower() == "true"
    return flags


def parse_search_videos(html: str) -> list[Video]:
    """Extract listing videos from search HTML (VideoObject JSON-LD)."""
    pro_flags = parse_pro_flags(html)
    videos: list[Video] = []
    seen: set[str] = set()
    for raw in re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S
    ):
        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError:
            continue
        if not isinstance(data, dict) or data.get("@type") != "VideoObject":
            continue
        page_url = str(data.get("acquireLicensePage") or "")
        if "/video/" not in page_url:
            continue
        slug = page_url.rstrip("/").split("/")[-1]
        numeric_id = slug.split("-", 1)[0]
        if numeric_id in seen:
            continue
        # Free workflow only for now.
        if pro_flags.get(numeric_id, False):
            continue
        seen.add(numeric_id)
        title = str(data.get("name") or slug)
        thumb = str(data.get("thumbnailUrl") or "")
        duration = parse_iso_duration(
            data.get("duration") if isinstance(data.get("duration"), str) else None
        )
        videos.append(
            Video(
                id=f"vz-{numeric_id}",
                title=title,
                page_url=page_url
                if page_url.startswith("http")
                else urljoin(BASE_URL, page_url),
                thumbnail_url=thumb,
                resolution_height=0,  # filled by detail enrichment
                duration_seconds=duration,
                platform="vecteezy",
                aspect_ratio="16:9",
            )
        )
    return videos


def parse_download_options(html: str, page_url: str) -> list[DownloadSizeOption]:
    options: list[DownloadSizeOption] = []
    for match in _SIZE_OPTION.finditer(html):
        size = match.group("size")
        attrs = match.group("attrs")
        body = match.group("body")
        url_match = re.search(r'data-download-dl-size-url-param="([^"]+)"', attrs)
        label_match = re.search(r"<b>([^<]+)</b>", body, re.I)
        if not url_match or not label_match:
            continue
        label = unescape(label_match.group(1)).strip()
        rel = unescape(url_match.group(1))
        url = rel if rel.startswith("http") else urljoin(BASE_URL, rel)
        action = re.search(r'data-action="([^"]+)"', attrs)
        free = bool(action and "handleDownload" in action.group(1))
        options.append(
            DownloadSizeOption(
                size=size,
                label=label,
                height=label_to_height(label),
                url=url,
                free=free,
            )
        )
    return options


def choose_download_option(
    options: Iterable[DownloadSizeOption], *, min_height: int
) -> DownloadSizeOption | None:
    """Pick the smallest free option that still meets min_height (prefer exact tier)."""
    eligible = [
        opt for opt in options if opt.free and opt.height >= min_height and opt.url
    ]
    if not eligible:
        return None
    return sorted(eligible, key=lambda opt: (opt.height, opt.size))[0]


def max_free_height(options: Iterable[DownloadSizeOption]) -> int:
    heights = [opt.height for opt in options if opt.free and opt.height > 0]
    return max(heights) if heights else 0


def extract_csrf(html: str) -> str | None:
    match = re.search(r'name="csrf-token" content="([^"]+)"', html)
    return match.group(1) if match else None
