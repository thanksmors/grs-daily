# v2: Template swap + YouTube filter + Jaccard dedup + Gemini rewrite — Design

**Date:** 2026-04-15
**Status:** Approved for implementation
**Supersedes nothing** — builds on the v1 pipeline (`2026-04-15-perplexity-api-automation-design.md`).

## Goal

Improve briefing quality in four ways, without changing the v1 API-fetch pipeline:

1. **Template refresh** — apply all five style bundles from `.temp/` (lighter type, minimalist section headers, inline-bold summaries, smarter column packing, simpler page chrome).
2. **YouTube source filter** — remove YouTube URLs whose channel has fewer than 500,000 subscribers. Keep items that still have ≥1 source after filtering.
3. **Jaccard dedup** — merge near-duplicate items within the same section category (threshold 0.2 on headline+summary tokens). Preserve discarded item sources as additional sources on the kept item.
4. **Gemini rewrite** — rewrite each p1/p2/p3 news summary with `gemini-3-flash-preview` for tighter prose and `**markdown bold**` on the most significant phrases/numbers/entities.

## Scope

In scope:
- Wholesale copy of `.temp/typst-common.typ`, `.temp/typst-template.typ`, `.temp/typst-spillover.typ` over the live files; delete `.temp/` afterward.
- New `filter-briefings.py` covering YT filter + Jaccard dedup.
- Gemini rewrite absorbed into modified `parse-briefing.py`.
- New `filtered/` intermediate folder between `raw/` and `staged/`.
- New env vars `YT_API_KEY`, `GEMINI_API_KEY` in `.env` / `.env.example`.
- New `--no-rewrite` flag on `build.sh`.
- README rewrite covering v2 flow, all flags, and new env vars.

Out of scope:
- Changes to Perplexity prompts (bolding is now Gemini's job, rules stay the same).
- Cross-section dedup.
- Events (p4) rewrite.
- Cross-day dedup (merging today's story with yesterday's).
- Domain allow/blocklists (still deferred from v1).

## Architecture

```
fetch-briefings.py         →  raw/         (Perplexity exact, unchanged)
                                    │
filter-briefings.py  NEW   →  filtered/    (YT filter + Jaccard dedup)
                                    │
parse-briefing.py    MOD   →  staged/      (Gemini rewrite + sanitize + sort)
                                    │
typst compile              →  briefing.pdf
```

Stage responsibilities:

- **fetch-briefings.py** — unchanged from v1.
- **filter-briefings.py** — per-section: for p1/p2/p3 apply YT filter then Jaccard dedup; for p4 passthrough. Writes one file per section into `filtered/`, plus an entry to `run.log`.
- **parse-briefing.py** (modified) — reads `filtered/`, runs Gemini rewrite on p1/p2/p3 `summary` fields (parallel `asyncio.gather`), applies existing sanitize/sort/past-event-filter, writes `staged/` + `brief-meta.json` + appends to `run.log`.

`headline` stays in the JSON end-to-end — used by Jaccard tokenization, not rendered by the new template.

## Folder layout

```
briefings/2026-04/2026-04-15/
  raw/          # Perplexity exact (gitignored)
  filtered/     # post YT filter + Jaccard dedup (gitignored)
  staged/       # post Gemini rewrite + sanitize + sort (gitignored)
  briefing.pdf
  briefing-spillover.pdf
  run.log
```

## YouTube filter

**Trigger.** A source URL whose host is one of: `youtube.com`, `www.youtube.com`, `m.youtube.com`, `youtu.be`.

**Channel resolution.**

| URL shape | Resolution |
|---|---|
| `youtube.com/watch?v=V` | `videos.list?id=V&part=snippet` → `snippet.channelId` |
| `youtu.be/V` | same |
| `youtube.com/channel/UCxxxx` | channel ID is in the path |
| `youtube.com/@handle` | `channels.list?forHandle=handle&part=statistics` |

Results are memoized within a single pipeline run so repeated channel references cost one lookup.

**Filter rule.** For each source URL: if YouTube and `statistics.subscriberCount < 500_000`, remove that URL from `sources`. After filtering, if `len(sources) == 0`, drop the item.

**Error handling.**
- `404` on video/channel — treat as failing the filter, remove source.
- `403` quota exceeded — log WARN, keep the source (don't drop good items because of our infra).
- Channel hides subscriber count — keep source (can't assume bad).
- Network error — retry 2×, then WARN + keep source.

**Quota.** YouTube Data API free tier is 10,000 units/day. Each run uses ~30 units. Negligible.

**Logging.**
```
[filter] 2026-04-16T07:30:28+08:00 p2 item 7 source 2 removed: youtube.com/... (12K subs)
[filter] 2026-04-16T07:30:29+08:00 p3 item 4 dropped: all sources were low-sub YT
```

## Jaccard dedup

**Scope.** Within each section (p1, p2, p3). Within each section, within each `category` value. p4 is not deduped.

**Token set construction** for an item:
1. Concatenate `headline + " " + summary`.
2. Lowercase.
3. Strip markdown bold markers (`**`) and punctuation (keep letters, digits, hyphens inside tokens like `500bn`).
4. Split on whitespace.
5. Remove stopwords: `a, an, the, of, in, to, and, for, on, at, by, with, is, are, was, were, be, been, this, that, these, those, it, its, as, from, has, have, had, will, would, could, should, or, but`.
6. Drop tokens of length 1.

Result: a `set[str]`. Jaccard similarity = `|A ∩ B| / |A ∪ B|`.

**Merge rule.** Iterate the category group in rank order (best first). For each kept item, compare against all remaining undiscarded items. When `jaccard >= 0.2`:
- Keep the item with the **newer `published_date`** (ISO compare). If tied, keep the one with the lower `rank` number (higher priority).
- Append discarded item's `sources` onto the kept item's `sources`, dedup by URL.
- Mark discarded for removal.

Final list is the un-discarded items, re-ranked 1..N in original rank order.

**Logging.**
```
[filter] 2026-04-16 p2 merged item 7 'BSP pauses rate cycle' (2026-04-12)
         into item 3 'BSP holds rates at 6.0%' (2026-04-14) jaccard=0.34,
         sources merged (2→4)
```

## Gemini rewrite

**Model:** `gemini-3-flash-preview` via `google-genai` SDK. Model name is a known risk — preview model IDs shift; verify at implementation time and adjust if needed.

**System prompt:**
```
You rewrite 2-sentence executive news summaries for a holding-company
CEO. Keep both sentences. Preserve every fact, number, and entity — do
not drop meaning or insight. Make it tighter and punchier: no filler
words, no hedging, active voice. Emphasize with **markdown bold** the
2–4 most significant items: key numbers/stats, decisive verbs or events,
and critical entities (company names, rates, dates). Do not bold more
than 4 phrases. Do not add new information. Return only the rewritten
summary — no preamble, no quotes, no commentary.
```

**Request config:**
- `response_mime_type = "application/json"`.
- `response_schema = {"type": "object", "required": ["rewritten_summary"], "properties": {"rewritten_summary": {"type": "string"}}}`.
- `temperature = 0.3`.

**Scope.** Rewrite `summary` on each item in p1, p2, p3. Never touch p4. Never touch `headline`.

**Concurrency.** All rewrites for the whole run fired in parallel via `asyncio.gather`. Expected wall time 3–8 seconds.

**Failure handling.**
- Single-item rewrite fails (timeout, API error, malformed JSON response, empty string) → keep the original summary, log WARN.
- All rewrites fail → still produce the PDF with original summaries, log ERROR. Never block the briefing.

**Logging.**
```
[rewrite] 2026-04-16 p1 13/13 ok  lat=4.2s  in=2100 out=2000 tok  est=$0.006
[rewrite] 2026-04-16 p2 15/14 ok  lat=4.1s  WARN: p2 item 9 rewrite failed, kept original
[rewrite] 2026-04-16 p3 10/10 ok  lat=3.9s
[rewrite] 2026-04-16 total: ~$0.018  wall: 4.2s
```

**Cost estimate.** ~36 rewrites per run × ~200 tokens ≈ 7K tokens total ≈ **$0.01–$0.02 per run**. Monthly: ~$0.30.

## Template swap

Copy these three files wholesale from `.temp/` over their live counterparts (no selective changes):
- `typst-common.typ`
- `typst-template.typ`
- `typst-spillover.typ`

Delete `.temp/` after the copy. Diff summary (already captured in chat history):

- Lighter, denser typography (Poppins serif, 9.5pt body, weight 300).
- Minimalist section headers — no `SECTION N` eyebrow, no horizontal rule.
- News items render `summary` only; `headline` not drawn. Summary uses `highlight-text()` helper to render `**bold**` markdown.
- Category grouping caps at 3 items per group.
- Best-fit-decreasing column packing replaces alternating-sort sequential packing.
- Single-line centered page header (`2026-04-16 · MORNING INTELLIGENCE BRIEFING`).
- Every-page footer (`Powered by Claude & Perplexity`).
- Category labels weight 400 (down from 600).
- Events table name weight 500 (down from 700).

No custom tweaks. If something turns out visually off, address in a follow-up.

## build.sh changes

Add the filter stage. Add the `--no-rewrite` flag. Keep all v1 flags.

```bash
# Fetch step — unchanged
if [[ "$NO_FETCH" -eq 1 ]]; then ...
else
  "$PY" fetch-briefings.py "${FETCH_ARGS[@]}"
fi

# Filter step — new, always runs (cheap, deterministic-ish)
"$PY" filter-briefings.py --date "$TODAY"

# Parse + rewrite — was "Parse/stage"
PARSE_ARGS=(--date "$TODAY")
if [[ "$NO_REWRITE" -eq 1 ]]; then PARSE_ARGS+=(--no-rewrite); fi
"$PY" parse-briefing.py "${PARSE_ARGS[@]}"

# Render — unchanged (assets symlink → today's staged/)
```

Flag behavior:

| Flag | Effect |
|---|---|
| `./build.sh` | Default. Fetch if `raw/` missing, always filter + rewrite + render. |
| `./build.sh --no-fetch` | Skip API. `raw/` must exist. |
| `./build.sh --force-fetch` | Re-hit Perplexity, overwrite `raw/`. |
| `./build.sh --no-rewrite` | Skip Gemini step. `staged/` has original summaries. Useful when iterating Typst or when Gemini is down. |
| `./build.sh --date YYYY-MM-DD` | Re-run past day from its `raw/`. Implies `--no-fetch`. |

## Config changes

**`.env.example`:**
```
PPLX_API_KEY=pplx-your-key-here
YT_API_KEY=your-youtube-data-api-v3-key
GEMINI_API_KEY=your-google-ai-studio-key
```

**`requirements.txt`:** add `google-genai>=1.0`.

**`.gitignore`:** add `briefings/**/filtered/`. Raw/staged already covered.

## Failure modes summary

| Stage | Failure | Behavior |
|---|---|---|
| Fetch | 4-section retry loop | v1 behavior unchanged |
| YT lookup | 403 quota / network | WARN, keep source |
| YT lookup | 404 video/channel | Remove source |
| Jaccard | N/A (pure in-process) | — |
| Gemini rewrite (one item) | Any error | WARN, keep original summary |
| Gemini rewrite (all items) | API catastrophic | ERROR, use original summaries, still produce PDF |
| Gemini rewrite | Schema violation | WARN, keep original (treat as failure) |

Design principle: **never block the briefing on a post-fetch failure.** The briefing is daily — serving original summaries with a log warning is always better than no briefing.

## README

`README.md` gets a full rewrite. Sections:

1. **What this is** — 1 paragraph.
2. **One-time setup** — Python env, Typst install, three API keys (Perplexity, YouTube Data API v3, Google AI Studio for Gemini), fonts download.
3. **Daily use** — `./build.sh`.
4. **Flags table** — `--no-fetch`, `--force-fetch`, `--no-rewrite`, `--date`.
5. **Pipeline stages** — brief ASCII diagram of raw → filtered → staged → PDF and what each stage does.
6. **Folder layout** — what's in each dated folder, what's gitignored.
7. **Editing prompts** — where prompt files live; note that bolding is Gemini's job, not Perplexity's.
8. **Cost** — typical per-run and monthly (updated to include YT + Gemini: still ~$0.10–$0.15/day because Gemini is cheap and YT is free).
9. **Troubleshooting** — common failures with remedies. Add: `--no-rewrite` as an escape hatch if Gemini is flaky; `YT_API_KEY` quota message; Gemini model-id shift warning.
10. **Tests** — `pytest -v`.

## Testing

- Unit tests for URL host detection (`is_youtube_url`).
- Unit tests for channel ID extraction from each of the 4 URL shapes.
- Unit tests for Jaccard tokenization (stopwords removed, markdown bold stripped).
- Unit tests for Jaccard merge rule (newer wins, tiebreak by rank, source union).
- Mocked unit tests for Gemini rewrite (httpx MockTransport on the Google endpoint, or mock the SDK): happy path, single-item failure keeps original, all-fail produces original-summary output.
- Mocked unit tests for YT filter: removes single low-sub source, drops item when all sources fail, keeps source on 403.
- End-to-end test (extends existing `test_e2e_no_network.py`): mocks Perplexity + YouTube + Gemini and asserts `staged/` contents match expectations.

## Open questions deferred to follow-up

- Domain allow/blocklists (still deferred from v1).
- Cross-section dedup.
- Cross-day dedup.
- Whether to cron daily.
- Whether to switch Gemini model once `gemini-3-flash-preview` graduates to GA (track release notes).
