"""Outbound ports (interfaces) for adapters."""

from broll_downloader.ports.browser import BrowserOpener
from broll_downloader.ports.download import VideoDownloader
from broll_downloader.ports.media import MediaAnalyzer
from broll_downloader.ports.search import VideoSearchPort
from broll_downloader.ports.settings import SettingsStore

__all__ = [
    "BrowserOpener",
    "MediaAnalyzer",
    "SettingsStore",
    "VideoDownloader",
    "VideoSearchPort",
]
