# grs-daily — Daily Executive Briefing

Automated morning intelligence briefing for a holding-company CEO. Fetches
four curated digests from Perplexity, filters out low-quality YouTube sources,
de-duplicates across the day and the past week, rewrites each summary with
Gemini for punch and emphasis, and renders a single PDF via Typst.

## Pipeline stages

```
fetch-briefings.py    →  raw/        Perplexity API, 4 parallel calls
filter-briefings.py   →  filtered/   YouTube sub-count filter + intra-day & cross-day Jaccard dedup
parse-briefing.py     →  staged/     Gemini rewrite (p1/p2/p3 summaries) + sanitize + sort
typst compile         →  briefing.pdf
```

Each dated folder under `briefings/YYYY-MM/YYYY-MM-DD/` holds the artifacts of that day's run.

## One-time setup

```bash
# 1. Clone and enter
git clone <repo-url> && cd grs-daily

# 2. Python env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Typst (PDF typesetter) and pdfinfo
#    macOS:   brew install typst poppler
#    Ubuntu:  sudo apt install typst poppler-utils   (or: sudo snap install typst)

# 4. API keys (.env)
cp .env.example .env
# Edit .env and fill in:
#   PPLX_API_KEY     https://www.perplexity.ai/settings/api
#   YT_API_KEY       Google Cloud console → enable YouTube Data API v3 → API key
#   GEMINI_API_KEY   https://aistudio.google.com/app/apikey

# 5. Fonts (one-time download)
./scripts/fetch-fonts.sh
```

## Daily use

```bash
./build.sh
```

Outputs: `briefings/YYYY-MM/YYYY-MM-DD/briefing.pdf` (+ `briefing-spillover.pdf` when items overflow).

### Flags

| Flag | Effect |
| --- | --- |
| `./build.sh` | Default. Fetch (if `raw/` incomplete), filter, rewrite, render. Re-running is safe. |
| `./build.sh --no-fetch` | Skip Perplexity. Re-filter + re-rewrite + re-render today from cached `raw/`. |
| `./build.sh --force-fetch` | Overwrite today's `raw/` with a fresh Perplexity call. |
| `./build.sh --no-rewrite` | Skip Gemini. `staged/` uses original summaries (no inline bolding). |
| `./build.sh --date YYYY-MM-DD` | Re-run a past day from its cached `raw/`. Implies `--no-fetch`. |

## Folder layout

```
briefings/
  2026-04/
    2026-04-15/
      raw/                    # exact Perplexity API responses (gitignored)
        p1.json p2.json p3.json p4.json
      filtered/               # post YT filter + Jaccard dedup (gitignored)
        p1.json p2.json p3.json p4.json
      staged/                 # post Gemini rewrite + sanitize + sort (gitignored)
        p1.json p2.json p3.json p4.json brief-meta.json
      briefing.pdf            # committed
      briefing-spillover.pdf  # committed (when overflow)
      run.log                 # per-stage timing, tokens, cost, warnings (gitignored)
```

## What each stage does

- **fetch**: Hits Perplexity `sonar-pro` 4× in parallel. Structured-output JSON schemas guarantee valid responses. Retries 3× on 429/5xx. Writes exact response bodies to `raw/`.
- **filter** (news sections only; p4 is passthrough):
  - **YouTube filter** — looks up subscriber count for every YT source via YouTube Data API. Drops sources whose channel has < 500K subs. If all of an item's sources fail, drops the item.
  - **Intra-day Jaccard dedup** — within each section's `category` groups, merges pairs with Jaccard ≥ 0.2. Newer `published_date` wins; source URLs are unioned.
  - **Cross-day Jaccard dedup** — compares today's items against the last 6 days of `staged/` files (same section). If today's `published_date` is newer than a match, keeps it as an *update*. Otherwise drops it.
- **parse**: Rewrites `summary` on each p1/p2/p3 item with `gemini-3-flash-preview` — tighter prose, inline `**bold**` on key phrases/numbers/entities. p4 untouched. Applies pre-existing sanitization ("blind spot" → "Risk Watch"), sorts by rank, filters past events (p4), writes `staged/`.
- **typst**: Reads `staged/` via an `assets` symlink, renders the main PDF + optional spillover.

## Editing the prompts

- `prompts/p1.md` — Global Macro, Vietnam, Risk Watch
- `prompts/p2.md` — Philippine Core Ops & Finance
- `prompts/p3.md` — Philippine Real Estate & Tourism
- `prompts/p4.md` — Expos, Events, Export
- `prompts/_system_analyst.md` — shared voice/style for p1–p3
- `prompts/_system_events.md` — voice/style for p4

Mechanical rules ("last 7 days", "valid JSON", "ranked by impact") are enforced by Perplexity API parameters and JSON schemas in `schemas/`, not prompt text. **Bolding is Gemini's job**, not Perplexity's — don't add bolding instructions to these prompts.

## Cost

Typical per-run breakdown:

| Stage | Cost |
| --- | --- |
| Perplexity (4 × sonar-pro, ~30 items/section) | ~$0.25 |
| YouTube Data API (free tier, ~30 units/run) | $0.00 |
| Gemini 3 Flash Preview (~90 rewrites × ~200 tok) | ~$0.05 |
| **Total per day** | **~$0.30** |
| **Monthly** | **~$9** |

See `run.log` in each dated folder for per-run actuals.

## Troubleshooting

- **`ERROR: PPLX_API_KEY not set`** — fill in `.env` from `.env.example`.
- **`ERROR: YT_API_KEY not set`** — same; also enable "YouTube Data API v3" in your Google Cloud project.
- **`ERROR: GEMINI_API_KEY not set`** — run with `--no-rewrite` to skip the step, or add the key.
- **HTTP 429 from Perplexity** — rate-limited. Retries 3× with backoff; wait and rerun if it still fails.
- **Gemini returns malformed response** — each item's failure is isolated; the pipeline produces a PDF with original summaries for any failed rewrites. Check `run.log` for WARN lines.
- **Gemini model ID error** — `gemini-3-flash-preview` is a preview model; if Google changes the ID, update `GEMINI_MODEL` in `lib/gemini.py`.
- **PDF looks wrong / stale** — `./build.sh --force-fetch`.
- **Want to regenerate a past day** — `./build.sh --date 2026-04-10` (needs that day's `raw/` on disk).
- **Iterating on Typst templates** — `./build.sh --no-fetch --no-rewrite` renders with zero API calls.

## Tests

```bash
source venv/bin/activate && pytest -v
```
