# grs-daily — Daily Executive Briefing

Automated morning intelligence briefing for a holding-company CEO. Fetches
four curated news/events digests from Perplexity each morning and renders
them into a single PDF via Typst.

## One-time setup

```bash
# 1. Clone and enter
git clone <repo-url> && cd grs-daily

# 2. Python env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Typst (the PDF typesetter) and pdfinfo
#    macOS:   brew install typst poppler
#    Ubuntu:  sudo apt install typst poppler-utils
#    (or: see https://typst.app/docs for other platforms)

# 4. Perplexity API key
cp .env.example .env
# Edit .env and paste your pplx-... key.

# 5. Fonts (one-time download)
./scripts/fetch-fonts.sh
```

## Daily use

```bash
./build.sh
```

That's it. Outputs land in `briefings/YYYY-MM/YYYY-MM-DD/briefing.pdf`.

### Flags

| Flag | Effect |
| --- | --- |
| `./build.sh` | Default. Fetches from Perplexity if today's `raw/` isn't complete, then renders. Re-running is safe; skips the API call once `raw/` is populated. |
| `./build.sh --no-fetch` | Skip the API. Re-render today from cached JSON. Use while iterating on Typst. |
| `./build.sh --force-fetch` | Force a fresh fetch even if today's `raw/` exists. Use if a run looks weak. |
| `./build.sh --date YYYY-MM-DD` | Re-render a past day from its cached `raw/`. Implies `--no-fetch`. |

## Folder layout

```
briefings/
  2026-04/
    2026-04-15/
      raw/              # exact Perplexity API responses (gitignored)
        p1.json p2.json p3.json p4.json
      staged/           # sanitized, sorted, filtered for Typst (gitignored)
        p1.json p2.json p3.json p4.json brief-meta.json
      briefing.pdf            # committed
      briefing-spillover.pdf  # committed (when overflow)
      run.log                 # per-call timing, tokens, cost (gitignored)
```

## Editing the prompts

Topic lists and wording live in `prompts/`:

- `prompts/p1.md` — Global Macro, Vietnam, Risk Watch
- `prompts/p2.md` — Philippine Core Ops & Finance
- `prompts/p3.md` — Philippine Real Estate & Tourism
- `prompts/p4.md` — Expos, Events, Export
- `prompts/_system_analyst.md` — shared voice/style for p1–p3
- `prompts/_system_events.md` — voice/style for p4

Mechanical rules ("last 7 days", "output valid JSON", "ranked by impact") are
**not** in these files — they're enforced by Perplexity API parameters and
JSON schemas in `schemas/`.

## Cost

Each run makes 4 `sonar-pro` calls. Typical cost: **$0.05–$0.12 per day**
(~$2–$4/month). See `run.log` for per-run actuals.

## Troubleshooting

- **`ERROR: PPLX_API_KEY not set`** — you haven't copied `.env.example` to `.env` or the file is missing the key.
- **Fetch fails with HTTP 429** — rate-limited. The script retries 3× with backoff; if it still fails, wait a minute and rerun.
- **Fetch fails with `validation failed`** — model returned malformed JSON 3 times. Check `run.log` for details; rerun with `--force-fetch`.
- **PDF looks wrong / stale** — run `./build.sh --force-fetch`.
- **Want to regenerate a past day's PDF** — `./build.sh --date 2026-04-10` (needs that day's `raw/` to still exist).

## Tests

```bash
pytest -v
```
