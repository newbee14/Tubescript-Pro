from __future__ import annotations

import random
import sys
import time
from pathlib import Path
from typing import Optional

from tqdm import tqdm

from .playlist import get_playlist_entries, PlaylistEntry
from .scrape_video import fetch_transcript
from .url_utils import parse_youtube_url, URLInfo
from .writer import sanitize_folder_name, write_text_atomic


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _sleep_jitter(min_s: float, max_s: float) -> None:
    time.sleep(random.uniform(min_s, max_s))


def _index_width(total: int) -> int:
    return max(3, len(str(total)))


def _prompt(msg: str, default: str = "") -> str:
    """Prompt user for input with optional default."""
    if default:
        raw = input(f"{msg} [{default}]: ").strip()
        return raw or default
    return input(f"{msg}: ").strip()


def _confirm(msg: str, default: bool = False) -> bool:
    """Yes/no prompt."""
    suffix = "[Y/n]" if default else "[y/N]"
    raw = input(f"{msg} {suffix}: ").strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes")


# ─── Step 1: Download transcripts ────────────────────────────────────────────

def _download_single_video(
    video_id: str,
    out_dir: Path,
) -> Optional[Path]:
    """Download transcript for a single video. Returns the output path or None."""
    try:
        result = fetch_transcript(video_id)
        out_file = out_dir / f"{video_id}.txt"
        write_text_atomic(out_file, result.transcript_text + "\n")
        return out_file
    except Exception as e:
        print(f"  ERROR: {e}", file=sys.stderr)
        return None


def _download_playlist(
    url: str,
    out_dir: Path,
    retries: int = 2,
) -> tuple[Path, int, int]:
    """Download transcripts for a playlist. Returns (output_dir, success_count, fail_count)."""
    playlist_title, entries = get_playlist_entries(url)
    if not entries:
        print("No playlist entries found.", file=sys.stderr)
        return out_dir, 0, 0

    print(f"  Playlist: {playlist_title} ({len(entries)} videos)")

    playlist_dir = out_dir / sanitize_folder_name(playlist_title)
    width = _index_width(len(entries))
    failed = 0
    skipped = 0

    for entry in tqdm(entries, desc="  Downloading", unit="video"):
        out_file = playlist_dir / f"{entry.index:0{width}d} - {entry.video_id}.txt"
        if out_file.exists():
            skipped += 1
            continue

        last_err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                result = fetch_transcript(entry.video_id)
                write_text_atomic(out_file, result.transcript_text + "\n")
                last_err = None
                break
            except Exception as e:
                last_err = e
                if attempt < retries:
                    _sleep_jitter(1.0, 2.5)

        if last_err is not None:
            failed += 1
            tqdm.write(
                f"  [{entry.index}] {entry.video_id} FAILED: {last_err}"
            )

        _sleep_jitter(0.3, 1.0)

    success = len(entries) - failed - skipped
    return playlist_dir, success, failed


# ─── Step 2: Diarization + Translation ───────────────────────────────────────

def _process_files(
    transcript_dir: Path,
    output_dir: Path,
    diarize: bool = False,
    translate_to: Optional[str] = None,
) -> None:
    """Run diarization and/or translation on all transcript files."""
    # Lazy import so config is only loaded if needed
    from .diarize import process_file

    files = sorted(transcript_dir.glob("*.txt"))
    if not files:
        print("  No transcript files found to process.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"  Processing {len(files)} file(s)...")
    failed = 0

    for i, fpath in enumerate(tqdm(files, desc="  Processing", unit="file")):
        out_file = output_dir / fpath.name
        if out_file.exists():
            # Skip already-processed files
            content = out_file.read_text(encoding="utf-8").strip()
            if content.startswith("Person"):
                continue

        try:
            chars = process_file(
                input_path=fpath,
                output_path=out_file,
                translate_to=translate_to,
            )
            if chars:
                tqdm.write(f"  ✓ {fpath.name} ({chars:,} chars)")
            time.sleep(3)
        except KeyboardInterrupt:
            print("\n  Interrupted! Partial progress saved.")
            sys.exit(1)
        except Exception as e:
            failed += 1
            tqdm.write(f"  ✗ {fpath.name}: {e}")

    if failed:
        print(f"\n  Done with {failed} failure(s). Re-run to retry.")
    else:
        print(f"\n  All files processed. Output: {output_dir}")


# ─── Main interactive CLI ────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    print()
    print("=" * 55)
    print("  TubeScript Pro")
    print("  Extract, Diarize & Translate YouTube transcripts")
    print("=" * 55)
    print()

    # ── Step 1: Get URL ──────────────────────────────────────────────────
    url = _prompt("Enter YouTube URL (playlist or single video)")
    if not url:
        print("No URL provided. Exiting.")
        return 1

    url_info = parse_youtube_url(url)
    out_root = Path("./transcripts")

    # ── Step 2: Download transcripts ─────────────────────────────────────
    print()
    transcript_dir: Path

    if url_info.is_playlist and url_info.playlist_index is not None and url_info.video_id:
        # Specific video from a playlist (URL had index= param)
        print(f"Detected: Single video from playlist (index {url_info.playlist_index})")
        transcript_dir = out_root / "singles"
        result = _download_single_video(url_info.video_id, transcript_dir)
        if result:
            print(f"  ✓ Transcript saved → {result}")
        else:
            print("  Failed to download transcript.")
            return 1
    elif url_info.is_playlist:
        print("Detected: Playlist")
        transcript_dir, success, failed = _download_playlist(url_info.url, out_root)
        print(f"\n  ✓ {success} transcript(s) downloaded", end="")
        if failed:
            print(f" ({failed} failed)", end="")
        print(f" → {transcript_dir}")
    else:
        print(f"Detected: Single video ({url_info.video_id})")
        transcript_dir = out_root / "singles"
        result = _download_single_video(url_info.video_id, transcript_dir)
        if result:
            print(f"  ✓ Transcript saved → {result}")
        else:
            print("  Failed to download transcript.")
            return 1

    # ── Step 3: Diarization ──────────────────────────────────────────────
    print()
    do_diarize = _confirm("Would you like to perform Speaker Diarization?", default=False)

    translate_to: Optional[str] = None
    do_translate = _confirm("Would you like to translate the transcripts?", default=False)
    if do_translate:
        translate_to = _prompt("Target language for translation (e.g. English, Hindi, Spanish)", "English")

    if not do_diarize and not do_translate:
        print("\nDone! Transcripts saved without processing.")
        return 0

    if do_diarize and not do_translate:
        print("\nStarting Speaker Diarization...")
    elif not do_diarize and do_translate:
        print(f"\nStarting Translation to {translate_to}...")
    else:
        print(f"\nStarting Speaker Diarization + Translation to {translate_to}...")

    output_dir = Path("./transcripts_processed")
    # Preserve folder structure
    if transcript_dir.name != out_root.name:
        proc_dir = output_dir / transcript_dir.name
    else:
        proc_dir = output_dir

    _process_files(
        transcript_dir=transcript_dir,
        output_dir=proc_dir,
        diarize=do_diarize,
        translate_to=translate_to,
    )

    print("\nAll done!")
    return 0
