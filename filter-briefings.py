#!/usr/bin/env python3
"""Filter raw briefing JSON: YouTube sub filter + intra-day + cross-day Jaccard dedup.

Reads briefings/YYYY-MM/YYYY-MM-DD/raw/p{1..4}.json, writes filtered/.
p4 is a passthrough (no YT/Jaccard — events aren't deduped).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

# Add repo root to sys.path so `lib` imports work when invoked directly.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.jaccard import dedup_crossday, dedup_intraday, load_historical_items
from lib.youtube import SubCache, filter_item_sources


BRIEFINGS = ROOT / "briefings"
NEWS_SECTIONS = ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b")
ALL_SECTIONS = ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b", "p4")

# Maps merged output section → (sub_a, sub_b, digest_section_title)
SECTION_MERGE = {
    "p1": ("p1a", "p1b", "Global Macro, Vietnam & Risk Watch"),
    "p2": ("p2a", "p2b", "Philippine Core Operations & Finance"),
    "p3": ("p3a", "p3b", "Philippine Real Estate & Tourism Assets"),
}


def today_ph() -> date:
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def day_dir(briefings_root: Path, d: date) -> Path:
    return briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat()


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


def _log(log_path: Path, line: str) -> None:
    """Append a timestamped [filter] line to run.log AND print to stderr."""
    ts = datetime.now(ZoneInfo("Asia/Manila")).isoformat(timespec="seconds")
    full = f"{ts}  [filter] {line}\n"
    with log_path.open("a") as f:
        f.write(full)
    sys.stderr.write(f"[filter] {line}\n")


async def _filter_news_section(
    client: httpx.AsyncClient,
    section: str,
    raw_items: list[dict[str, Any]],
    historical_items: list[dict[str, Any]],
    yt_api_key: str,
    cache: SubCache,
    log_path: Path,
) -> list[dict[str, Any]]:
    original_count = len(raw_items)

    # YouTube filter
    yt_survivors: list[dict[str, Any]] = []
    yt_removed = 0
    yt_dropped = 0
    for item in raw_items:
        new_item, logs = await filter_item_sources(client, item, yt_api_key, cache)
        for line in logs:
            if line.startswith("source removed"):
                yt_removed += 1
            elif line.startswith("item dropped"):
                yt_dropped += 1
        if new_item is not None:
            yt_survivors.append(new_item)

    # Intra-day dedup
    intraday_kept, intraday_logs = dedup_intraday(yt_survivors, threshold=0.2)
    for line in intraday_logs:
        _log(log_path, f"{section} intra-day {line}")

    # Cross-day dedup
    crossday_kept, crossday_logs = dedup_crossday(
        intraday_kept, historical_items, threshold=0.2
    )
    for line in crossday_logs:
        _log(log_path, f"{section} {line}")

    _log(
        log_path,
        f"{section}: {original_count} → {len(crossday_kept)} items "
        f"(yt: {yt_removed} removed, {yt_dropped} dropped; "
        f"intra-day: {len(intraday_logs)} merged; "
        f"cross-day: {len(intraday_kept) - len(crossday_kept)} dropped)",
    )
    return crossday_kept


async def run(
    briefings_root: Path,
    today: date,
    yt_api_key: str,
    transport: httpx.BaseTransport | None = None,
) -> int:
    day = day_dir(briefings_root, today)
    raw_dir = day / "raw"
    filtered_dir = day / "filtered"
    log_path = day / "run.log"

    if not raw_dir.exists():
        print(f"ERROR: {raw_dir} does not exist. Run fetch-briefings.py first.",
              file=sys.stderr)
        return 2

    filtered_dir.mkdir(parents=True, exist_ok=True)
    cache = SubCache()

    async with httpx.AsyncClient(transport=transport) as client:
        for section in NEWS_SECTIONS:
            raw_path = raw_dir / f"{section}.json"
            if not raw_path.exists():
                print(f"ERROR: {raw_path} missing", file=sys.stderr)
                return 2
            data = json.loads(raw_path.read_text())
            raw_items = data.get("news_items") or []
            historical = load_historical_items(
                briefings_root, today, section, days_back=6
            )
            kept = await _filter_news_section(
                client=client,
                section=section,
                raw_items=raw_items,
                historical_items=historical,
                yt_api_key=yt_api_key,
                cache=cache,
                log_path=log_path,
            )
            out = {"digest_section": data.get("digest_section", ""), "news_items": kept}
            _atomic_write_json(filtered_dir / f"{section}.json", out)

    # p4 passthrough
    p4_path = raw_dir / "p4.json"
    if p4_path.exists():
        p4_data = json.loads(p4_path.read_text())
        _atomic_write_json(filtered_dir / "p4.json", p4_data)
        _log(log_path, f"p4: {len(p4_data.get('events_and_opportunities') or [])} items (passthrough)")

    # Merge sub-section pairs into unified p1/p2/p3 for parse-briefing.py
    for merged_name, (sub_a, sub_b, digest_title) in SECTION_MERGE.items():
        items_a = json.loads((filtered_dir / f"{sub_a}.json").read_text()).get("news_items") or []
        items_b = json.loads((filtered_dir / f"{sub_b}.json").read_text()).get("news_items") or []
        merged_items = items_a + items_b
        out = {"digest_section": digest_title, "news_items": merged_items}
        _atomic_write_json(filtered_dir / f"{merged_name}.json", out)
        _log(log_path, f"{merged_name}: merged {len(items_a)} + {len(items_b)} = {len(merged_items)} items")

    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Filter daily briefing JSON")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD (defaults to today in Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=BRIEFINGS,
                   help="Briefings root (default: ./briefings).")
    args = p.parse_args(argv if argv is not None else sys.argv[1:])

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    yt_api_key = os.environ.get("YT_API_KEY")
    if not yt_api_key:
        print("ERROR: YT_API_KEY not set in .env.", file=sys.stderr)
        return 1

    today = date.fromisoformat(args.date) if args.date else today_ph()
    return asyncio.run(run(
        briefings_root=args.briefings_dir,
        today=today,
        yt_api_key=yt_api_key,
    ))


if __name__ == "__main__":
    sys.exit(main())
