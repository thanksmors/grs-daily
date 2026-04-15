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

from jsonschema import Draft202012Validator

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


def _load_schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMAS / name).read_text())


def _prompt(name: str) -> str:
    return _read(PROMPTS / f"{name}.md")


def build_request(section: str, today: date) -> dict[str, Any]:
    """Construct the Perplexity request payload for a section."""
    base: dict[str, Any] = {
        "model": MODEL,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "return_related_questions": False,
        "return_images": False,
    }

    if section in ("p1", "p2", "p3"):
        system = _prompt("_system_analyst")
        schema = _load_schema("news_section.json")
        base["search_recency_filter"] = "week"
    elif section == "p4":
        system = _prompt("_system_events")
        schema = _load_schema("events_section.json")
        after = (today - timedelta(days=180)).isoformat()
        before = (today + timedelta(days=365)).isoformat()
        base["search_after_date_filter"] = after
        base["search_before_date_filter"] = before
    else:
        raise ValueError(f"unknown section: {section}")

    if section in ("p2", "p3"):
        base["web_search_options"] = {"user_location": {"country": "PH"}}

    base["response_format"] = {
        "type": "json_schema",
        "json_schema": {"schema": schema},
    }
    base["messages"] = [
        {"role": "system", "content": system},
        {"role": "user", "content": _prompt(section)},
    ]
    return base


def validate_payload(section: str, payload: dict[str, Any]) -> None:
    """Raise jsonschema.ValidationError if payload doesn't match the section schema."""
    schema_name = "events_section.json" if section == "p4" else "news_section.json"
    schema = _load_schema(schema_name)
    Draft202012Validator(schema).validate(payload)


_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def sentence_count_warnings(items: list[dict[str, Any]], field: str, prefix: str) -> list[str]:
    """Return a list of warning strings for items whose field isn't exactly 2 sentences."""
    warnings: list[str] = []
    for idx, item in enumerate(items, start=1):
        text = item.get(field, "")
        count = len(_SENTENCE_END.findall(text))
        if count != 2:
            warnings.append(f"{prefix} item {idx}: {count} sentences in {field} (expected 2)")
    return warnings


def main() -> int:  # pragma: no cover - wired in later tasks
    raise SystemExit("fetch-briefings.py main() not implemented yet")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
