# Perplexity API Automation & Date-Folder Pipeline — Design

**Date:** 2026-04-15
**Status:** Approved for implementation

## Goal

Replace the current manual workflow — copying 4 prompts into Perplexity's web UI and saving 4 JSON files by hand — with a single-command automated pipeline that fetches the daily briefing from the Perplexity API, stages it, and renders the PDF. Outputs are organized into dated folders so each day's run is self-contained and archivable.

## Scope

In scope:
- New `fetch-briefings.py` that calls Perplexity API 4× in parallel with structured outputs.
- Date-folder layout: `briefings/YYYY-MM/YYYY-MM-DD/{raw,staged}/...` with PDFs at the day root.
- Modified `parse-briefing.py` and `build.sh` to read/write the new layout.
- Prompt files split from `Executive Prompts(2).md` into per-section `prompts/p*.md`, trimmed of rules now enforced by API params.
- JSON schemas for structured outputs.
- `.env`-based secret handling.
- `README.md` covering setup + daily use.

Out of scope (possible follow-ups):
- Domain allow/blocklists (revisit after a week of real runs).
- Cross-section dedup (same story appearing in p1 and p2).
- Cron/scheduled runs.
- Model-tier mixing (sonar vs sonar-pro).

## Architecture

```
build.sh (--no-fetch, --force-fetch, --date YYYY-MM-DD)
  │
  ├─► fetch-briefings.py        (new)
  │     ├─ loads PPLX_API_KEY from .env
  │     ├─ resolves today (Asia/Manila) → briefings/YYYY-MM/YYYY-MM-DD/
  │     ├─ skips if raw/ already populated (unless --force-fetch)
  │     ├─ 4× parallel Perplexity calls (asyncio + httpx)
  │     ├─ validates each response against JSON schema
  │     ├─ soft-checks sentence count per summary (log-only)
  │     └─ writes raw/p1..p4.json + run.log
  │
  ├─► parse-briefing.py         (modified)
  │     ├─ takes a date arg, reads briefings/.../raw/
  │     ├─ sanitizes (existing blind-spot scrubbing), sorts, filters past events
  │     └─ writes briefings/.../staged/ + brief-meta.json
  │
  └─► typst compile
        ├─ reads briefings/<today>/staged/ (path via env var)
        └─ writes briefings/<today>/briefing.pdf (+ spillover if overflow)
```

## Folder layout

```
briefings/
  2026-04/
    2026-04-15/
      raw/            # exact Perplexity responses (content of choices[0].message.content)
        p1.json
        p2.json
        p3.json
        p4.json
      staged/         # post-parse, ready for Typst
        p1.json
        p2.json
        p3.json
        p4.json
        brief-meta.json
      briefing.pdf
      briefing-spillover.pdf    # only when overflow
      run.log
```

Existing root-level `p*-20260414.json` files and `assets/` are left untouched. Old runs are not migrated; the new layout takes effect from today forward.

## Perplexity API calls

### Shared parameters (all 4 calls)

```python
{
  "model": "sonar-pro",
  "temperature": 0.2,
  "max_tokens": 4000,
  "return_related_questions": False,
  "return_images": False,
}
```

### System prompt (shared by p1/p2/p3)

```
You are an executive intelligence analyst for a holding company CEO with
interests in lending, microfinance, e-commerce, advertising, marketing,
real estate, hotels/resorts, and investments. Write punchy, direct,
active-voice sentences. Each summary is exactly 2 sentences:
(1) core event, (2) business impact + strategic action. Rank items by
business impact to the CEO (index 0 = highest). Consolidate duplicate
stories across sources into one item with multiple URLs.
```

### P1 — Global Macro, Vietnam, Risk Watch

Adds: `search_recency_filter: "week"`, `response_format: json_schema (NEWS_SECTION_SCHEMA)`.

User prompt (trimmed): topic list only — World Macro & Tech; Vietnam Expansion; Global E-commerce; Risk Watch (2–3 blind spots). Sets `digest_section = "Global Macro, Vietnam & Risk Watch"`.

### P2 — Philippine Core Operations & Finance

Adds everything from P1 plus `web_search_options.user_location = {"country": "PH"}`. Topics: PH macro, PH e-commerce & retail, PH consumer finance (SSS/GSIS, Asialink, Esquire, ASA Microfinance), outdoor advertising.

### P3 — Philippine Real Estate & Tourism

Same params as P2 (PH-localized, news schema, week recency). Topics: BGC/Makati premium real estate; Palawan/Siargao/Boracay/El Nido infrastructure & property value drivers.

### P4 — Expos, Events, Export

Different recency rules:
```python
"search_after_date_filter":  (today - 180 days).isoformat(),
"search_before_date_filter": (today + 365 days).isoformat(),
"response_format": {"type": "json_schema", "json_schema": {"schema": EVENTS_SECTION_SCHEMA}},
```

Note: `search_after/before_date_filter` filters by article publication date, not event date. Event-date validity (future, within 12 months) is enforced by the schema + post-filter in `parse-briefing.py` (which already does this).

System prompt variant `SYSTEM_EVENTS` omits the "2 sentences of business impact" rule tone and emphasizes networking/attendance value.

### Rule-to-mechanism mapping

| Old prompt rule | New mechanism |
|---|---|
| "NO FLUFF / output only JSON" | `response_format: json_schema` |
| "REQUIRED JSON FORMAT: {...}" | `response_format: json_schema` |
| "last 7 days" | `search_recency_filter: "week"` |
| "exactly 13-15 items" | Schema `minItems` / `maxItems` |
| "summary exactly 2 sentences" | System prompt + soft post-check (log warning) |
| "URLs to actual articles" | Schema `format: uri` + `minItems: 1` |
| "PH-focused" (p2/p3) | `web_search_options.user_location` |
| "future events within 12 months" (p4) | Prompt + post-filter in parse-briefing.py |
| "order by business impact" | System prompt (no API equivalent) |

Trimmed prompts live at `prompts/p1.md` … `prompts/p4.md`. `Executive Prompts(2).md` stays in the repo as historical reference.

## JSON schemas

`schemas/news_section.json` — for p1/p2/p3:
```json
{
  "type": "object",
  "required": ["digest_section", "news_items"],
  "properties": {
    "digest_section": {"type": "string"},
    "news_items": {
      "type": "array", "minItems": 10, "maxItems": 15,
      "items": {
        "type": "object",
        "required": ["rank","published_date","headline","category","summary","sources"],
        "properties": {
          "rank": {"type": "integer", "minimum": 1},
          "published_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
          "headline": {"type": "string"},
          "category": {"type": "string"},
          "summary": {"type": "string"},
          "sources": {"type": "array", "minItems": 1, "items": {"type": "string", "format": "uri"}}
        }
      }
    }
  }
}
```

`schemas/events_section.json` — for p4: same outer shape, inner array keyed `events_and_opportunities` with `{name, type, announcement_date, event_date, location, summary, link}`, `minItems: 10, maxItems: 12`.

## Runtime behavior

### `build.sh` flags

| Invocation | Behavior |
|---|---|
| `./build.sh` | If today's `raw/` has all 4 files, skip fetch; always re-stage + render. Else fetch + stage + render. |
| `./build.sh --no-fetch` | Never hit API. Fail loud if `raw/` missing. Use when iterating on Typst. |
| `./build.sh --force-fetch` | Always hit API, overwrite `raw/`. Use if a run looks weak. |
| `./build.sh --date 2026-04-10` | Re-render a past day from its cached `raw/`. Implies `--no-fetch`. |

### Fetch flow

1. Load `.env`. Abort if `PPLX_API_KEY` missing.
2. Compute today in `Asia/Manila`. Resolve target dir.
3. Skip if `raw/p1..p4.json` all exist and `--force-fetch` not set.
4. Fire 4 API calls in parallel via `asyncio` + `httpx`.
5. Retry each up to 3× with exponential backoff (2s / 6s / 18s) on network errors, HTTP 429, HTTP 5xx, or schema validation failure.
6. Write responses atomically (`.tmp` → rename).
7. Append to `run.log`: per-call latency, token counts, cost estimate, retry count.
8. If any of the 4 fail after all retries, exit non-zero. Do not write a partial set. User reruns.

### Sentence-count soft check

Regex-count sentences per `summary` after a successful fetch. If count is not exactly 2, log a `WARN` line to `run.log`. Never fails the run — we'd rather have the intel than block on formatting.

### Timezone

Today's date is computed using `Asia/Manila`, not UTC. User runs in PH morning; folder name matches their local day.

## Secret handling

`.env` file (gitignored) contains `PPLX_API_KEY=pplx-...`. `.env.example` is committed and shows the shape. `fetch-briefings.py` uses `python-dotenv` to load it. No key in any prompt, script, or log.

## .gitignore additions

```
.env
briefings/**/raw/
briefings/**/staged/
briefings/**/run.log
```

PDFs are **not** ignored — they're the deliverable, and keeping them in git history makes the repo a self-contained archive of every daily briefing.

## Dependencies

Add to `requirements.txt`:
- `httpx` — async HTTP client
- `python-dotenv` — `.env` loader
- `jsonschema` — response validation

## Failure modes & observability

- **API key missing:** abort with clear message naming `.env` and the env var.
- **Rate limit (429) / transient 5xx:** retry with backoff; eventual hard failure exits non-zero.
- **Schema validation fails:** retry (model may self-correct); after 3 failures, hard fail with a dump of the offending response to `raw/pN.json.rejected` for debugging.
- **Sentence count off:** warning only, never blocks the run.
- **`run.log`** is per-day, appended-to on reruns. Contains timestamp, section id, status, latency, token counts, cost estimate, retry count.

Typical daily cost: ~$0.05–$0.12. Monthly: ~$2–$4.

## README

New `README.md` at repo root covers:
- What this project does (one-paragraph overview).
- One-time setup: clone, `python3 -m venv venv && source venv/bin/activate`, `pip install -r requirements.txt`, install `typst` + `pdfinfo`, `cp .env.example .env` and paste Perplexity key, `./scripts/fetch-fonts.sh`.
- Daily use: `./build.sh` → PDF at `briefings/YYYY-MM/YYYY-MM-DD/briefing.pdf`.
- Flags: `--no-fetch`, `--force-fetch`, `--date YYYY-MM-DD`.
- Editing prompts: files in `prompts/`.
- Where things live: folder-layout diagram.
- Cost expectations.
- Troubleshooting: what to do when a run fails schema validation, missing key, rate limits.

## Testing

- Keep existing tests in `tests/` passing against the modified `parse-briefing.py`.
- Add a unit test for `fetch-briefings.py` that mocks `httpx` and asserts: retry behavior, schema validation failure triggers retry, atomic write, skip-if-exists logic.
- Add an end-to-end smoke test: run `fetch-briefings.py --dry-run` against a recorded fixture response and verify `raw/` is populated correctly.

## Open questions deferred to follow-up

- Whether to introduce a domain allow/blocklist once we have a week of real source data.
- Whether cross-section dedup (same story in p1 and p2) is worth implementing.
- Whether to cron this (e.g., 7am PH) or keep it manual.
