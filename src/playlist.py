from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from yt_dlp import YoutubeDL


@dataclass(frozen=True)
class PlaylistEntry:
    index: int
    video_id: str
    title: str
    url: str


def _as_watch_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}&hl=en&gl=US"


def get_playlist_entries(playlist_url: str) -> Tuple[str, List[PlaylistEntry]]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "noplaylist": False,
    }

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(playlist_url, download=False)

    playlist_title = info.get("title") or "playlist"

    entries_raw = info.get("entries") or []
    entries: List[PlaylistEntry] = []

    for i, e in enumerate(entries_raw, start=1):
        if not isinstance(e, dict):
            continue

        video_id: Optional[str] = e.get("id") or e.get("url")
        if not video_id:
            continue

        title = e.get("title") or "video"
        url = _as_watch_url(video_id)

        entries.append(PlaylistEntry(index=i, video_id=video_id, title=title, url=url))

    return playlist_title, entries
