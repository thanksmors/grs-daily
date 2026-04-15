#!/usr/bin/env python3
"""Fetch the daily briefing from the Perplexity API.

Orchestrates four parallel calls (p1..p4) with structured-output JSON schemas
and writes validated responses to briefings/YYYY-MM/YYYY-MM-DD/raw/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
BRIEFINGS = ROOT / "briefings"
PROMPTS = ROOT / "prompts"
SCHEMAS = ROOT / "schemas"

PPLX_URL = "https://api.perplexity.ai/chat/completions"
MODEL = "sonar-pro"
TEMPERATURE = 0.2
MAX_TOKENS = 4000
MAX_RETRIES = 3
BACKOFF_SECONDS = (2, 6, 18)

SECTION_IDS = ("p1", "p2", "p3", "p4")


def today_ph() -> date:
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def day_dir(briefings_root: Path, d: date) -> Path:
    return briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat()


def raw_is_complete(day: Path) -> bool:
    raw = day / "raw"
    return all((raw / f"{n}.json").exists() for n in SECTION_IDS)


def _read(path: Path) -> str:
    return path.read_text().strip()


def main() -> int:  # pragma: no cover - wired in later tasks
    raise SystemExit("fetch-briefings.py main() not implemented yet")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
