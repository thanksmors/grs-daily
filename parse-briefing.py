#!/usr/bin/env python3
"""Sanitize and stage daily JSON briefing inputs for the Typst template.

Reads p1-*.json, p2-*.json, p3-*.json, p4-*.json from the project root,
sanitizes "blind spot" tokens, sorts p4 events by event_date ascending
(filtering out past dates and entries with no event_date), and writes the
staged files to assets/.
"""

import glob
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"

STATIC_TOPICS = [
    "World",
    "Philippines Macro",
    "Real Estate",
    "Regulations",
    "Tourism",
    "Export",
    "Events",
    "Advertising",
]

# Regex that matches "blind spot" / "blind spots" optionally preceded by
# a connector ("&" or "and") and surrounding whitespace.
_BLIND_SPOT_RE = re.compile(r"\s*(?:&|and)?\s*blind\s+spots?", re.IGNORECASE)

# Match Perplexity-style citation markers like "[1]" or "[1, 3, 5]".
# Consume a leading space (if any) so we don't leave " ." artifacts.
_CITATION_RE = re.compile(r"\s*\[\d+(?:,\s*\d+)*\]")


def sanitize_string(s: str) -> str:
    """Strip 'blind spot(s)' tokens from a user-visible string.

    Special case: a value that is exactly 'Blind Spot Analysis' (or close
    variants) becomes 'Risk Watch' so categories don't collapse to empty.
    """
    if not isinstance(s, str):
        return s
    if re.fullmatch(r"\s*blind\s+spot\s+analysis\s*", s, re.IGNORECASE):
        return "Risk Watch"
    # Strip citation markers before other branches so they can't skew regexes.
    s = _CITATION_RE.sub("", s)
    # In compound digest sections, replace "& Blind Spots" with "& Risk Watch"
    # so the section doesn't lose its trailing category.
    if re.search(r"[,&]\s*blind\s+spots?\s*$", s, re.IGNORECASE):
        cleaned = re.sub(r"\s*[,&]\s*blind\s+spots?", " & Risk Watch", s, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned
    cleaned = _BLIND_SPOT_RE.sub("", s).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"\s*[,&]\s*$", "", cleaned)
    cleaned = _CITATION_RE.sub("", cleaned)
    return cleaned


def _sanitize_news_item(item: dict) -> dict:
    out = dict(item)
    for field in ("headline", "category", "summary"):
        if field in out:
            out[field] = sanitize_string(out[field])
    return out


def _sanitize_event(ev: dict) -> dict:
    out = dict(ev)
    for field in ("name", "summary", "location"):
        if field in out:
            out[field] = sanitize_string(out[field])
    return out


def _apply_score_threshold(items: list[dict], threshold: int = 50) -> list[dict]:
    """Drop items with score < threshold."""
    return [it for it in items if int(it.get("score", 0)) >= threshold]


def _apply_per_category_cap(items: list[dict], cap: int = 3) -> list[dict]:
    """Within each category, keep only the top `cap` items by score.
    Order of categories (and items within a kept category) preserves input order.
    """
    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it.get("category", ""), []).append(it)
    kept_ids: set[int] = set()
    for cat, cat_items in by_cat.items():
        top = sorted(cat_items, key=lambda x: int(x.get("score", 0)), reverse=True)[:cap]
        for it in top:
            kept_ids.add(id(it))
    return [it for it in items if id(it) in kept_ids]


def _breadth_first_order(items: list[dict]) -> list[dict]:
    """Round-robin across categories by category's max score (desc).
    Within a category, items are consumed in input order.
    """
    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it.get("category", ""), []).append(it)

    cat_order = sorted(
        by_cat.keys(),
        key=lambda c: max((int(x.get("score", 0)) for x in by_cat[c]), default=0),
        reverse=True,
    )

    out: list[dict] = []
    while any(by_cat[c] for c in cat_order):
        for c in cat_order:
            if by_cat[c]:
                out.append(by_cat[c].pop(0))
    return out


def load_news_section(path: Path) -> dict:
    raw = json.loads(Path(path).read_text())
    items = sorted(raw.get("news_items", []), key=lambda x: x.get("rank", 9999))
    items = [_sanitize_news_item(it) for it in items]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "news_items": items,
    }


def load_events_section(path: Path, brief_date: str | None = None) -> dict:
    raw = json.loads(Path(path).read_text())
    events = list(raw.get("events_and_opportunities", []))
    # Skip entries with empty event_date (e.g., export opportunities)
    events = [e for e in events if e.get("event_date", "") != ""]
    # Filter out past events
    if brief_date:
        events = [e for e in events if e.get("event_date", "") >= brief_date]
    # Sort ascending (earliest first)
    events.sort(key=lambda e: e.get("event_date", ""))
    events = [_sanitize_event(e) for e in events]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "events_and_opportunities": events,
    }


def find_input(prefix: str) -> Path:
    """Find the most recent input file matching `prefix*.json` in the project root."""
    matches = sorted(glob.glob(str(ROOT / f"{prefix}*.json")))
    if not matches:
        raise FileNotFoundError(f"No file matches {prefix}*.json in {ROOT}")
    return Path(matches[-1])


def _date_from_filename(path: Path) -> str:
    m = re.search(r"(\d{4})(\d{2})(\d{2})", path.name)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return date.today().isoformat()


def run_pipeline(inputs: dict, out_dir: Path, brief_date: str | None = None) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if brief_date is None:
        brief_date = _date_from_filename(Path(inputs["p1"]))

    p1 = load_news_section(inputs["p1"])
    p2 = load_news_section(inputs["p2"])
    p3 = load_news_section(inputs["p3"])
    p4 = load_events_section(inputs["p4"], brief_date=brief_date)

    (out_dir / "p1.json").write_text(json.dumps(p1, indent=2))
    (out_dir / "p2.json").write_text(json.dumps(p2, indent=2))
    (out_dir / "p3.json").write_text(json.dumps(p3, indent=2))
    (out_dir / "p4.json").write_text(json.dumps(p4, indent=2))

    meta = {"date": brief_date, "topics": list(STATIC_TOPICS)}
    (out_dir / "brief-meta.json").write_text(json.dumps(meta, indent=2))


def _day_dir(briefings_root: Path, d: str) -> Path:
    # d is "YYYY-MM-DD"
    return briefings_root / d[:7] / d


def _apply_gemini_rewrite(inputs: dict, day: Path) -> None:
    """Read p1/p2/p3 from `inputs`, rewrite summaries via Gemini, and write
    the rewritten JSON back to the SAME input paths so run_pipeline picks them up.
    """
    import asyncio
    import json as _json
    import os as _os
    import sys as _sys
    import time as _time

    if str(ROOT) not in _sys.path:
        _sys.path.insert(0, str(ROOT))

    from dotenv import load_dotenv
    from lib.gemini import make_gemini_rewriter, rewrite_all_summaries

    load_dotenv(ROOT / ".env")
    api_key = _os.environ.get("GEMINI_API_KEY")
    if not api_key:
        _log_run(day, "[rewrite] skipped: GEMINI_API_KEY not set (use --no-rewrite to silence)")
        print("[parse-briefing] WARN: GEMINI_API_KEY not set; skipping rewrite", file=_sys.stderr)
        return

    items_by_section: dict[str, list[dict]] = {}
    raw_data: dict[str, dict] = {}
    for sec in ("p1", "p2", "p3"):
        data = _json.loads(Path(inputs[sec]).read_text())
        raw_data[sec] = data
        items_by_section[sec] = data.get("news_items") or []

    rewriter = make_gemini_rewriter(api_key)
    start = _time.monotonic()
    updated, result = asyncio.run(rewrite_all_summaries(
        items_by_section, rewriter, show_progress=True
    ))
    elapsed = _time.monotonic() - start

    total = result.ok + result.failed
    status = "ok" if result.failed == 0 else f"{result.ok}/{total} ok ({result.failed} WARN)"
    _log_run(day, f"[rewrite] done: {result.ok}/{total} {status} lat={elapsed:.1f}s")
    for w in result.warnings:
        _log_run(day, f"[rewrite] WARN {w}")

    for sec in ("p1", "p2", "p3"):
        raw_data[sec]["news_items"] = updated[sec]
        Path(inputs[sec]).write_text(_json.dumps(raw_data[sec], indent=2, ensure_ascii=False))


def _log_run(day: Path, line: str) -> None:
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo as _Zi
    ts = _dt.now(_Zi("Asia/Manila")).isoformat(timespec="seconds")
    with (day / "run.log").open("a") as f:
        f.write(f"{ts}  {line}\n")


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description="Stage filtered briefing JSON for Typst (incl. Gemini rewrite)")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD date folder to process. Defaults to today (Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=ROOT / "briefings",
                   help="Briefings root (default: ./briefings).")
    p.add_argument("--no-rewrite", action="store_true",
                   help="Skip Gemini rewrite; use original summaries as-is.")
    args = p.parse_args()

    if args.date:
        brief_date = args.date
    else:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        brief_date = datetime.now(ZoneInfo("Asia/Manila")).date().isoformat()

    day = _day_dir(args.briefings_dir, brief_date)
    filtered = day / "filtered"
    staged = day / "staged"

    inputs = {n: filtered / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    for n, path in inputs.items():
        if not path.exists():
            print(f"ERROR: missing {path}", file=sys.stderr)
            return 2

    # Apply Gemini rewrite on p1/p2/p3 unless --no-rewrite.
    if not args.no_rewrite:
        try:
            _apply_gemini_rewrite(inputs, day)
        except Exception as e:
            print(f"[parse-briefing] WARN: Gemini rewrite wholly failed: {e}", file=sys.stderr)
            _log_run(day, f"[rewrite] ERROR: {e}  — staged will use original summaries")

    run_pipeline(inputs, staged, brief_date=brief_date)
    print(f"[parse-briefing] staged 4 files + meta → {staged}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
