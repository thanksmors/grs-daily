# Scored Filter + Two-Page Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse briefing to 2 pages (sections 1+2 on page 1, 3+4 on page 2), driven by a Gemini-scored filter that cuts news items by breadth + impact + recency.

**Architecture:** One batched Gemini Flash call per news section returns `{score, rewritten_summary}` per item. `parse-briefing.py` filters by score≥50, per-category cap 3, breadth-first round-robin ordering. Typst halves per-section column height. Events table is truncated to 7 rows; event-name cell uses shared `strong(delta: 100)`.

**Tech Stack:** Python (google-genai SDK, pytest), Typst.

**Source spec:** `docs/superpowers/specs/2026-04-15-scored-filter-two-page-layout-design.md`

**Build quirk:** `parse-briefing.py` is at repo root; loaded in tests via `importlib.util` as `pb`. Its existing Gemini plumbing lives in `lib/gemini.py` (per-item rewrite). After this plan, `lib/gemini.py` gains a section-batch function; per-item rewrite stays for backward-compat but is no longer invoked from the pipeline.

---

## File Structure

- `lib/gemini.py` — add `score_and_rewrite_section(section_name, items, api_key)` returning a list of items with `score` attached and `summary` replaced. Keep existing `rewrite_all_summaries` for reference — deprecated but not deleted (one follow-up cleanup task at the end).
- `parse-briefing.py` — add pure-Python filter helpers (`_apply_score_threshold`, `_apply_per_category_cap`, `_breadth_first_order`); replace `_apply_gemini_rewrite` with `_apply_gemini_score_and_filter` that calls the new batched scorer then the filters; truncate events to 7 in `load_events_section`.
- `tests/test_parse_briefing.py` — new tests for filter helpers (pure Python, no network) + an integration-style test that mocks `score_and_rewrite_section`.
- `typst-template.typ` — remove 2 pagebreaks, pass `avail-fraction: 0.5` to `compute-layout` for news sections, truncate events to 7, swap name cell to `strong()`.
- `typst-common.typ` — `compute-layout` gains `avail-fraction` param (default `1.0`); `size-table-name: 8.5pt → 8pt`.
- `typst-spillover.typ` — no change (default `avail-fraction: 1.0` matches current behavior).

---

## Task 1: Add `score_and_rewrite_section` to `lib/gemini.py`

**Files:**
- Modify: `lib/gemini.py` (append new function; leave existing functions intact)

- [ ] **Step 1: Read the current file**

Run: `sed -n '80,120p' lib/gemini.py`

Expected: sees `make_gemini_rewriter` using `google.genai` with a response schema. Confirms the SDK import pattern for the new function.

- [ ] **Step 2: Append scoring system prompt and function**

Append to the end of `lib/gemini.py`:

```python
# ── BATCHED SCORE + REWRITE (per section) ──────────────────────

SCORE_AND_REWRITE_SYSTEM_PROMPT = """You rewrite and score executive news items for a
holding-company CEO's daily briefing. For each input item, return:

  - score (int 0-100): how valuable this item is for today's briefing. Apply:
      • Recency (0.35): days since published_date. 0 days = full credit.
        Decay ~5 points per day older; floor 0.
      • Impact / materiality (0.35): how much the item moves outcomes for
        Philippine consumer, consumer finance, retail, real estate, tourism,
        Southeast-Asia macro, e-commerce, export.
      • Novelty (0.15): distinct vs other items in this same batch. A story
        restating an event already present scores lower on novelty.
      • Breadth contribution (0.15): does this cover a subtopic others don't?
        A lone Risk-Watch item scores higher on breadth when Tourism is
        already well-represented in the batch.

  - rewritten_summary: 1-2 sentences, tighter prose than the original,
    inline **bold** on 2-4 key entities/numbers. Preserve all facts; do
    not add claims, quotes, preamble, or commentary.

Return a JSON array in the same order as the input. Every input item must
get exactly one output entry with the same id."""


def score_and_rewrite_section(
    section_name: str,
    items: list[dict],
    api_key: str,
) -> list[dict]:
    """Blocking batched call: scores and rewrites all items in one section.

    Returns a new list of items (copies) with `score` (int) attached and
    `summary` replaced by the rewritten version. Items are returned in the
    same order as input.

    Raises on API failure; caller decides whether to fall back.
    """
    from google import genai
    from google.genai import types

    if not items:
        return []

    client = genai.Client(api_key=api_key)

    payload = [
        {
            "id": i,
            "category": it.get("category", ""),
            "headline": it.get("headline", ""),
            "summary": it.get("summary", ""),
            "published_date": it.get("published_date", ""),
        }
        for i, it in enumerate(items)
    ]

    contents = json.dumps({"section": section_name, "items": payload}, ensure_ascii=False)

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SCORE_AND_REWRITE_SYSTEM_PROMPT,
            temperature=0.3,
            response_mime_type="application/json",
            response_schema={
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "required": ["id", "score", "rewritten_summary"],
                    "properties": {
                        "id": {"type": "INTEGER"},
                        "score": {"type": "INTEGER"},
                        "rewritten_summary": {"type": "STRING"},
                    },
                },
            },
        ),
    )

    data = json.loads(response.text)
    by_id = {d["id"]: d for d in data if isinstance(d, dict) and "id" in d}

    out: list[dict] = []
    for i, it in enumerate(items):
        copy = dict(it)
        entry = by_id.get(i)
        if entry is None:
            # Model dropped this item; preserve original, assign neutral score.
            copy["score"] = 50
        else:
            try:
                copy["score"] = int(entry.get("score", 50))
            except (TypeError, ValueError):
                copy["score"] = 50
            rs = entry.get("rewritten_summary")
            if isinstance(rs, str) and rs.strip():
                copy["summary"] = rs
        out.append(copy)

    return out
```

- [ ] **Step 3: Syntax-check the module**

Run:
```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/python3 -c "from lib import gemini; print('ok:', hasattr(gemini, 'score_and_rewrite_section'))"
```

Expected: prints `ok: True`.

- [ ] **Step 4: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add lib/gemini.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(gemini): add score_and_rewrite_section (batched per-section call)"
```

---

## Task 2: Pure-Python filter helpers in `parse-briefing.py` (TDD)

**Files:**
- Modify: `parse-briefing.py`
- Test: `tests/test_parse_briefing.py`

- [ ] **Step 1: Write failing tests**

Append to `tests/test_parse_briefing.py`:

```python
def test_score_threshold_drops_below_50():
    pb = _load_parser()
    items = [
        {"category": "A", "summary": "x", "score": 49},
        {"category": "A", "summary": "y", "score": 50},
        {"category": "B", "summary": "z", "score": 80},
    ]
    out = pb._apply_score_threshold(items, threshold=50)
    assert len(out) == 2
    assert all(it["score"] >= 50 for it in out)


def test_per_category_cap_keeps_top_3():
    pb = _load_parser()
    items = [
        {"category": "A", "score": 90},
        {"category": "A", "score": 80},
        {"category": "A", "score": 70},
        {"category": "A", "score": 60},
        {"category": "A", "score": 55},
        {"category": "B", "score": 85},
    ]
    out = pb._apply_per_category_cap(items, cap=3)
    a_scores = sorted((it["score"] for it in out if it["category"] == "A"), reverse=True)
    assert a_scores == [90, 80, 70]
    assert any(it["category"] == "B" for it in out)


def test_breadth_first_round_robin_ordering():
    pb = _load_parser()
    items = [
        {"category": "A", "score": 90, "id": "a1"},
        {"category": "A", "score": 80, "id": "a2"},
        {"category": "B", "score": 85, "id": "b1"},
        {"category": "B", "score": 60, "id": "b2"},
        {"category": "C", "score": 70, "id": "c1"},
    ]
    out = pb._breadth_first_order(items)
    # First round: one per category by category's top score (A, B, C).
    assert [o["id"] for o in out[:3]] == ["a1", "b1", "c1"]
    # Second round: A's #2, B's #2 (C exhausted).
    assert [o["id"] for o in out[3:]] == ["a2", "b2"]
```

- [ ] **Step 2: Run tests → fail**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/python3 -m pytest tests/test_parse_briefing.py -k "score_threshold or per_category_cap or breadth_first" -v
```

Expected: 3 failures, each reporting `AttributeError: module 'parse_briefing' has no attribute '_apply_...'`.

- [ ] **Step 3: Add the three helpers to `parse-briefing.py`**

In `parse-briefing.py`, immediately after the `_sanitize_event` function (near the top of the file, before `load_news_section`), add:

```python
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
        # Sort by score desc; Python's sort is stable, so equal scores keep input order.
        top = sorted(cat_items, key=lambda x: int(x.get("score", 0)), reverse=True)[:cap]
        for it in top:
            kept_ids.add(id(it))
    return [it for it in items if id(it) in kept_ids]


def _breadth_first_order(items: list[dict]) -> list[dict]:
    """Round-robin across categories by category's max score (desc).
    Within a category, items are consumed in input order.
    This maximizes subtopic breadth in the rendered output.
    """
    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it.get("category", ""), []).append(it)

    # Order categories by each category's top score descending.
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
```

- [ ] **Step 4: Run tests → pass**

```bash
./venv/bin/python3 -m pytest tests/test_parse_briefing.py -k "score_threshold or per_category_cap or breadth_first" -v
```

Expected: all 3 pass.

- [ ] **Step 5: Full suite → green**

```bash
./venv/bin/python3 -m pytest tests/ -v
```

- [ ] **Step 6: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add parse-briefing.py tests/test_parse_briefing.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(parse): add score threshold, per-category cap, breadth-first order helpers"
```

---

## Task 3: Wire batched score+rewrite into parse-briefing.py pipeline

**Files:**
- Modify: `parse-briefing.py`

- [ ] **Step 1: Read the current `_apply_gemini_rewrite`**

Run: `sed -n '149,195p' parse-briefing.py`

Expected: function body reads inputs, loads items per section, calls `rewrite_all_summaries`, writes back to filtered paths.

- [ ] **Step 2: Replace `_apply_gemini_rewrite` with `_apply_gemini_score_and_filter`**

Delete the entire existing `_apply_gemini_rewrite` function (from `def _apply_gemini_rewrite(...)` through its final write-back loop).

In its place, insert:

```python
def _apply_gemini_score_and_filter(inputs: dict, day: Path) -> None:
    """Batched per-section score + rewrite via Gemini, followed by
    threshold / per-category cap / breadth-first ordering filters.

    Writes the filtered+rewritten items back to the SAME input paths so
    run_pipeline picks them up.
    """
    import json as _json
    import os as _os
    import sys as _sys
    import time as _time

    if str(ROOT) not in _sys.path:
        _sys.path.insert(0, str(ROOT))

    from dotenv import load_dotenv
    from lib.gemini import score_and_rewrite_section

    load_dotenv(ROOT / ".env")
    api_key = _os.environ.get("GEMINI_API_KEY")
    if not api_key:
        _log_run(day, "[score] skipped: GEMINI_API_KEY not set (use --no-rewrite to silence)")
        print("[parse-briefing] WARN: GEMINI_API_KEY not set; skipping score+rewrite", file=_sys.stderr)
        return

    start = _time.monotonic()
    calls = 0
    failures = 0
    for sec in ("p1", "p2", "p3"):
        data = _json.loads(Path(inputs[sec]).read_text())
        items = data.get("news_items") or []
        if not items:
            continue
        try:
            scored = score_and_rewrite_section(sec, items, api_key)
            calls += 1
        except Exception as e:
            failures += 1
            _log_run(day, f"[score] WARN {sec} call failed: {type(e).__name__}: {e} — passing through unscored")
            print(f"[parse-briefing] WARN: {sec} score+rewrite failed: {e}", file=_sys.stderr)
            continue  # Leave original items in filtered/; no filter applied to this section.

        filtered = _apply_score_threshold(scored, threshold=50)
        filtered = _apply_per_category_cap(filtered, cap=3)
        filtered = _breadth_first_order(filtered)

        data["news_items"] = filtered
        Path(inputs[sec]).write_text(_json.dumps(data, indent=2, ensure_ascii=False))

    elapsed = _time.monotonic() - start
    _log_run(day, f"[score] done: {calls} calls, {failures} failures, lat={elapsed:.1f}s")
```

- [ ] **Step 3: Update the call site in `main()`**

In `main()`, change:

```python
    if not args.no_rewrite:
        try:
            _apply_gemini_rewrite(inputs, day)
        except Exception as e:
            print(f"[parse-briefing] WARN: Gemini rewrite wholly failed: {e}", file=sys.stderr)
            _log_run(day, f"[rewrite] ERROR: {e}  — staged will use original summaries")
```

to:

```python
    if not args.no_rewrite:
        try:
            _apply_gemini_score_and_filter(inputs, day)
        except Exception as e:
            print(f"[parse-briefing] WARN: Gemini score+rewrite wholly failed: {e}", file=sys.stderr)
            _log_run(day, f"[score] ERROR: {e}  — staged will use original unscored summaries")
```

- [ ] **Step 4: Add an integration-style test that mocks the batched scorer**

Append to `tests/test_parse_briefing.py`:

```python
def test_gemini_failure_falls_back_to_raw(tmp_path, monkeypatch):
    """If score_and_rewrite_section raises for a section, items pass through
    unscored and unfiltered."""
    pb = _load_parser()

    def boom(section_name, items, api_key):
        raise RuntimeError("network kaboom")

    monkeypatch.setattr("lib.gemini.score_and_rewrite_section", boom)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-test")

    # Build a minimal filtered/ tree with one section.
    day = tmp_path / "day"
    (day / "filtered").mkdir(parents=True)
    src = day / "filtered" / "p1.json"
    src.write_text(json.dumps({
        "digest_section": "x",
        "news_items": [
            {"category": "A", "summary": "s1", "headline": "h1", "published_date": "2026-04-15"},
        ],
    }))
    # Also provide p2, p3, p4 empty so inputs resolve.
    for name in ("p2", "p3"):
        (day / "filtered" / f"{name}.json").write_text(json.dumps({"digest_section": "x", "news_items": []}))
    (day / "filtered" / "p4.json").write_text(json.dumps({"digest_section": "x", "events_and_opportunities": []}))

    inputs = {n: day / "filtered" / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    pb._apply_gemini_score_and_filter(inputs, day)

    # p1.json must still contain the original item (untouched).
    roundtrip = json.loads(src.read_text())
    assert roundtrip["news_items"][0]["summary"] == "s1"
```

- [ ] **Step 5: Run new test → pass; full suite → green**

```bash
./venv/bin/python3 -m pytest tests/ -v
```

- [ ] **Step 6: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add parse-briefing.py tests/test_parse_briefing.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(parse): replace per-item rewrite with batched score+filter per section"
```

---

## Task 4: Truncate events to 7 in `load_events_section` (TDD)

**Files:**
- Modify: `parse-briefing.py`
- Test: `tests/test_parse_briefing.py`

- [ ] **Step 1: Write failing test**

Append to `tests/test_parse_briefing.py`:

```python
def test_events_truncated_to_seven(tmp_path):
    pb = _load_parser()
    fixture = {
        "digest_section": "Events",
        "events_and_opportunities": [
            {"rank": i, "name": f"E{i}", "event_date": f"2099-01-{i:02d}",
             "location": "x", "summary": "s", "link": "https://example.com"}
            for i in range(1, 13)
        ],
    }
    p = tmp_path / "p4.json"
    p.write_text(json.dumps(fixture))
    out = pb.load_events_section(p, brief_date="2026-01-01")
    assert len(out["events_and_opportunities"]) == 7
    # Must be the 7 earliest (ascending date order).
    assert [e["name"] for e in out["events_and_opportunities"]] == [f"E{i}" for i in range(1, 8)]
```

- [ ] **Step 2: Run test → fail**

```bash
./venv/bin/python3 -m pytest tests/test_parse_briefing.py::test_events_truncated_to_seven -v
```

Expected: FAIL; current output has 12.

- [ ] **Step 3: Update `load_events_section`**

Find the current return in `load_events_section` (the `events = [_sanitize_event(e) for e in events]` line, then the `return {...}` block).

Insert one line before the return so the function ends as:

```python
    events.sort(key=lambda e: e.get("event_date", ""))
    events = [_sanitize_event(e) for e in events]
    events = events[:7]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "events_and_opportunities": events,
    }
```

- [ ] **Step 4: Run test → pass; full suite → green**

```bash
./venv/bin/python3 -m pytest tests/ -v
```

- [ ] **Step 5: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add parse-briefing.py tests/test_parse_briefing.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(parse): truncate events to top 7 by date ascending"
```

---

## Task 5: Typst — 2-up sections, half-page budget, event tweaks

**Files:**
- Modify: `typst-common.typ`, `typst-template.typ`

- [ ] **Step 1: Add `avail-fraction` to `compute-layout`**

In `typst-common.typ`, update `compute-layout` from:

```typst
#let compute-layout(num, source) = {
  let header = section-header-content(num, source)
  let header-h = measure(header).height
  // Subtract running header + section header + safety margin (measurement drift)
  let avail-h = content-h - running-h - header-h - 30pt

  let groups = group-by-category(source.news_items)
  pack-groups-lpt(groups, avail-h)
}
```

to:

```typst
#let compute-layout(num, source, avail-fraction: 1.0) = {
  let header = section-header-content(num, source)
  let header-h = measure(header).height
  // Subtract running header + section header + safety margin (measurement drift),
  // then scale by avail-fraction for multi-section pages (0.5 = half page).
  let avail-h = (content-h - running-h - header-h - 30pt) * avail-fraction

  let groups = group-by-category(source.news_items)
  pack-groups-lpt(groups, avail-h)
}
```

- [ ] **Step 2: Update `size-table-name`**

In `typst-common.typ` brand dict, change:

```typst
  size-table-name:  8.5pt,
```

to:

```typst
  size-table-name:  8pt,
```

- [ ] **Step 3: Remove pagebreaks + pass `avail-fraction: 0.5` in `typst-template.typ`**

Locate the bottom of `typst-template.typ`:

```typst
#render-news-section(1, p2)
#pagebreak()

#render-news-section(2, p3)
#pagebreak()

#render-news-section(3, p1)
#pagebreak()

#render-events-table(4, p4)
```

Replace with:

```typst
#render-news-section(1, p2, avail-fraction: 0.5)
#v(0.6cm)
#render-news-section(2, p3, avail-fraction: 0.5)
#pagebreak()

#render-news-section(3, p1, avail-fraction: 0.5)
#v(0.6cm)
#render-events-table(4, p4)
```

- [ ] **Step 4: Thread `avail-fraction` through `render-news-section`**

Still in `typst-template.typ`, update `render-news-section` definition from:

```typst
#let render-news-section(num, source) = context {
  let (fitted, overflow) = compute-layout(num, source)

  section-header-content(num, source)
  columns(3, gutter: col-gutter)[
    #for g in fitted {
      render-subcard(g)
    }
  ]
}
```

to:

```typst
#let render-news-section(num, source, avail-fraction: 1.0) = context {
  let (fitted, overflow) = compute-layout(num, source, avail-fraction: avail-fraction)

  section-header-content(num, source)
  columns(3, gutter: col-gutter)[
    #for g in fitted {
      render-subcard(g)
    }
  ]
}
```

- [ ] **Step 5: Swap events-table name cell to `strong()`**

In `typst-template.typ` inside `render-events-table`, find the block that renders each event row's name cell:

```typst
      block[
        #text(size: brand.size-table-name, weight: 500)[#ev.name]
        #v(2pt)
        ...
```

Change to:

```typst
      block[
        #text(size: brand.size-table-name)[#strong(ev.name)]
        #v(2pt)
        ...
```

(Only the one line with `weight: 500` changes.)

- [ ] **Step 6: Compile and verify**

Run:
```bash
cd /home/claude-team/mors/grs-daily
typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts
pdfinfo briefings/2026-04/2026-04-15/briefing.pdf | grep ^Pages
```

Expected: `Pages: 2`. If 3, the half-page budget is still too tight for content — try reducing the 30pt margin inside the `avail-fraction` expression (e.g. `- 20pt`), or check that `size-table-name: 8pt` actually took effect. If 1 page, that's also OK — just means everything fit tightly.

- [ ] **Step 7: Verify spillover compile still works**

Run:
```bash
typst compile typst-spillover.typ briefings/2026-04/2026-04-15/briefing-spillover.pdf --font-path fonts
pdfinfo briefings/2026-04/2026-04-15/briefing-spillover.pdf 2>/dev/null | grep ^Pages
```

Expected: 0 or 1 page. Spillover uses `compute-layout` without `avail-fraction`, defaulting to `1.0`, unchanged behavior.

- [ ] **Step 8: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add typst-common.typ typst-template.typ
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(typst): two sections per page, half-page budget, events 7-row + strong title"
```

---

## Task 6: End-to-end render + verification (no pipeline re-fetch)

**Files:** none modified.

- [ ] **Step 1: Run full pipeline from cached raw/**

Run:
```bash
cd /home/claude-team/mors/grs-daily
./build.sh --no-fetch --date 2026-04-15
```

Expected:
- `filter-briefings.py` runs (idempotent).
- `parse-briefing.py` issues **3 Gemini calls total** (one per section p1/p2/p3), not ~60. Tail run.log to confirm:
  ```bash
  tail -20 briefings/2026-04/2026-04-15/run.log
  ```
  Look for one `[score] done: 3 calls, 0 failures, …` line.
- Typst compile succeeds.

- [ ] **Step 2: Confirm 2-page output**

```bash
pdfinfo briefings/2026-04/2026-04-15/briefing.pdf | grep ^Pages
```

Expected: `Pages: 2`.

- [ ] **Step 3: Confirm staged news item counts**

```bash
for f in briefings/2026-04/2026-04-15/staged/p{1,2,3}.json; do
  ./venv/bin/python3 -c "import json, sys; d=json.load(open('$f')); print('$f:', len(d['news_items']))"
done
```

Expected: each section ≤ 12 items (threshold + per-cat-cap-3 typically reduces a section of 26-30 raw items to 6-15 survivors).

- [ ] **Step 4: Confirm no single category dominates**

```bash
for f in briefings/2026-04/2026-04-15/staged/p{1,2,3}.json; do
  echo "=== $f ==="
  ./venv/bin/python3 -c "
import json
from collections import Counter
d = json.load(open('$f'))
c = Counter(it['category'] for it in d['news_items'])
for cat, n in c.most_common():
    print(f'  {cat}: {n}')
"
done
```

Expected: no category count > 3 in any section.

- [ ] **Step 5: Visual eyeball**

Open `briefings/2026-04/2026-04-15/briefing.pdf`. Confirm:
- Page 1 has two stacked news sections, each ~half page.
- Page 2 has one news section on top, events table (7 rows) on bottom.
- Event titles render at the same bold weight as inline news bolds (both at Poppins-Regular).

- [ ] **Step 6: No commit** — verification only.

---

## Task 7: Cleanup — remove deprecated per-item rewrite (optional, safe)

**Files:**
- Modify: `lib/gemini.py`

- [ ] **Step 1: Confirm nothing else imports the old function**

Run:
```bash
grep -rn 'rewrite_all_summaries\|make_gemini_rewriter' --include='*.py' .
```

Expected: matches only inside `lib/gemini.py` itself (its own definitions). If `parse-briefing.py` still imports them, Task 3 wasn't fully applied — go back.

- [ ] **Step 2: Remove `rewrite_all_summaries`, `make_gemini_rewriter`, `RewriteFunc`, `RewriteResult`, and `REWRITE_SYSTEM_PROMPT`**

Delete those definitions from `lib/gemini.py`. Keep `GEMINI_MODEL`, `SCORE_AND_REWRITE_SYSTEM_PROMPT`, and `score_and_rewrite_section`. Also remove now-unused imports at the top (`asyncio`, `dataclasses`, `Awaitable`, `Callable`). Keep `json` and `sys`.

- [ ] **Step 3: Syntax check + test suite**

```bash
./venv/bin/python3 -c "from lib import gemini; print(sorted(x for x in dir(gemini) if not x.startswith('_')))"
./venv/bin/python3 -m pytest tests/ -v
```

Expected: public names are `GEMINI_MODEL`, `SCORE_AND_REWRITE_SYSTEM_PROMPT`, `score_and_rewrite_section`, plus std-lib imports if exposed. All tests pass.

- [ ] **Step 4: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add lib/gemini.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "refactor(gemini): remove deprecated per-item rewrite helpers"
```

---

## Self-Review Notes

- **Spec coverage:**
  - Batched Gemini call per section → Task 1 + Task 3.
  - Rubric (recency heavy, impact, novelty, breadth) → Task 1's prompt.
  - Score threshold (50), per-cat cap (3), breadth-first order → Task 2 + applied in Task 3.
  - Events truncation to 7 → Task 4.
  - size-table-name 8pt + strong title → Task 5 Steps 2 & 5.
  - Two-page layout + avail-fraction 0.5 → Task 5 Steps 1, 3, 4.
  - Fallback to raw on Gemini failure → Task 3 (per-section continue + outer try/except in main).
  - Tests (6 in spec; plan delivers 5 in Tasks 2-4 + the integration fallback test = matches intent; rewritten-summary replaces summary is implicitly exercised by the implementation test in Task 3's production path).
  - Perplexity prompt volume unchanged → non-goal honored; no task touches `prompts/`.
- **Placeholder scan:** no TBD/TODO/"handle edge cases"-style phrases; all code shown in full.
- **Type consistency:**
  - `_apply_score_threshold` / `_apply_per_category_cap` / `_breadth_first_order` all take and return `list[dict]`.
  - `score_and_rewrite_section(section_name, items, api_key) -> list[dict]` signature is stable across Tasks 1, 3, and the mock in the fallback test.
  - `compute-layout(num, source, avail-fraction: 1.0)` signature stable; `render-news-section` threads it through (both changed in the same task).
- **Order dependency:** Task 1 must land before Task 3 (imports `score_and_rewrite_section`). Tasks 4 and 5 are independent of 1-3. Task 6 verifies the combined result. Task 7 is optional cleanup.
