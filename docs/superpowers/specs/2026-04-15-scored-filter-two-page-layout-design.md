# Scored Filter + Two-Page Layout

**Date:** 2026-04-15
**Status:** Draft

## Problem

The daily briefing today produces 4 pages (one per section) plus 1–2 pages of spillover. The user wants:

- **Two pages total.** Page 1 = sections 1+2 stacked; page 2 = section 3 + events table stacked.
- Each section capped at roughly half a page.
- Content cut by **breadth and impact**, not by first-come-first-served, so a section dominated by one topic (e.g. Tourism 16 items) doesn't crowd out other subtopics.
- Recency weighted heavily in selection — items dropped today naturally resurface in future briefings (cross-day dedup reads only `staged/`, so cut items aren't remembered).

## Goals

- Replace the existing per-item Gemini rewrite with a **single batched Gemini Flash call per section** that both scores and rewrites in one round-trip, eliminating ~57 API round-trips per day.
- Apply a **breadth-first selection**: per-category cap of 3, minimum score threshold of 50/100, round-robin across categories ordered by score.
- Re-organize the Typst layout so each news section fits in ~½ page, two per physical page.
- Trim the events table to 7 rows; align its typography with the new body/bold weights.

## Non-Goals

- No change to Perplexity prompts (`prompts/p*.md`) or fetch-briefings.py — current "~30 items / section" is the right candidate pool.
- No change to YouTube subscriber filtering or Jaccard dedup logic.
- No change to spillover rendering (`typst-spillover.typ`) beyond what it already does — if things overflow, they still go to spillover. In practice, the new budget should rarely need spillover.

## Architecture

```
raw/ → filter-briefings.py       (YT + intra/cross-day Jaccard dedup; unchanged)
     → filtered/
     → parse-briefing.py         (NEW: batched score+rewrite + breadth-first select + cap + sort)
     → staged/                   (assets/ symlink)
     → typst compile (MODIFIED: 2 sections per page)
     → briefing.pdf (2 pages)
```

## Changes

### `parse-briefing.py`

Replace the current per-item parallel Gemini rewrite with one batched call per news section.

**Request shape (per section):**

Input to Gemini Flash:
- A `response_schema` requiring an array of `{id, score (int 0-100), rewritten_summary (string)}`.
- The items as a JSON array, each with `id` (1-based index), `category`, `headline`, `summary`, `published_date`.
- A rubric prompt (below) explaining how to score.

**Rubric (embedded in the prompt):**

> Score each item 0-100 based on:
> - **Recency** (weight 0.35): days since `published_date`. 0 days → full credit; decays ~5 points/day older.
> - **Impact / materiality** (weight 0.35): how much the item moves outcomes for the user's domains — Philippine consumer, consumer finance, retail, real estate, tourism, Southeast-Asia macro, e-commerce, export.
> - **Novelty** (weight 0.15): is this a distinct story vs the others in this batch? Stories that restate the same event receive lower novelty.
> - **Breadth contribution** (weight 0.15): does this cover a subtopic that other batch items don't? A lone Risk-Watch item scores higher on breadth than one more Tourism item when Tourism is already well-represented.
>
> Also produce `rewritten_summary`: 1-2 sentences, tighter prose than the original, inline `**bold**` on key entities/numbers. Preserve all factual content; do not add claims.

**Post-response processing:**

After the call returns, for each item:
- Attach `score` and replace `summary` with `rewritten_summary`.

Then filter in this order per section:
1. **Score threshold:** drop items with `score < 50`.
2. **Per-category cap:** for each category, keep only the top 3 by score.
3. **Breadth-first ordering** (round-robin across categories by rank): rebuild the `news_items` list so that rendering order rotates through categories. This ordering is what downstream grouping and packing see.

After filtering: continue with existing sanitize + rank tie-break sort.

**Events (p4):** no scoring. After existing date-ascending sort and filter-past-events logic, truncate to top 7.

**Fallback:** if the Gemini call fails (timeout, schema-mismatch, network), log the failure loudly and fall back to "no scoring": keep all items, no filter, use original summaries. This mirrors the existing `--no-rewrite` behavior.

### `typst-template.typ`

Remove the `#pagebreak()` calls between sections 1↔2 and 3↔4:

```typst
#render-news-section(1, p2)
#render-news-section(2, p3)
#pagebreak()
#render-news-section(3, p1)
#render-events-table(4, p4)
```

Each news section must render inside approximately half the content area. `compute-layout` in `typst-common.typ` gains an `avail-fraction` parameter (default `1.0` for spillover; main template calls with `0.5`). Internally:

```typst
let avail-h = (content-h - running-h - header-h - 30pt) * avail-fraction
```

Event table: truncate the events array to 7 rows before rendering — simplest in `typst-template.typ` via `events.slice(0, calc.min(7, events.len()))`.

### `typst-common.typ`

- `brand.size-table-name`: `8.5pt` → `8pt`

### Events table name cell (in `typst-template.typ`)

Change:
```typst
text(size: brand.size-table-name, weight: 500)[#ev.name]
```
to:
```typst
text(size: brand.size-table-name)[#strong(ev.name)]
```

This makes event titles follow the shared `#set strong(delta: 100)` rule (body 300 + delta 100 = 400 = Poppins-Regular), matching news-card inline bold.

### Tests (`tests/test_parse_briefing.py`)

Add unit tests that mock the Gemini client:

1. **test_score_threshold_drops_low** — items with score < 50 are removed.
2. **test_per_category_cap_keeps_top_3** — a category with 5 items is reduced to its top 3 by score.
3. **test_breadth_first_ordering** — output alternates categories (cat-A #1, cat-B #1, cat-C #1, cat-A #2, …).
4. **test_batched_call_uses_rewritten_summary** — verifies the returned `rewritten_summary` replaces the original `summary`.
5. **test_gemini_failure_falls_back_to_raw** — if the client raises, all items pass through unfiltered and unrewritten; a log line notes the fallback.
6. **test_events_truncated_to_seven** — `load_events_section` returns at most 7 events.

## Verification

- `./venv/bin/python3 -m pytest` — all green.
- `./build.sh --no-fetch --date 2026-04-15` — produces `briefings/2026-04/2026-04-15/briefing.pdf`.
- `pdfinfo briefing.pdf` reports **2 pages** (no more, no less). If 3, the 50% caps aren't tight enough and one section spilled to a new page — investigate before accepting.
- `pdfinfo briefing-spillover.pdf` — may not exist (ideal), or may be 1 page if the packer pushed a few items out.
- Visual check: each news section occupies ~top/bottom half of its physical page; events table is ≤7 rows and visually weighted like the news cards.
- **Cost verification:** the parse step should make 3 Gemini calls (one per section) plus any warm-up, not ~60. Tail `run.log` or add a counter assertion.

## Risks

- **Model scoring drift:** Gemini may return inconsistent scores on borderline items. Mitigation: the per-category cap + threshold acts as a guard rail; re-running produces similar-but-not-identical briefings — acceptable for a daily.
- **Schema adherence:** response_schema usage in `google.genai` should be exercised; malformed responses fall back to "no scoring" path.
- **Half-page geometry:** the existing LPT packer's per-category cap-of-2 logic still applies. With halved `avail-h`, some items will overflow; they go to spillover as before. Long-term, could consider "promote next-day" instead of spillover — out of scope.

## Affected Files

- `parse-briefing.py` — large diff: replace rewrite loop with batched call + score/filter/order logic.
- `tests/test_parse_briefing.py` — 6 new tests.
- `typst-template.typ` — remove 2 pagebreaks, truncate events, adjust event-name cell.
- `typst-common.typ` — 1 brand token change + `compute-layout` signature gains `avail-fraction`.
- `typst-spillover.typ` — `compute-layout` caller passes `avail-fraction: 1.0` (effectively no change if default stays 1.0).

## Migration / Ops

- Existing cached `raw/` and `filtered/` remain valid. The change is in parse; a simple re-run `./build.sh --no-fetch --date 2026-04-15` picks up the new behavior.
- Gemini API key remains `GEMINI_API_KEY` env var — unchanged.
