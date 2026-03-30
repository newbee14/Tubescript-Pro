from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

from youtube_transcript_api import YouTubeTranscriptApi

_api = YouTubeTranscriptApi()


@dataclass(frozen=True)
class TranscriptResult:
    transcript_text: str
    language: str


def fetch_transcript(
    video_id: str,
    preferred_langs: Sequence[str] = ("en", "hi"),
) -> TranscriptResult:
    transcript_list = _api.list(video_id)

    transcript = None
    lang = ""

    try:
        transcript = transcript_list.find_transcript(list(preferred_langs))
        lang = transcript.language_code
    except Exception:
        pass

    if transcript is None:
        try:
            transcript = transcript_list.find_generated_transcript(list(preferred_langs))
            lang = transcript.language_code + " (auto)"
        except Exception:
            pass

    if transcript is None:
        for t in transcript_list:
            transcript = t
            lang = t.language_code
            break

    if transcript is None:
        raise RuntimeError(f"No transcript available for video {video_id}")

    fetched = transcript.fetch()
    snippets: List[str] = []
    for entry in fetched.snippets:
        text = entry.text.strip() if hasattr(entry, 'text') else str(entry).strip()
        if text:
            snippets.append(text)

    if not snippets:
        raise RuntimeError(f"Transcript fetched but empty for video {video_id}")

    return TranscriptResult(
        transcript_text="\n".join(snippets),
        language=lang,
    )
