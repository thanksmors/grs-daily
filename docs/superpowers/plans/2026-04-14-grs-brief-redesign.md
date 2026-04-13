# Morning Intelligence Briefing Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the legacy Markdown→Quarto→Typst pipeline with a pure JSON→Typst pipeline producing a 2-page editorial-minimalist PDF briefing from four daily JSON inputs.

**Architecture:** A thin Python parser (`parse-briefing.py`) sanitizes and normalizes four JSON files into `assets/` (top-9 by rank for news, all events sorted by date desc for events, "blind spot" tokens stripped). A self-contained Typst template (`typst-template.typ`) reads the staged JSON via `json()` and renders four sections: §01 PH Operations (p2), §02 PH Real Estate (p3), forced page break, §03 Global Macro (p1), §04 Events Table (p4). News sections group items by category into warm-bone subcards within a 3-column flow. Quarto, Pandoc filters, Gemini, cartoon, and pull quote are removed entirely.

**Tech Stack:** Python 3 (stdlib + pytest), Typst 0.11+, no Quarto, no Pandoc, no LLM SDKs. Fonts: Newsreader (serif), Helvetica Neue or Inter Display (sans), JetBrains Mono (mono).

**Reference spec:** `docs/superpowers/specs/2026-04-14-grs-brief-redesign-design.md`

---

## File Structure

**Created:**
- `.gitignore` — exclude generated artifacts and brainstorm session files
- `tests/__init__.py` — pytest package marker
- `tests/test_parse_briefing.py` — unit tests for parser
- `tests/fixtures/p1-test.json`, `tests/fixtures/p2-test.json`, `tests/fixtures/p3-test.json`, `tests/fixtures/p4-test.json` — fixture inputs
- `assets/.gitkeep` — preserve empty dir in git
- `scripts/fetch-fonts.sh` — download the three font families into `fonts/`
- `fonts/.gitkeep` — preserve empty dir in git

**Rewritten (full replace):**
- `parse-briefing.py` — JSON sanitize/stage; no more Markdown parsing
- `typst-template.typ` — self-contained entry point that reads JSON
- `build.sh` — two-line script: `python3 parse-briefing.py && typst compile ...`
- `requirements.txt` — strip Gemini/dotenv/Pillow, keep pytest

**Deleted:**
- `typst-show.typ`
- `grid-cards.lua`
- `generate-assets.py`
- `generate_assets_lib.py`

**Untouched:**
- `Executive Prompts(2).md` (independent documentation)
- `p[1-4]-*.json` source files (these are the daily inputs)

---

## Task 1: Initialize git repository and .gitignore

The project is not currently a git repo. We need version control so subsequent tasks can commit.

**Files:**
- Create: `/home/mors/Projects/grs-brief-final/.gitignore`

- [ ] **Step 1: Initialize git**

```bash
cd /home/mors/Projects/grs-brief-final
git init
git config user.email "ceo@oakdrive.local"
git config user.name "CEO Briefing Bot"
```

Expected: `Initialized empty Git repository in .../.git/`

- [ ] **Step 2: Create .gitignore**

Write `.gitignore`:

```
# Generated artifacts
assets/p1.json
assets/p2.json
assets/p3.json
assets/p4.json
assets/brief-meta.json
briefing.pdf
*.pdf

# Fonts (downloaded, not vendored)
fonts/*
!fonts/.gitkeep

# Brainstorm session files
.superpowers/

# Python
__pycache__/
*.pyc
.pytest_cache/
.venv/
venv/

# Editor
.vscode/
.idea/
*.swp
.DS_Store
```

- [ ] **Step 3: Initial commit of current state**

```bash
git add -A
git commit -m "chore: initial commit of legacy pipeline before redesign"
```

Expected: commit succeeds, status clean.

---

## Task 2: Test fixtures for parser

Build the test fixtures first so we can write tests against them.

**Files:**
- Create: `tests/__init__.py` (empty)
- Create: `tests/fixtures/p1-test.json`
- Create: `tests/fixtures/p2-test.json`
- Create: `tests/fixtures/p3-test.json`
- Create: `tests/fixtures/p4-test.json`

- [ ] **Step 1: Create the tests directory**

```bash
mkdir -p tests/fixtures
touch tests/__init__.py
```

- [ ] **Step 2: Write `tests/fixtures/p1-test.json`** — a minimal p1 with the "Blind Spots" token in `digest_section` and 12 ranked items so we can verify top-9 truncation.

```json
{
  "digest_section": "Global Macro, Vietnam & Blind Spots",
  "news_items": [
    {"rank": 3, "published_date": "2026-04-10", "headline": "Item Three", "category": "World", "summary": "Three.", "sources": ["https://www.example.com/a"]},
    {"rank": 1, "published_date": "2026-04-13", "headline": "Item One", "category": "World", "summary": "One.", "sources": ["https://www.bloomberg.com/x"]},
    {"rank": 2, "published_date": "2026-04-12", "headline": "Item Two", "category": "Vietnam", "summary": "Two.", "sources": ["https://www.cnbc.com/y"]},
    {"rank": 4, "published_date": "2026-04-09", "headline": "Item Four", "category": "World", "summary": "Four.", "sources": ["https://example.org/z"]},
    {"rank": 5, "published_date": "2026-04-08", "headline": "Item Five", "category": "World", "summary": "Five.", "sources": ["https://example.org/z"]},
    {"rank": 6, "published_date": "2026-04-07", "headline": "Item Six", "category": "World", "summary": "Six.", "sources": ["https://example.org/z"]},
    {"rank": 7, "published_date": "2026-04-06", "headline": "Item Seven", "category": "World", "summary": "Seven.", "sources": ["https://example.org/z"]},
    {"rank": 8, "published_date": "2026-04-05", "headline": "Item Eight", "category": "World", "summary": "Eight.", "sources": ["https://example.org/z"]},
    {"rank": 9, "published_date": "2026-04-04", "headline": "Item Nine", "category": "World", "summary": "Nine.", "sources": ["https://example.org/z"]},
    {"rank": 10, "published_date": "2026-04-03", "headline": "Item Ten", "category": "Blind Spot Analysis", "summary": "Ten.", "sources": ["https://example.org/z"]},
    {"rank": 11, "published_date": "2026-04-02", "headline": "Item Eleven", "category": "World", "summary": "Eleven (should be dropped).", "sources": ["https://example.org/z"]},
    {"rank": 12, "published_date": "2026-04-01", "headline": "Item Twelve", "category": "World", "summary": "Twelve (should be dropped).", "sources": ["https://example.org/z"]}
  ]
}
```

- [ ] **Step 3: Write minimal `tests/fixtures/p2-test.json`**

```json
{
  "digest_section": "Philippine Core Operations & Finance",
  "news_items": [
    {"rank": 1, "published_date": "2026-04-13", "headline": "Ops One", "category": "Operations", "summary": "Ops summary.", "sources": ["https://www.inquirer.net/a"]}
  ]
}
```

- [ ] **Step 4: Write minimal `tests/fixtures/p3-test.json`**

```json
{
  "digest_section": "Philippine Real Estate & Tourism Assets",
  "news_items": [
    {"rank": 1, "published_date": "2026-04-13", "headline": "RE One", "category": "Real Estate", "summary": "RE summary.", "sources": ["https://www.rappler.com/a"]}
  ]
}
```

- [ ] **Step 5: Write `tests/fixtures/p4-test.json`** with three events in non-chronological order to verify date sort.

```json
{
  "digest_section": "Strategic Expos, Trade Events & Export Opportunities",
  "events_and_opportunities": [
    {"rank": 1, "name": "Event A", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-05-22", "location": "Manila", "summary": "Earlier event.", "link": "https://philsme.com"},
    {"rank": 2, "name": "Event B", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-11-18", "location": "Singapore", "summary": "Later event.", "link": "https://www.visitsingapore.com"},
    {"rank": 3, "name": "Event C", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-03-18", "location": "Bangkok", "summary": "Earliest event.", "link": "https://www.ppwapac.com"}
  ]
}
```

- [ ] **Step 6: Commit fixtures**

```bash
git add tests/__init__.py tests/fixtures/
git commit -m "test: add parser fixtures for redesigned pipeline"
```

---

## Task 3: Parser unit tests (failing first)

TDD: write the tests, watch them fail, then implement.

**Files:**
- Create: `tests/test_parse_briefing.py`

- [ ] **Step 1: Write `tests/test_parse_briefing.py`** with all six tests.

```python
"""Tests for parse-briefing.py — the JSON sanitize/stage script."""
import json
from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_parser():
    spec = importlib.util.spec_from_file_location(
        "parse_briefing", ROOT / "parse-briefing.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["parse_briefing"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_sanitize_strips_blind_spot_from_digest_section():
    pb = _load_parser()
    out = pb.sanitize_string("Global Macro, Vietnam & Blind Spots")
    assert "blind spot" not in out.lower()
    assert "Global Macro" in out
    assert "Vietnam" in out


def test_sanitize_replaces_blind_spot_category_with_risk_watch():
    pb = _load_parser()
    out = pb.sanitize_string("Blind Spot Analysis")
    assert "blind spot" not in out.lower()
    assert out == "Risk Watch"


def test_load_news_top_n_sorts_by_rank_and_truncates(tmp_path):
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json", top_n=9)
    assert data["digest_section"] == "Global Macro, Vietnam & Risk Watch"
    assert len(data["news_items"]) == 9
    ranks = [item["rank"] for item in data["news_items"]]
    assert ranks == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_load_news_sanitizes_categories():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json", top_n=9)
    for item in data["news_items"]:
        assert "blind spot" not in item["category"].lower()


def test_load_events_sorts_descending_by_event_date():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json")
    dates = [e["event_date"] for e in data["events_and_opportunities"]]
    assert dates == ["2026-11-18", "2026-05-22", "2026-03-18"]


def test_pipeline_writes_all_assets(tmp_path, monkeypatch):
    pb = _load_parser()
    out_dir = tmp_path / "assets"
    out_dir.mkdir()
    pb.run_pipeline(
        inputs={
            "p1": FIXTURES / "p1-test.json",
            "p2": FIXTURES / "p2-test.json",
            "p3": FIXTURES / "p3-test.json",
            "p4": FIXTURES / "p4-test.json",
        },
        out_dir=out_dir,
        brief_date="2026-04-14",
    )
    for name in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (out_dir / name).exists(), f"missing {name}"
    meta = json.loads((out_dir / "brief-meta.json").read_text())
    assert meta["date"] == "2026-04-14"
    assert isinstance(meta["topics"], list) and len(meta["topics"]) > 0
```

- [ ] **Step 2: Run tests — expect all 6 to fail** (parse-briefing.py doesn't yet expose these functions).

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: 6 tests fail with `AttributeError` or `ImportError`. This is correct — the new parser doesn't exist yet.

- [ ] **Step 3: Commit failing tests**

```bash
git add tests/test_parse_briefing.py
git commit -m "test: add failing tests for redesigned parser"
```

---

## Task 4: Rewrite parse-briefing.py to pass tests

Replace the legacy Markdown parser with a JSON sanitizer/stager.

**Files:**
- Modify (full rewrite): `parse-briefing.py`

- [ ] **Step 1: Replace `parse-briefing.py` entirely**

```python
#!/usr/bin/env python3
"""Sanitize and stage daily JSON briefing inputs for the Typst template.

Reads p1-*.json, p2-*.json, p3-*.json, p4-*.json from the project root,
sanitizes "blind spot" tokens, takes top-9 by rank for p1/p2/p3, sorts p4
events by event_date descending, and writes the staged files to assets/.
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


def load_news_section(path: Path, top_n: int = 9) -> dict:
    raw = json.loads(Path(path).read_text())
    items = sorted(raw.get("news_items", []), key=lambda x: x.get("rank", 9999))
    items = items[:top_n]
    items = [_sanitize_news_item(it) for it in items]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "news_items": items,
    }


def load_events_section(path: Path) -> dict:
    raw = json.loads(Path(path).read_text())
    events = list(raw.get("events_and_opportunities", []))
    events.sort(key=lambda e: e.get("event_date", ""), reverse=True)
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

    p1 = load_news_section(inputs["p1"], top_n=9)
    p2 = load_news_section(inputs["p2"], top_n=9)
    p3 = load_news_section(inputs["p3"], top_n=9)
    p4 = load_events_section(inputs["p4"])

    (out_dir / "p1.json").write_text(json.dumps(p1, indent=2))
    (out_dir / "p2.json").write_text(json.dumps(p2, indent=2))
    (out_dir / "p3.json").write_text(json.dumps(p3, indent=2))
    (out_dir / "p4.json").write_text(json.dumps(p4, indent=2))

    if brief_date is None:
        brief_date = _date_from_filename(Path(inputs["p1"]))

    meta = {"date": brief_date, "topics": list(STATIC_TOPICS)}
    (out_dir / "brief-meta.json").write_text(json.dumps(meta, indent=2))


def main() -> int:
    inputs = {
        "p1": find_input("p1"),
        "p2": find_input("p2"),
        "p3": find_input("p3"),
        "p4": find_input("p4"),
    }
    run_pipeline(inputs, ASSETS)
    print(f"[parse-briefing] staged 4 files → {ASSETS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Run tests — expect all 6 to pass**

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: `6 passed`.

- [ ] **Step 3: Run parser end-to-end against real inputs**

```bash
mkdir -p assets
python3 parse-briefing.py
ls assets/
cat assets/p1.json | python3 -m json.tool | head -30
cat assets/brief-meta.json
```

Expected: `assets/` contains `p1.json`, `p2.json`, `p3.json`, `p4.json`, `brief-meta.json`. The `digest_section` of `p1.json` reads `"Global Macro, Vietnam & Risk Watch"`. Brief meta has the correct date and a topics array.

- [ ] **Step 4: Commit the parser**

```bash
git add parse-briefing.py
git commit -m "feat: rewrite parse-briefing.py as JSON sanitize/stage"
```

---

## Task 5: Delete dead Quarto / cartoon files

These were used by the legacy pipeline and have no role in the new design.

**Files to delete:**
- `typst-show.typ`
- `grid-cards.lua`
- `generate-assets.py`
- `generate_assets_lib.py`

- [ ] **Step 1: Delete the four files**

```bash
rm typst-show.typ grid-cards.lua generate-assets.py generate_assets_lib.py
```

- [ ] **Step 2: Update `requirements.txt` to drop unused deps**

Replace the entire file with:

```
pytest>=8.0.0
```

(Drop `google-genai`, `requests`, `python-dotenv`, `Pillow` — none are used anymore.)

- [ ] **Step 3: Verify nothing in remaining code references deleted modules**

```bash
grep -rn 'generate_assets_lib\|grid-cards\|typst-show\|google.genai\|dotenv\|Pillow' \
  --exclude-dir=.git --exclude-dir=tests --exclude-dir=docs --exclude-dir=.superpowers \
  /home/mors/Projects/grs-brief-final/
```

Expected: no matches (the only matches should be inside `docs/` or the grep pattern itself, which we excluded).

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "chore: remove Quarto, cartoon, quote, and Gemini machinery"
```

---

## Task 6: Fonts — fetch script and directory

The Typst compiler needs the three fonts on disk (or installed system-wide). This task creates a fetch script that downloads permissively-licensed substitutes so a fresh checkout can build.

**Files:**
- Create: `scripts/fetch-fonts.sh`
- Create: `fonts/.gitkeep`

- [ ] **Step 1: Create the fonts directory + gitkeep**

```bash
mkdir -p fonts scripts
touch fonts/.gitkeep
```

- [ ] **Step 2: Write `scripts/fetch-fonts.sh`** — downloads OFL/Apache fonts from Google Fonts for Newsreader (serif), Inter Display (sans, used as Helvetica Neue substitute since the minimalist-skill ban targets *Inter*, not *Inter Display*), and JetBrains Mono (mono).

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p fonts

fetch_zip() {
  local url="$1"
  local subdir="$2"
  local tmp
  tmp=$(mktemp -d)
  echo "[fonts] fetching $url"
  curl -fsSL "$url" -o "$tmp/font.zip"
  unzip -o -q "$tmp/font.zip" -d "$tmp/extracted"
  find "$tmp/extracted" -type f \( -name '*.ttf' -o -name '*.otf' \) \
    -exec cp {} "fonts/" \;
  rm -rf "$tmp"
}

# Newsreader (serif body + headlines)
fetch_zip "https://fonts.google.com/download?family=Newsreader" "Newsreader"

# Inter Display (sans labels — substitute for Helvetica Neue)
fetch_zip "https://fonts.google.com/download?family=Inter" "Inter"

# JetBrains Mono (source labels, dates, links)
fetch_zip "https://fonts.google.com/download?family=JetBrains+Mono" "JetBrainsMono"

echo "[fonts] installed:"
ls -1 fonts/ | grep -E '\.(ttf|otf)$' | head -20
```

- [ ] **Step 3: Make it executable and run it**

```bash
chmod +x scripts/fetch-fonts.sh
./scripts/fetch-fonts.sh
ls fonts/ | head -10
```

Expected: `fonts/` contains `.ttf` files for Newsreader, Inter, and JetBrainsMono variants. If any download fails (Google Fonts API change, network issue), the implementer should manually download the OFL versions from `fonts.google.com` and drop them into `fonts/`.

- [ ] **Step 4: Commit**

```bash
git add scripts/fetch-fonts.sh fonts/.gitkeep
git commit -m "build: add font fetch script for Newsreader, Inter, JetBrains Mono"
```

---

## Task 7: Typst template skeleton — page setup + masthead

Build the new template incrementally. This task sets up paper, margins, fonts, color palette, and the page-1 masthead block, plus a stub document body so we can compile end-to-end before adding content.

**Files:**
- Modify (full rewrite): `typst-template.typ`

- [ ] **Step 1: Replace `typst-template.typ` entirely**

```typst
// ============================================================
// MORNING INTELLIGENCE — Editorial Minimalist Briefing
// ============================================================

#let brand = (
  ink:        rgb("#111111"),
  paper:      rgb("#ffffff"),
  // Darkened secondary palette for CEO accessibility (was #787774 / #C8C8C8)
  muted:      rgb("#363634"),
  hairline:   rgb("#5A5A58"),
  rule:       rgb("#111111"),
  subcard:    rgb("#FBFBFA"),

  font-serif: ("Newsreader", "Source Serif 4", "Georgia"),
  font-sans:  ("Inter Display", "Inter", "Helvetica Neue"),
  font-mono:  ("JetBrains Mono", "SF Mono", "Menlo"),

  size-body:        10.5pt,
  size-headline:    12pt,
  size-section:     22pt,
  size-masthead:    32pt,
  size-eyebrow-sec: 8pt,
  size-sublabel:    7pt,
  size-mono:        7pt,
  size-table-body:  9pt,
  size-table-name:  9.5pt,
  size-table-loc:   8.5pt,
  size-running:     8pt,

  margin: 1.0cm,
)

#let meta = json("assets/brief-meta.json")
#let p1   = json("assets/p1.json")
#let p2   = json("assets/p2.json")
#let p3   = json("assets/p3.json")
#let p4   = json("assets/p4.json")

// ── PAGE SETUP ────────────────────────────────────────────────
#set page(
  paper:  "a4",
  fill:   brand.paper,
  margin: brand.margin,
  numbering: none,
)

#set text(
  font:    brand.font-serif,
  size:    brand.size-body,
  fill:    brand.ink,
  weight:  400,
)

#set par(
  justify: true,
  leading: 0.5em,
  spacing: 0.65em,
)

// ── MASTHEAD (page 1 only) ────────────────────────────────────
#let masthead(meta) = {
  align(center)[
    #text(
      size: 7pt,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.16em,
    )[#upper[#meta.date  ·  Oak Drive Ventures Inc.  ·  Est. 2014]]

    #v(0.2cm)

    #text(
      size: brand.size-masthead,
      font: brand.font-serif,
      weight: 800,
      fill: brand.ink,
      tracking: -0.02em,
    )[Morning Intelligence]

    #v(0.15cm)
    #line(length: 100%, stroke: 0.5pt + brand.hairline)
    #v(0.08cm)

    #text(
      size: 7pt,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.16em,
    )[#upper[#meta.topics.join("  ·  ")]]

    #v(0.1cm)
    #line(length: 100%, stroke: 1.5pt + brand.rule)
    #v(0.04cm)
    #line(length: 100%, stroke: 0.5pt + brand.hairline)
  ]
  v(0.4cm)
}

// ── DOCUMENT ───────────────────────────────────────────────────
#masthead(meta)

#text(fill: brand.muted)[_(content scaffold — sections will be inserted in subsequent tasks)_]
```

- [ ] **Step 2: Compile the template**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Expected: a single-page `briefing.pdf` with the "Morning Intelligence" masthead and the placeholder line below it. If Typst complains about a missing font, run `./scripts/fetch-fonts.sh` again or fall back to system fonts by editing `brand.font-*`.

- [ ] **Step 3: Visually confirm**

Open `briefing.pdf` and check: large serif "Morning Intelligence" wordmark, date strip above, topics strip below, two horizontal rules, all in black on white, A4 with 1cm margins.

- [ ] **Step 4: Commit**

```bash
git add typst-template.typ
git commit -m "feat: typst template skeleton with masthead and page setup"
```

---

## Task 8: News-section render function with subsection grouping

Add the function that groups items by category into subcards and flows the subcards through `columns(3)`. The item layout has the headline on the left and the published date top-right on the same row (no per-item category eyebrow — the subcard label shows the category once).

**Files:**
- Modify: `typst-template.typ` (insert before the document body)

- [ ] **Step 1: Add helpers at the top of the template** (after the `#let p4 = ...` line):

```typst
// Extract a short domain label from a URL: https://www.cnbc.com/x/y → "CNBC"
#let extract-domain(url) = {
  let s = url
  s = s.replace("https://", "").replace("http://", "")
  s = s.replace("www.", "")
  let host = s.split("/").at(0)
  let parts = host.split(".")
  // Drop trailing TLDs like ".com", ".org", ".net", ".com.ph"
  let kept = parts.filter(p => p not in ("com", "org", "net", "edu", "gov", "co", "io", "ai", "ph", "sg", "vn", "hk", "jp"))
  if kept.len() == 0 { upper(parts.at(0)) } else { upper(kept.at(-1)) }
}

#let format-pubdate(iso) = {
  // "2026-04-13" → "2026·04·13"
  iso.replace("-", "·")
}

#let pad2(n) = if n < 10 { "0" + str(n) } else { str(n) }

// Group news items by category in stable rank order.
// Returns: array of (category: str, items: array)
#let group-by-category(items) = {
  let order = ()           // category names in first-seen order
  let buckets = (:)         // category → array of items
  for it in items {
    let cat = it.category
    if cat not in buckets {
      order.push(cat)
      buckets.insert(cat, ())
    }
    buckets.at(cat).push(it)
  }
  order.map(c => (category: c, items: buckets.at(c)))
}
```

- [ ] **Step 2: Add `render-news-item` and `render-subcard`** (after the helpers):

```typst
#let render-news-item(item) = block(breakable: false, below: 7pt)[
  #grid(
    columns: (1fr, auto),
    align:   (left + top, right + top),
    gutter:  6pt,
    text(
      size:     brand.size-headline,
      font:     brand.font-serif,
      weight:   700,
      tracking: -0.01em,
      fill:     brand.ink,
    )[#item.headline],
    text(
      size:     brand.size-mono,
      font:     brand.font-mono,
      fill:     brand.muted,
      tracking: 0.05em,
    )[#upper(format-pubdate(item.published_date))],
  )
  #v(2pt)
  #text(size: brand.size-body, fill: brand.ink)[#item.summary]
  #v(3pt)
  #text(
    size:     brand.size-mono,
    font:     brand.font-mono,
    fill:     brand.muted,
    tracking: 0.05em,
  )[#item.sources.map(u => upper(extract-domain(u)) + " ↗").join("  ")]
]

#let render-subcard(group) = block(
  breakable: true,
  width:     100%,
  fill:      brand.subcard,
  stroke:    0.5pt + brand.hairline,
  radius:    2pt,
  inset:     8pt,
  below:     10pt,
)[
  #block(
    below: 6pt,
    stroke: (bottom: 0.5pt + brand.hairline),
    inset:  (bottom: 4pt),
  )[
    #text(
      size:     brand.size-sublabel,
      font:     brand.font-sans,
      fill:     brand.muted,
      tracking: 0.16em,
      weight:   600,
    )[#upper(group.category)]
  ]
  #for it in group.items {
    render-news-item(it)
  }
]
```

- [ ] **Step 3: Add `render-news-section`** (after `render-subcard`):

```typst
#let render-news-section(num, source) = {
  text(
    size:     brand.size-eyebrow-sec,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.18em,
  )[#upper("Section " + pad2(num))]
  v(2pt)
  text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  v(3pt)
  line(length: 100%, stroke: 1.5pt + brand.rule)
  v(8pt)
  let groups = group-by-category(source.news_items)
  columns(3, gutter: 14pt)[
    #for g in groups {
      render-subcard(g)
    }
  ]
  v(0.6cm)
}
```

- [ ] **Step 4: Replace the placeholder line in the document body** with a single test render:

```typst
#masthead(meta)
#render-news-section(1, p2)
```

- [ ] **Step 5: Compile and visually verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Open `briefing.pdf`. Expected:
- Masthead at top, then "SECTION 01", "Philippine Core Operations & Finance", heavy black rule.
- Below that, **subcards grouped by category** flowing in 3 columns. Each subcard has a warm-bone fill (`#FBFBFA`), 0.5pt hairline border, category label at the top with a thin underline, then one or more items.
- Each item shows the headline on the left and the published date top-right on the same row, summary paragraph below, monospace source labels at the bottom.
- **No category eyebrow on individual items** — the subcard label is the only place the category appears.

- [ ] **Step 6: Verify the headline + date alignment**

The date should sit at the top-right of the headline grid cell, aligned with the **first line** of the headline (not the last). If a headline wraps to 2 lines, the date should appear next to the first line. Adjust `align: (left + top, right + top)` if needed.

- [ ] **Step 7: Commit**

```bash
git add typst-template.typ
git commit -m "feat: add render-news-section with category-grouped subcards"
```

---

## Task 9: Events-table render function

Add a full-width table renderer with Variant A styling (hairline rows, no verticals).

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Add `render-events-table` function** below `render-news-section`:

```typst
#let render-events-table(num, source) = {
  text(
    size:     brand.size-eyebrow-sec,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.18em,
  )[#upper("Section " + pad2(num))]
  v(2pt)
  text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  v(3pt)
  line(length: 100%, stroke: 1.5pt + brand.rule)
  v(8pt)

  let header-cell(label) = text(
    size:     7pt,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.16em,
    weight:   600,
  )[#upper(label)]

  table(
    columns: (20%, 42%, 10%, 18%, 10%),
    inset:   (x: 6pt, y: 6pt),
    align:   (left + top, left + top, left + top, left + top, left + top),
    stroke: (x, y) => (
      bottom: if y == 0 { 1.5pt + brand.rule } else { 0.5pt + brand.hairline },
      top:    none,
      left:   none,
      right:  none,
    ),
    header-cell("Event"),
    header-cell("Description"),
    header-cell("Date"),
    header-cell("Location"),
    header-cell("Link"),
    ..source.events_and_opportunities.map(ev => (
      text(size: brand.size-table-name, weight: 700)[#ev.name],
      text(size: brand.size-table-body)[#ev.summary],
      text(
        size:     8pt,
        font:     brand.font-mono,
        fill:     brand.ink,
      )[#format-pubdate(ev.event_date)],
      text(size: brand.size-table-loc)[#ev.location],
      text(
        size:     brand.size-mono,
        font:     brand.font-mono,
        fill:     brand.muted,
        tracking: 0.05em,
      )[#upper(extract-domain(ev.link)) + " ↗"],
    )).flatten()
  )
}
```

- [ ] **Step 2: Test render** by replacing the document body temporarily with:

```typst
#masthead(meta)
#render-news-section(1, p2)
#render-events-table(4, p4)
```

- [ ] **Step 3: Compile and visually verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Expected: masthead, §01 news, then §04 events table at full width with 5 columns, header row with heavy rule below, hairline rules between body rows, no vertical rules. Events sorted with the latest `event_date` first.

- [ ] **Step 4: Commit**

```bash
git add typst-template.typ
git commit -m "feat: add render-events-table function"
```

---

## Task 10: Wire up full document body with section ordering

Replace the temporary scaffolding with the final 4-section document including the forced page break before §03.

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Replace the document body** (the lines after `#let render-events-table = ...`) with:

```typst
#masthead(meta)

#render-news-section(1, p2)
#render-news-section(2, p3)

#pagebreak()

#render-news-section(3, p1)
#render-events-table(4, p4)
```

- [ ] **Step 2: Compile and verify page count**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
pdfinfo briefing.pdf | grep Pages
```

Expected: `Pages: 2` (or 3 if events table overflows). Page 1 has masthead + §01 + §02; page 2 starts with §03 and continues into §04.

- [ ] **Step 3: Commit**

```bash
git add typst-template.typ
git commit -m "feat: wire up full document body with reordered sections"
```

---

## Task 11: Running header on pages ≥ 2 and footer on last page

Add a `set page(header: ...)` rule that emits the running header on every page except page 1, and a `set page(footer: ...)` rule for the "Powered by Opus & Perplexity" line on the last page.

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Add header and footer setup** between the `#set par(...)` block and the `#let masthead = ...` definition:

```typst
// ── RUNNING HEADER (pages ≥ 2) ────────────────────────────────
#set page(
  header: context {
    let page-num = counter(page).get().at(0)
    if page-num >= 2 {
      grid(
        columns: (1fr, auto, 1fr),
        align: (left + bottom, center + bottom, right + bottom),
        text(
          size: brand.size-running,
          font: brand.font-sans,
          fill: brand.muted,
          tracking: 0.18em,
        )[#upper(meta.date + "  ·  Oak Drive Ventures")],
        text(
          size: 10pt,
          font: brand.font-serif,
          weight: 700,
          fill: brand.ink,
        )[Morning Intelligence],
        text(
          size: brand.size-running,
          font: brand.font-sans,
          fill: brand.muted,
          tracking: 0.18em,
        )[#upper("Page " + str(page-num))],
      )
      v(2pt)
      line(length: 100%, stroke: 0.5pt + brand.hairline)
    }
  },
  footer: context {
    let page-num    = counter(page).get().at(0)
    let total-pages = counter(page).final().at(0)
    if page-num == total-pages {
      line(length: 100%, stroke: 0.5pt + brand.hairline)
      v(2pt)
      align(right)[
        #text(
          size: 7pt,
          font: brand.font-mono,
          fill: brand.muted,
          tracking: 0.16em,
        )[#upper("Powered by Opus & Perplexity")]
      ]
    }
  },
)
```

- [ ] **Step 2: Compile and verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
pdfinfo briefing.pdf | grep Pages
```

Open `briefing.pdf`. Expected:
- Page 1: full masthead, no running header, no footer.
- Page 2 (last page): running header at top (date · *Morning Intelligence* · PAGE 2), §03 + §04 content, footer "POWERED BY OPUS & PERPLEXITY" right-aligned at bottom.

- [ ] **Step 3: Verify "blind spot" appears nowhere in the rendered text**

```bash
pdftotext briefing.pdf - | grep -i "blind spot" || echo "OK: no blind spot found"
```

Expected: `OK: no blind spot found`.

- [ ] **Step 4: Commit**

```bash
git add typst-template.typ
git commit -m "feat: add running header on page 2+ and footer on last page"
```

---

## Task 12: Rewrite build.sh

Replace the legacy script (which has a 1-page-cap retry loop and Quarto invocation) with the new two-step pipeline.

**Files:**
- Modify (full rewrite): `build.sh`

- [ ] **Step 1: Replace `build.sh` entirely**

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Ensure fonts are downloaded (no-op if already present)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null | grep -v .gitkeep)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Stage the four daily JSON inputs into assets/
python3 parse-briefing.py

# Render the PDF
typst compile typst-template.typ briefing.pdf --font-path fonts

PAGES=$(pdfinfo briefing.pdf 2>/dev/null | awk '/^Pages:/{print $2}')
echo "Done: briefing.pdf (${PAGES:-?} pages)"
```

- [ ] **Step 2: Make sure it's executable**

```bash
chmod +x build.sh
```

- [ ] **Step 3: Run end-to-end from a clean state**

```bash
rm -f briefing.pdf assets/*.json
./build.sh
ls -la briefing.pdf
pdfinfo briefing.pdf | grep -E 'Pages|Page size'
```

Expected: `briefing.pdf` exists, A4 page size, 2 (or 3) pages.

- [ ] **Step 4: Commit**

```bash
git add build.sh
git commit -m "build: simplify build.sh — JSON → Typst, no retry loop"
```

---

## Task 13: End-to-end smoke test and final review

Run the full pipeline and verify all success criteria from the spec.

- [ ] **Step 1: Clean rebuild**

```bash
rm -f briefing.pdf assets/*.json
./build.sh
```

Expected: build succeeds in under 5 seconds, `briefing.pdf` produced.

- [ ] **Step 2: Verify success criteria from the spec**

```bash
# 1. PDF exists and has 2-3 pages
pdfinfo briefing.pdf | grep Pages

# 2. No "blind spot" in rendered text
pdftotext briefing.pdf - | grep -i "blind spot" && echo "FAIL: blind spot found" || echo "PASS: no blind spot"

# 3. Footer reads "Powered by Opus & Perplexity"
pdftotext briefing.pdf - | grep -i "powered by opus" && echo "PASS: footer present" || echo "FAIL: footer missing"

# 4. All four section titles present
pdftotext briefing.pdf - | grep -E "(Philippine Core Operations|Philippine Real Estate|Global Macro|Strategic Expos)" | wc -l
# Expected: 4
```

- [ ] **Step 3: Visual inspection**

Open `briefing.pdf` in a viewer. Confirm:
- Page 1: masthead, §01 PH Operations, §02 PH Real Estate
- Page 2: running header, §03 Global Macro, §04 events table, footer at bottom
- Body text is visibly larger than the legacy 9pt baseline
- Pure black on white, no color accents
- Each news item shows category eyebrow left + published date right, bold headline, summary paragraph, monospace source labels
- Events table is full-width with 5 columns and hairline row separators

- [ ] **Step 4: Run parser tests one more time**

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: `6 passed`.

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "test: e2e smoke test passes — redesign complete" --allow-empty
```

---

## Self-Review

**Spec coverage check:**
- §1 Pipeline architecture → Tasks 4, 5, 12 ✓
- §2 Section order with forced pagebreak → Task 10 ✓
- §3 News section layout (Variant A + C) → Task 8 ✓
- §4 Events table layout (Variant A) → Task 9 ✓
- §5 Typography (Newsreader + Inter Display + JetBrains Mono, sizes) → Tasks 6, 7, 8, 9 ✓
- §6 Files created/rewritten/deleted → Tasks 1–6, 12 ✓
- §7 Removed features (cartoon, quote, Gemini, blind spot, retry loop) → Tasks 5, 11, 12 ✓
- §8 Success criteria → Task 13 ✓
- §9 Sanitize "blind spot" → Tasks 3, 4, 11 (verification) ✓
- Running header (page ≥ 2) → Task 11 ✓
- Footer "Powered by Opus & Perplexity" → Task 11 ✓
- Top-9 by rank → Task 3 (test), Task 4 (impl) ✓
- p4 sorted by event_date desc → Task 3 (test), Task 4 (impl) ✓

**Placeholder scan:** No "TBD", no "implement later", every code step has actual code.

**Type/name consistency:**
- `sanitize_string`, `load_news_section`, `load_events_section`, `run_pipeline`, `find_input` all defined in Task 4 and used consistently in tests (Task 3) and pipeline (Task 4 main).
- Typst functions `masthead`, `render-news-section`, `render-subcard`, `render-news-item`, `group-by-category`, `render-events-table`, `extract-domain`, `format-pubdate`, `pad2` all defined in Tasks 8-9 and called consistently. `pad2` is defined in Task 8 and reused in Task 9.
- `brand` dict keys (`ink`, `paper`, `muted`, `rule`, `hairline`, `subcard`, font-* and size-*) used consistently across Tasks 7-11. Note: `size-eyebrow-it` was renamed to `size-sublabel` when category eyebrows were removed; the category appears once per subcard now.
