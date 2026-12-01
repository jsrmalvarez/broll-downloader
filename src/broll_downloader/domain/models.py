"""Domain models for the b-roll downloader."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class Resolution(Enum):
    """Common video resolution tiers (height in pixels)."""

    P480 = 480
    P720 = 720
    P1080 = 1080
    P1440 = 1440
    P2160 = 2160

    @classmethod
    def from_height(cls, height: int) -> Resolution:
        for res in sorted(cls, key=lambda r: r.value, reverse=True):
            if height >= res.value:
                return res
        return cls.P480

    @classmethod
    def parse(cls, value: str | int) -> Resolution:
        if isinstance(value, int):
            return cls.from_height(value)
        text = value.strip().lower().replace("p", "")
        try:
            return cls.from_height(int(text))
        except ValueError as exc:
            raise ValueError(f"Unknown resolution: {value}") from exc

    def label(self) -> str:
        return f"{self.value}p"


@dataclass(frozen=True)
class Video:
    id: str
    title: str
    page_url: str
    thumbnail_url: str
    resolution_height: int
    duration_seconds: float = 0.0
    platform: str = "vecteezy"
    aspect_ratio: str = "16:9"

    @property
    def resolution(self) -> Resolution:
        return Resolution.from_height(self.resolution_height)

    def meets_min_resolution(self, minimum: Resolution) -> bool:
        return self.resolution_height >= minimum.value


@dataclass(frozen=True)
class SearchQuery:
    text: str
    platform: str = "vecteezy"

    def slug(self) -> str:
        return "-".join(self.text.strip().lower().split())


class DownloadStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class DownloadJob:
    video_id: str
    status: DownloadStatus = DownloadStatus.PENDING
    output_path: Optional[Path] = None
    error: Optional[str] = None


class DownloadEventKind(Enum):
    STARTED = "started"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"
    PAUSE = "pause"
    DONE = "done"


@dataclass(frozen=True)
class DownloadEvent:
    """Progress signal while marked videos are downloaded sequentially."""

    kind: DownloadEventKind
    video_id: Optional[str] = None
    title: Optional[str] = None
    job: Optional[DownloadJob] = None
    seconds: Optional[float] = None
    jobs: Optional[tuple[DownloadJob, ...]] = None


@dataclass
class PlatformSettings:
    """Per-platform download behaviour."""

    platform: str = "vecteezy"
    pause_between_downloads_seconds: float = 10.0
    isolated_http_session: bool = True


@dataclass
class Settings:
    download_folder: Path = field(
        default_factory=lambda: Path.home() / "Downloads" / "broll"
    )
    min_resolution: Resolution = Resolution.P1080
    platform: PlatformSettings = field(default_factory=PlatformSettings)
    mock_mode: bool = True


@dataclass(frozen=True)
class VideoInfo:
    """Technical metadata for a downloaded (or mock) video file."""

    video_id: str
    path: Path
    duration_seconds: float
    width: int
    height: int
    aspect_ratio: str
    encoding: str
    audio_channels: int
    frame_rate: float = 30.0
