"""Pydantic request/response schemas for the REST API."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class VideoOut(BaseModel):
    id: str
    title: str
    page_url: str
    thumbnail_url: str
    resolution_height: int
    duration_seconds: float
    platform: str
    aspect_ratio: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    platform: str = "vecteezy"


class MarkRequest(BaseModel):
    video_id: str


class SettingsOut(BaseModel):
    download_folder: str
    min_resolution: str
    pause_between_downloads_seconds: float
    mock_mode: bool
    platform: str


class SettingsUpdate(BaseModel):
    download_folder: Optional[str] = None
    min_resolution: Optional[str] = None
    pause_between_downloads_seconds: Optional[float] = None
    mock_mode: Optional[bool] = None


class DownloadJobOut(BaseModel):
    video_id: str
    status: str
    output_path: Optional[str] = None
    error: Optional[str] = None


class VideoInfoOut(BaseModel):
    video_id: str
    path: str
    duration_seconds: float
    width: int
    height: int
    aspect_ratio: str
    encoding: str
    audio_channels: int
    frame_rate: float


class FrameRequest(BaseModel):
    percent: float = Field(ge=0, le=100, default=25.0)


class FrameOut(BaseModel):
    video_id: str
    percent: float
    path: str
