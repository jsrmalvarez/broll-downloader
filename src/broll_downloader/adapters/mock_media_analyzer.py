"""Mock media analyzer — plausible metadata without ffprobe."""

from __future__ import annotations

from pathlib import Path

from broll_downloader.domain.models import VideoInfo


class MockMediaAnalyzer:
    """Return canned technical info and write a tiny JPEG-like placeholder."""

    def __init__(self, catalog: dict[str, dict] | None = None) -> None:
        # Optional overrides keyed by video_id
        self._catalog = catalog or {}

    def get_info(self, video_id: str, path: Path) -> VideoInfo:
        meta = self._catalog.get(video_id, {})
        width = int(meta.get("width", 1920))
        height = int(meta.get("height", 1080))
        return VideoInfo(
            video_id=video_id,
            path=path,
            duration_seconds=float(meta.get("duration_seconds", 10.0)),
            width=width,
            height=height,
            aspect_ratio=str(meta.get("aspect_ratio", _aspect(width, height))),
            encoding=str(meta.get("encoding", "h264")),
            audio_channels=int(meta.get("audio_channels", 2)),
            frame_rate=float(meta.get("frame_rate", 30.0)),
        )

    def get_frame_at_percent(self, path: Path, percent: float, output: Path) -> Path:
        output.parent.mkdir(parents=True, exist_ok=True)
        # Minimal valid-ish JPEG header bytes + marker text (not a real decoder image)
        payload = (
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            + f"MOCK_FRAME path={path.name} percent={percent}".encode("utf-8")
            + b"\xff\xd9"
        )
        output.write_bytes(payload)
        return output


def _aspect(width: int, height: int) -> str:
    from math import gcd

    g = gcd(width, height) or 1
    return f"{width // g}:{height // g}"
