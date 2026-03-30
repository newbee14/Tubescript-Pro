from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")


def _require(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if not val:
        print(f"ERROR: Missing required env variable '{key}'. See .env.example", file=sys.stderr)
        sys.exit(1)
    return val


LLM_API_BASE_URL: str = _require("LLM_API_BASE_URL")
LLM_API_KEY: str = _require("LLM_API_KEY")
LLM_MODEL: str = os.environ.get("LLM_MODEL", "claude-sonnet-4-20250514").strip()
LLM_MAX_OUTPUT_TOKENS: int = int(os.environ.get("LLM_MAX_OUTPUT_TOKENS", "16384"))
