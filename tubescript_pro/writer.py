from __future__ import annotations

import os
import re
from pathlib import Path


_FILENAME_SAFE_CHARS_RE = re.compile(r"[^a-zA-Z0-9._()\- ]+")


def sanitize_folder_name(name: str, max_len: int = 120) -> str:
    cleaned = _FILENAME_SAFE_CHARS_RE.sub(" ", name).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return (cleaned or "playlist")[:max_len]


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_text_atomic(target: Path, text: str) -> None:
    ensure_dir(target.parent)

    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)
