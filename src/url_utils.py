from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlparse


@dataclass(frozen=True)
class URLInfo:
    url: str
    is_playlist: bool
    video_id: Optional[str] = None
    playlist_id: Optional[str] = None
    playlist_index: Optional[int] = None


def parse_youtube_url(url: str) -> URLInfo:
    """Detect whether a YouTube URL points to a playlist or a single video."""
    url = url.strip()
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)

    playlist_id = qs.get("list", [None])[0]
    index_str = qs.get("index", [None])[0]
    playlist_index = int(index_str) if index_str and index_str.isdigit() else None

    # Extract video ID
    video_id: Optional[str] = None
    if "youtu.be" in parsed.hostname or "youtube.com" in parsed.hostname:
        if "youtu.be" in parsed.hostname:
            video_id = parsed.path.lstrip("/").split("/")[0] or None
        else:
            video_id = qs.get("v", [None])[0]

    # A URL with a playlist parameter
    if playlist_id:
        clean_url = f"https://www.youtube.com/playlist?list={playlist_id}"
        # If index= is present, user wants a specific video from the playlist
        if playlist_index is not None and video_id:
            return URLInfo(url=clean_url, is_playlist=True, video_id=video_id, playlist_id=playlist_id, playlist_index=playlist_index)
        return URLInfo(url=clean_url, is_playlist=True, video_id=video_id, playlist_id=playlist_id)

    if video_id:
        return URLInfo(url=url, is_playlist=False, video_id=video_id)

    # Fallback: could be a channel or other URL; treat as playlist and let yt-dlp decide
    return URLInfo(url=url, is_playlist=True)
