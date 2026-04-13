#!/usr/bin/env python3
"""Generate cartoon + quote + meta for the Morning Intelligence brief.

Runs after parse-briefing.py and before quarto render. Reads the QMD,
extracts the top story, hashes the headline, checks the cache, and either
serves cached artifacts or calls Gemini Flash + Nano Banana + Quotable.
Writes assets/brief-meta.json and copies the current cartoon to
assets/cartoon-current.png for the typst template.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from generate_assets_lib import (
    FALLBACK_CONCEPT,
    cache_paths,
    collect_topics,
    extract_top_story,
    fetch_quote,
    generate_concept,
    generate_image,
    headline_hash,
)

ROOT = Path(__file__).resolve().parent
QMD_PATH = ROOT / "perplexity-brief.qmd"
CACHE_ROOT = ROOT / "assets" / "cartoon-cache"
STABLE_PNG = ROOT / "assets" / "cartoon-current.png"
STABLE_META = ROOT / "assets" / "brief-meta.json"
PLACEHOLDER = ROOT / "assets" / "cartoon-placeholder.png"
PROMPT_MD = ROOT / "cartoon-prompt.md"

STATIC_MASTHEAD_TOPICS = [
    "World",
    "Philippines Macro",
    "Real Estate",
    "Regulations",
    "Tourism",
    "Export",
    "Events",
    "Advertising",
]


def _extract_kicker(category: str) -> str:
    return f"Breaking \u00b7 {category}"


def _read_qmd_date(qmd_text: str) -> str:
    m = re.search(r'^date:\s*"(\d{4}-\d{2}-\d{2})"', qmd_text, re.MULTILINE)
    if not m:
        from datetime import date
        return date.today().isoformat()
    return m.group(1)


def main() -> int:
    load_dotenv(ROOT / ".env")
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("[generate-assets] WARNING: GEMINI_API_KEY not set \u2014 falling back everywhere")

    qmd_text = QMD_PATH.read_text()
    brief_date = _read_qmd_date(qmd_text)

    try:
        story = extract_top_story(qmd_text)
    except ValueError as e:
        print(f"[generate-assets] ERROR: {e}")
        return 1

    topics = collect_topics(qmd_text)
    h = headline_hash(story["headline"])
    paths = cache_paths(CACHE_ROOT, brief_date, h)

    cached = paths["png"].exists() and paths["json"].exists()
    if cached:
        print(f"[generate-assets] cache hit: {paths['json']}")
        meta = json.loads(paths["json"].read_text())
    else:
        print(f"[generate-assets] cache miss \u2192 generating")
        paths["dir"].mkdir(parents=True, exist_ok=True)

        concept = (
            generate_concept(story, str(PROMPT_MD), api_key)
            if api_key
            else dict(FALLBACK_CONCEPT)
        )

        if api_key:
            generate_image(concept["image_prompt"], paths["png"], api_key, str(PLACEHOLDER))
        else:
            shutil.copy(PLACEHOLDER, paths["png"])

        quote = fetch_quote(concept["theme_keyword"], api_key)

        meta = {
            "caption": concept["caption"],
            "image_prompt": concept["image_prompt"],
            "theme_keyword": concept["theme_keyword"],
            "source_urls_read": story["urls"],
            "quote": quote,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        paths["json"].write_text(json.dumps(meta, indent=2))

    shutil.copy(paths["png"], STABLE_PNG)
    brief_meta = {
        "date": brief_date,
        "headline_hash": h,
        "top_story": {
            "headline": story["headline"],
            "category": story["category"],
            "kicker": _extract_kicker(story["category"]),
        },
        "cartoon": {
            "image_path": "assets/cartoon-current.png",
            "caption": meta["caption"],
            "source_urls_read": meta.get("source_urls_read", []),
        },
        "quote": meta["quote"],
        "topics": STATIC_MASTHEAD_TOPICS,
        "generated_at": meta.get("generated_at"),
    }
    STABLE_META.write_text(json.dumps(brief_meta, indent=2))

    print(f"[generate-assets] wrote {STABLE_META} and {STABLE_PNG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
