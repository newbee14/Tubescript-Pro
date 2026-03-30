from __future__ import annotations

import json
import re
import time
import warnings
from pathlib import Path
from typing import Optional

import requests

from .config import LLM_API_BASE_URL, LLM_API_KEY, LLM_MODEL, LLM_MAX_OUTPUT_TOKENS

warnings.filterwarnings("ignore", message="Unverified HTTPS request")

# ─── Constants ───────────────────────────────────────────────────────────────

MAX_RETRIES = 3
RETRY_DELAY = 10
CHUNK_LINES = 500


# ─── Prompt builders ─────────────────────────────────────────────────────────

def _build_system_prompt(translate_to: Optional[str] = None) -> str:
    """Build the system prompt for diarization and optional translation."""

    translation_block = ""
    if translate_to:
        translation_block = f"""
TRANSLATION:
- Translate the entire transcript into {translate_to}.
- Natural, fluent {translate_to}.
- If the input is already in {translate_to}, clean it up (fix fragmented auto-caption lines) but do NOT change the meaning.
"""
    else:
        translation_block = """
LANGUAGE:
- Keep the transcript in its original language.
- Clean up fragmented auto-caption lines into proper sentences.
"""

    return f"""You are processing a raw transcript from a YouTube video.
The transcript may be in any language and may contain auto-generated captions.

TASK: Perform speaker diarization (identify and label who is speaking).
{translation_block}
SPEAKERS:
- Label speakers as "Person1", "Person2", "Person3", etc. in the order they first appear.
- Identify speaker changes based on context: questions vs answers, conversation flow, topic shifts, tone.
- If only one speaker is present, label everything as "Person1".

SPEAKER IDENTIFICATION RULES:
- The first person to speak is Person1.
- When a new distinct voice/speaker appears, assign the next number (Person2, Person3, etc.).
- Short affirmations like "okay", "yes", "right" — attribute to whoever is listening at that point.
- Use surrounding context to determine who is speaking when unclear.

OUTPUT FORMAT:
- Every line MUST start with a speaker label like "Person1: ", "Person2: ", etc.
- Each speaker turn on its own paragraph.
- Blank line between speaker turns.
- NO preamble, NO notes, NO commentary — output ONLY the diarised transcript.

CRITICAL: You MUST process the ENTIRE transcript. Do NOT summarize, skip, abbreviate, or condense ANY part. Every single sentence must appear in full. Never use placeholders like "[conversation continues]" or bullet-point summaries.
"""


def _build_prompt(
    transcript_text: str,
    translate_to: Optional[str] = None,
    continuation_context: str = "",
) -> str:
    parts = [_build_system_prompt(translate_to)]

    if continuation_context:
        parts.append(
            f"\nCONTINUATION: The output so far ended with:\n"
            f"---\n{continuation_context}\n---\n"
            f"Continue from where this left off. Maintain speaker continuity.\n"
        )

    parts.append(f"\nTRANSCRIPT:\n{transcript_text}")
    return "\n".join(parts)


# ─── LLM API call ────────────────────────────────────────────────────────────

def _call_llm(prompt: str) -> str:
    """Call the LLM API with retries."""

    url = f"{LLM_API_BASE_URL}/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
        "x-api-key": LLM_API_KEY,
        "anthropic-version": "2023-06-01",
    }
    body = {
        "model": LLM_MODEL,
        "max_tokens": LLM_MAX_OUTPUT_TOKENS,
        "messages": [{"role": "user", "content": prompt}],
    }

    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.post(
                url, headers=headers, json=body,
                timeout=600, verify=False,
            )
            if resp.status_code == 200:
                return resp.json()["content"][0]["text"]

            elif resp.status_code == 429:
                wait = RETRY_DELAY * (attempt + 1)
                print(f"    Rate limited. Waiting {wait}s...")
                time.sleep(wait)
                continue

            elif resp.status_code in (502, 503, 504):
                wait = RETRY_DELAY * (attempt + 1)
                print(f"    Server error {resp.status_code}. Waiting {wait}s...")
                time.sleep(wait)
                continue

            else:
                print(f"    HTTP {resp.status_code}: {resp.text[:300]}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)

        except requests.exceptions.Timeout:
            print(f"    Timeout on attempt {attempt + 1}/{MAX_RETRIES}")
            time.sleep(RETRY_DELAY)

        except Exception as e:
            print(f"    Error: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY)

    raise RuntimeError(f"LLM API call failed after {MAX_RETRIES} attempts")


# ─── Formatting ──────────────────────────────────────────────────────────────

def _format_output(text: str) -> str:
    """Ensure proper formatting: blank line between each speaker turn."""
    text = text.strip()
    # Add blank line before each Person label
    text = re.sub(r"\n*(?=Person\d+: )", "\n\n", text)
    # Collapse 3+ newlines into 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.lstrip("\n")
    return text


# ─── Public API ──────────────────────────────────────────────────────────────

def process_transcript(
    content: str,
    translate_to: Optional[str] = None,
) -> str:
    """Process a single transcript: diarize and optionally translate.

    Args:
        content: Raw transcript text.
        translate_to: Target language name (e.g. "English"). None to skip translation.

    Returns:
        Diarised (and optionally translated) transcript text.
    """
    content = content.strip()
    if not content:
        return ""

    # Skip if already processed
    if re.match(r"^Person\d+: ", content):
        return content

    lines = content.split("\n")
    total_lines = len(lines)

    if total_lines <= CHUNK_LINES:
        prompt = _build_prompt(content, translate_to=translate_to)
        result = _call_llm(prompt)
        return _format_output(result)

    # Multi-chunk processing
    num_chunks = (total_lines + CHUNK_LINES - 1) // CHUNK_LINES
    results = []
    prev_context = ""

    for idx in range(0, total_lines, CHUNK_LINES):
        chunk_num = idx // CHUNK_LINES + 1
        chunk_text = "\n".join(lines[idx : idx + CHUNK_LINES])

        print(f"      chunk {chunk_num}/{num_chunks}...")
        prompt = _build_prompt(
            chunk_text,
            translate_to=translate_to,
            continuation_context=prev_context,
        )
        result = _call_llm(prompt)
        results.append(result.strip())

        tail_lines = [l for l in result.strip().split("\n") if l.strip()]
        prev_context = "\n".join(tail_lines[-5:])

        if chunk_num < num_chunks:
            time.sleep(2)

    return _format_output("\n\n".join(results))


def process_file(
    input_path: Path,
    output_path: Path,
    translate_to: Optional[str] = None,
) -> int:
    """Process a single transcript file.

    Returns:
        Number of characters written, or 0 if skipped.
    """
    content = input_path.read_text(encoding="utf-8").strip()
    if not content:
        return 0

    result = process_transcript(content, translate_to=translate_to)
    if not result:
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result + "\n", encoding="utf-8")
    return len(result)
