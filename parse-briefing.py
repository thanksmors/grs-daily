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


def sanitize_string(s: str) -> str:
    """Strip 'blind spot(s)' tokens from a user-visible string.

    Special case: a value that is exactly 'Blind Spot Analysis' (or close
    variants) becomes 'Risk Watch' so categories don't collapse to empty.
    """
    if not isinstance(s, str):
        return s
    if re.fullmatch(r"\s*blind\s+spot\s+analysis\s*", s, re.IGNORECASE):
        return "Risk Watch"
    # In compound digest sections, replace "& Blind Spots" with "& Risk Watch"
    # so the section doesn't lose its trailing category.
    if re.search(r"[,&]\s*blind\s+spots?\s*$", s, re.IGNORECASE):
        cleaned = re.sub(r"\s*[,&]\s*blind\s+spots?", " & Risk Watch", s, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned
    cleaned = _BLIND_SPOT_RE.sub("", s).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"\s*[,&]\s*$", "", cleaned)
    return cleaned


def _sanitize_news_item(item: dict) -> dict:
    out = dict(item)
    for field in ("headline", "category", "summary"):
        if field in out:
            out[field] = sanitize_string(out[field])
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


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description="Stage raw briefing JSON for Typst")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD date folder to process. Defaults to today (Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=ROOT / "briefings",
                   help="Briefings root (default: ./briefings).")
    args = p.parse_args()

    if args.date:
        brief_date = args.date
    else:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        brief_date = datetime.now(ZoneInfo("Asia/Manila")).date().isoformat()

    day = _day_dir(args.briefings_dir, brief_date)
    raw = day / "raw"
    staged = day / "staged"

    inputs = {n: raw / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    for n, path in inputs.items():
        if not path.exists():
            print(f"ERROR: missing {path}", file=sys.stderr)
            return 2

    run_pipeline(inputs, staged, brief_date=brief_date)
    print(f"[parse-briefing] staged 4 files + meta → {staged}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
