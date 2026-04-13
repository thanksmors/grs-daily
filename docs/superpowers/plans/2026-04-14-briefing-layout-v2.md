# Morning Intelligence Briefing — Layout V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply 11 layout refinements to the briefing pipeline: remove article limit, add date filtering, rearrange events table, remove masthead, add clickable links, cap subcards at 4 items, and fix margins.

**Architecture:** Parser changes (remove top_n cap, ascending sort, date filtering) feed Typst template changes (news item layout, masthead removal, events reorder, clickable links, subcard cap). Tests updated first (TDD).

**Tech Stack:** Python 3 (stdlib + pytest), Typst 0.11+

**Reference spec:** `docs/superpowers/specs/2026-04-14-briefing-layout-v2-design.md`

---

## File Structure

**Modified:**
- `tests/fixtures/p1-test.json` — update digest_section to include "Expansion"
- `tests/fixtures/p4-test.json` — add past-date event and empty-event_date entry
- `tests/test_parse_briefing.py` — update assertions for no truncation, ascending sort, date filtering
- `parse-briefing.py` — remove top_n cap, ascending events sort, date filtering
- `typst-template.typ` — all visual/layout changes

---

## Task 1: Update test fixtures

Update the fixture JSON files to support new test scenarios.

**Files:**
- Modify: `tests/fixtures/p1-test.json` — change `digest_section`
- Modify: `tests/fixtures/p4-test.json` — add past-date event + export opportunity

- [ ] **Step 1: Update `tests/fixtures/p1-test.json` digest_section**

Change the `digest_section` from `"Global Macro, Vietnam & Blind Spots"` to `"Global Macro, Vietnam Expansion & Blind Spots"`.

The full file becomes:

```json
{
  "digest_section": "Global Macro, Vietnam Expansion & Blind Spots",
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
    {"rank": 11, "published_date": "2026-04-02", "headline": "Item Eleven", "category": "World", "summary": "Eleven.", "sources": ["https://example.org/z"]},
    {"rank": 12, "published_date": "2026-04-01", "headline": "Item Twelve", "category": "World", "summary": "Twelve.", "sources": ["https://example.org/z"]}
  ]
}
```

- [ ] **Step 2: Update `tests/fixtures/p4-test.json`** — add a past-date event and an export opportunity (empty event_date):

```json
{
  "digest_section": "Strategic Expos, Trade Events & Export Opportunities",
  "events_and_opportunities": [
    {"rank": 1, "name": "Event A", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-05-22", "location": "Manila", "summary": "May event.", "link": "https://philsme.com"},
    {"rank": 2, "name": "Event B", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-11-18", "location": "Singapore", "summary": "November event.", "link": "https://www.visitsingapore.com"},
    {"rank": 3, "name": "Event C", "type": "Expo", "announcement_date": "2025-06-01", "event_date": "2026-03-18", "location": "Bangkok", "summary": "March event.", "link": "https://www.ppwapac.com"},
    {"rank": 4, "name": "Past Event", "type": "Expo", "announcement_date": "2025-01-01", "event_date": "2026-04-01", "location": "Tokyo", "summary": "Already happened.", "link": "https://www.example.com"},
    {"rank": 5, "name": "Export Opportunity X", "type": "Export Opportunity", "announcement_date": "2026-01-01", "event_date": "", "location": "Philippines", "summary": "No date.", "link": "https://www.example.com/export"}
  ]
}
```

- [ ] **Step 3: Commit**

```bash
git add tests/fixtures/p1-test.json tests/fixtures/p4-test.json
git commit -m "test: update fixtures for layout v2 (ascending events, date filter, no truncation)"
```

---

## Task 2: Rewrite parser tests for new behavior

Update all test assertions to match the new parser behavior: no truncation, ascending events sort, date filtering.

**Files:**
- Modify: `tests/test_parse_briefing.py`

- [ ] **Step 1: Replace `tests/test_parse_briefing.py` entirely**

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
    out = pb.sanitize_string("Global Macro, Vietnam Expansion & Blind Spots")
    assert "blind spot" not in out.lower()
    assert "Global Macro" in out
    assert "Vietnam" in out


def test_sanitize_replaces_blind_spot_category_with_risk_watch():
    pb = _load_parser()
    out = pb.sanitize_string("Blind Spot Analysis")
    assert "blind spot" not in out.lower()
    assert out == "Risk Watch"


def test_load_news_returns_all_items_sorted_by_rank():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json")
    assert data["digest_section"] == "Global Macro, Vietnam Expansion & Risk Watch"
    assert len(data["news_items"]) == 12
    ranks = [item["rank"] for item in data["news_items"]]
    assert ranks == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]


def test_load_news_sanitizes_categories():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json")
    for item in data["news_items"]:
        assert "blind spot" not in item["category"].lower()


def test_load_events_sorts_ascending_and_filters_past():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json", brief_date="2026-04-14")
    dates = [e["event_date"] for e in data["events_and_opportunities"]]
    # Ascending: March, May, November. Past (April 1 < April 14) and empty filtered out.
    assert dates == ["2026-03-18", "2026-05-22", "2026-11-18"]


def test_load_events_skips_empty_event_date():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json", brief_date="2026-04-14")
    for e in data["events_and_opportunities"]:
        assert e["event_date"] != ""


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

- [ ] **Step 2: Run tests — expect failures** (parser still has old behavior)

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: Several tests fail (wrong item count, wrong sort order, extra past events).

- [ ] **Step 3: Commit failing tests**

```bash
git add tests/test_parse_briefing.py
git commit -m "test: update parser tests for no truncation, ascending events, date filter"
```

---

## Task 3: Update parser to pass new tests

Remove top_n cap, change events to ascending sort, add date filtering.

**Files:**
- Modify: `parse-briefing.py`

- [ ] **Step 1: Update `load_news_section`** — remove `top_n` parameter:

Replace the `load_news_section` function:

```python
def load_news_section(path: Path, top_n: int = 9) -> dict:
    raw = json.loads(Path(path).read_text())
    items = sorted(raw.get("news_items", []), key=lambda x: x.get("rank", 9999))
    items = items[:top_n]
    items = [_sanitize_news_item(it) for it in items]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "news_items": items,
    }
```

With:

```python
def load_news_section(path: Path) -> dict:
    raw = json.loads(Path(path).read_text())
    items = sorted(raw.get("news_items", []), key=lambda x: x.get("rank", 9999))
    items = [_sanitize_news_item(it) for it in items]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "news_items": items,
    }
```

- [ ] **Step 2: Update `load_events_section`** — ascending sort + date filtering:

Replace the `load_events_section` function:

```python
def load_events_section(path: Path) -> dict:
    raw = json.loads(Path(path).read_text())
    events = list(raw.get("events_and_opportunities", []))
    events.sort(key=lambda e: e.get("event_date", ""), reverse=True)
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "events_and_opportunities": events,
    }
```

With:

```python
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
```

- [ ] **Step 3: Update `run_pipeline`** — remove `top_n`, pass `brief_date` to events:

Replace the `run_pipeline` function:

```python
def run_pipeline(inputs: dict, out_dir: Path, brief_date: str | None = None) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    p1 = load_news_section(inputs["p1"], top_n=9)
    p2 = load_news_section(inputs["p2"], top_n=9)
    p3 = load_news_section(inputs["p3"], top_n=9)
    p4 = load_events_section(inputs["p4"])
```

With:

```python
def run_pipeline(inputs: dict, out_dir: Path, brief_date: str | None = None) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if brief_date is None:
        brief_date = _date_from_filename(Path(inputs["p1"]))

    p1 = load_news_section(inputs["p1"])
    p2 = load_news_section(inputs["p2"])
    p3 = load_news_section(inputs["p3"])
    p4 = load_events_section(inputs["p4"], brief_date=brief_date)
```

Also remove the duplicate `if brief_date is None:` block that was below these lines (it was at lines ~98-99 of the original). The block that writes JSON files stays the same.

- [ ] **Step 4: Update the module docstring** — replace the first paragraph:

Change:
```
sanitizes "blind spot" tokens, takes top-9 by rank for p1/p2/p3, sorts p4
events by event_date descending, and writes the staged files to assets/.
```
To:
```
sanitizes "blind spot" tokens, sorts p4 events by event_date ascending
(filtering out past dates and entries with no event_date), and writes the
staged files to assets/.
```

- [ ] **Step 5: Run tests — expect all 7 to pass**

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: `7 passed`.

- [ ] **Step 6: Run parser end-to-end and verify**

```bash
python3 parse-briefing.py
cat assets/p1.json | python3 -m json.tool | head -5
cat assets/p4.json | python3 -m json.tool | head -20
```

Expected: p1 has all items (not truncated). p4 has events sorted ascending with no past dates and no export opportunities. p1 `digest_section` reads `"Global Macro, Vietnam Expansion & Risk Watch"`.

- [ ] **Step 7: Commit**

```bash
git add parse-briefing.py
git commit -m "feat: remove article limit, ascending events, filter past dates"
```

---

## Task 4: Typst template — news item layout + subcard changes

Move date to links row, make subcards unbreakable, cap at 4 items per subcard, add clickable links.

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Replace `render-news-item`** — date moves to links row, links become clickable:

Replace the entire `render-news-item` function:

```typst
#let render-news-item(item) = block(breakable: false, below: 7pt)[
  #text(
    size:     brand.size-headline,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.01em,
    fill:     brand.ink,
  )[#item.headline]
  #v(2pt)
  #text(size: brand.size-body, fill: brand.ink)[#item.summary]
  #v(3pt)
  #text(
    size:     brand.size-mono,
    font:     brand.font-mono,
    fill:     brand.muted,
    tracking: 0.05em,
  )[
    #upper(format-pubdate(item.published_date))
    #h(0.5em)
    #text(fill: brand.hairline)[|]
    #h(0.5em)
    #item.sources.map(u => link(u)[#upper(extract-domain(u)) + " ↗"]).join("  ")
  ]
]
```

- [ ] **Step 2: Replace `render-subcard`** — `breakable: false`:

Change `breakable: true` to `breakable: false` in the `render-subcard` function definition. The rest of the function stays the same.

- [ ] **Step 3: Update `group-by-category`** — add 4-item cap:

Replace the `group-by-category` function with a version that splits groups larger than 4 items into multiple subcards with the same category label:

```typst
// Group news items by category in stable rank order, splitting groups > 4.
// Returns: array of (category: str, items: array) where each items array ≤ 4.
#let group-by-category(items, max-per-group: 4) = {
  let order = ()
  let buckets = (:)
  for it in items {
    let cat = it.category
    if cat not in buckets {
      order.push(cat)
      buckets.insert(cat, ())
    }
    buckets.at(cat).push(it)
  }
  let result = ()
  for c in order {
    let all = buckets.at(c)
    let i = 0
    while i < all.len() {
      let chunk = all.slice(i, calc.min(i + max-per-group, all.len()))
      result.push((category: c, items: chunk))
      i += max-per-group
    }
  }
  result
}
```

- [ ] **Step 4: Compile and verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Expected: compiles. News items show headline alone on first line, date + links on last line with `|` separator. Links are clickable (verify by hovering in PDF viewer).

- [ ] **Step 5: Commit**

```bash
git add typst-template.typ
git commit -m "feat: move date to links row, unbreakable subcards, 4-item cap, clickable links"
```

---

## Task 5: Typst template — remove masthead, universal header, footer margins

Remove masthead function, make header appear on all pages (including page 1), add margins to header and footer.

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Delete the entire masthead function**

Delete the `#let masthead(meta) = { ... }` block (from `// ── MASTHEAD (page 1 only) ──` through the closing `}` before `// ── DOCUMENT ──`).

- [ ] **Step 2: Remove the page-num check from the header**

In the `#set page(header: ...)` block, remove the `if page-num >= 2 {` condition and its closing `}`. The header should render on every page. Change:

```typst
  header: context {
    let page-num = counter(page).get().at(0)
    if page-num >= 2 {
      grid(
        ...
      )
      v(2pt)
      line(length: 100%, stroke: 0.5pt + brand.hairline)
    }
  },
```

To:

```typst
  header: context {
    let page-num = counter(page).get().at(0)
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
  },
```

- [ ] **Step 3: Add header top margin and footer bottom margin**

Wrap the header content in a block with top inset. Wrap the footer content in a block with bottom inset. Change the `margin` in the first `#set page(...)` call from `brand.margin` to a dict that adds extra top/bottom:

Replace:

```typst
#set page(
  paper:  "a4",
  fill:   brand.paper,
  margin: brand.margin,
  numbering: none,
)
```

With:

```typst
#set page(
  paper:  "a4",
  fill:   brand.paper,
  margin: (top: brand.margin + 0.5cm, bottom: brand.margin + 0.5cm, left: brand.margin, right: brand.margin),
  numbering: none,
)
```

- [ ] **Step 4: Remove masthead call from document body**

In the `// ── DOCUMENT ──` section, remove the `#masthead(meta)` line. The document body becomes:

```typst
// ── DOCUMENT ───────────────────────────────────────────────────
#render-news-section(1, p2)
#render-news-section(2, p3)

#pagebreak()

#render-news-section(3, p1)
#render-events-table(4, p4)
```

- [ ] **Step 5: Clean up unused brand entries**

Remove `size-masthead: 32pt` from the `brand` dict since the masthead is gone.

- [ ] **Step 6: Compile and verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Expected: compiles. Page 1 starts immediately with section content (no masthead). All pages have the running header. Header and footer have breathing room.

- [ ] **Step 7: Commit**

```bash
git add typst-template.typ
git commit -m "feat: remove masthead, universal header on all pages, header/footer margins"
```

---

## Task 6: Typst template — events table reorder with index and clickable links

New column order: # → Date → Event (link below) → Description → Location. Wider description column. Clickable event links.

**Files:**
- Modify: `typst-template.typ`

- [ ] **Step 1: Replace `render-events-table` entirely**

Replace the entire `render-events-table` function with:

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

  let events = source.events_and_opportunities

  table(
    columns: (5%, 11%, 22%, 43%, 19%),
    inset:   (x: 6pt, y: 6pt),
    align:   (left + top, left + top, left + top, left + top, left + top),
    stroke: (x, y) => (
      bottom: if y == 0 { 1.5pt + brand.rule } else { 0.5pt + brand.hairline },
      top:    none,
      left:   none,
      right:  none,
    ),
    header-cell("#"),
    header-cell("Date"),
    header-cell("Event"),
    header-cell("Description"),
    header-cell("Location"),
    ..events.enumerate().map(((i, ev)) => (
      text(
        size:     brand.size-mono,
        font:     brand.font-mono,
        fill:     brand.muted,
      )[#{ i + 1 }],
      text(
        size:     8pt,
        font:     brand.font-mono,
        fill:     brand.ink,
      )[#format-pubdate(ev.event_date)],
      block[
        #text(size: brand.size-table-name, weight: 700)[#ev.name]
        #v(2pt)
        #text(
          size:     brand.size-mono,
          font:     brand.font-mono,
          fill:     brand.muted,
          tracking: 0.05em,
        )[#link(ev.link)[#upper(extract-domain(ev.link)) + " ↗"]]
      ],
      text(size: brand.size-table-body)[#ev.summary],
      text(size: brand.size-table-loc)[#ev.location],
    )).flatten()
  )
}
```

- [ ] **Step 2: Compile and verify**

```bash
typst compile typst-template.typ briefing.pdf --font-path fonts
```

Expected: compiles. Events table has 5 columns (#, Date, Event, Description, Location). Running index in first column. Event name is bold with clickable link below. Description column is wider. Events are sorted ascending (earliest first) with no past dates.

- [ ] **Step 3: Commit**

```bash
git add typst-template.typ
git commit -m "feat: reorder events table with index, clickable links, wider description"
```

---

## Task 7: End-to-end smoke test

Clean rebuild and verify all changes are working.

- [ ] **Step 1: Clean rebuild**

```bash
rm -f briefing.pdf assets/*.json
./build.sh
```

Expected: build succeeds.

- [ ] **Step 2: Run parser tests**

```bash
python3 -m pytest tests/test_parse_briefing.py -v
```

Expected: `7 passed`.

- [ ] **Step 3: Verify success criteria**

```bash
# No "blind spot" in rendered text
pdftotext briefing.pdf - | grep -i "blind spot" && echo "FAIL" || echo "PASS: no blind spot"

# Footer present
pdftotext briefing.pdf - | grep -i "powered by opus" && echo "PASS: footer" || echo "FAIL: no footer"

# All four section titles
pdftotext briefing.pdf - | grep -E "(Philippine Core Operations|Philippine Real Estate|Global Macro, Vietnam Expansion|Strategic Expos)" | wc -l

# Section 3 title is correct
pdftotext briefing.pdf - | grep "Global Macro, Vietnam Expansion"
```

Expected: no blind spot, footer present, 4 section titles found, section 3 title includes "Vietnam Expansion & Risk Watch".

- [ ] **Step 4: Visual inspection**

Open `briefing.pdf` and confirm:
- No masthead on page 1 — header appears on all pages
- News items: headline alone on first line, date + links on last line with `|` separator
- Links are clickable
- Subcards don't split across columns
- No category has more than 4 items in a single subcard
- Events table: #, Date, Event (link below), Description, Location
- Events sorted ascending (earliest first)
- No past events visible
- Header and footer have breathing room

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "test: e2e smoke test passes — layout v2 complete" --allow-empty
```

---

## Self-Review

**Spec coverage:**
- §1 News item layout (date to links row) → Task 4 ✓
- §2 Remove article limit → Task 3 ✓
- §3 Max 4 per subsection → Task 4 (group-by-category update) ✓
- §4 Remove masthead → Task 5 ✓
- §5 Header/footer margins → Task 5 ✓
- §6 Events table column reorder → Task 6 ✓
- §7 Events sort/filter → Task 3 (parser) + Task 6 (template reads filtered data) ✓
- §8 Clickable links → Task 4 (news) + Task 6 (events) ✓
- §9 Subcards stay whole → Task 4 (breakable: false) ✓
- §10 Section 3 title → Task 1 (fixture update) + Task 3 (parser sanitizes) ✓
- §11 Parser test updates → Task 2 ✓

**Placeholder scan:** No TBD, no TODO, every code step has actual code.

**Type/name consistency:**
- `load_news_section` signature changes from `(path, top_n=9)` to `(path)` — updated consistently in Task 3 (definition) and called without `top_n` in `run_pipeline`.
- `load_events_section` gains `brief_date` parameter — used in `run_pipeline` which already has `brief_date` available.
- `group-by-category` gains `max-per-group: 4` parameter — called in `render-news-section` with default.
- `render-events-table` uses `events.enumerate()` for the index column — consistent with Typst 0.11+ API.
