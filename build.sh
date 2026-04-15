#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Use venv python if available (so httpx/dotenv/jsonschema/google-genai are importable).
if [[ -x "./venv/bin/python3" ]]; then
  PY="./venv/bin/python3"
else
  PY="python3"
fi

NO_FETCH=0
FORCE_FETCH=0
NO_REWRITE=0
SEND_EMAIL=0
DATE_OVERRIDE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-fetch) NO_FETCH=1; shift ;;
    --force-fetch) FORCE_FETCH=1; shift ;;
    --no-rewrite) NO_REWRITE=1; shift ;;
    --send-email) SEND_EMAIL=1; shift ;;
    --date) DATE_OVERRIDE="$2"; shift 2 ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--no-fetch] [--force-fetch] [--no-rewrite] [--send-email] [--date YYYY-MM-DD]

  (default)       Fetch today from Perplexity (if raw/ not complete), filter, rewrite, render.
  --no-fetch      Skip the API call. Re-render today from cached raw/.
  --force-fetch   Overwrite today's raw/ before filter/rewrite/render.
  --no-rewrite    Skip Gemini rewrite; staged/ uses original summaries.
  --send-email    Send the rendered briefing PDF to recipients.txt via Gmail.
  --date DATE     Re-run a past day from its cached raw/. Implies --no-fetch.
EOF
      exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$DATE_OVERRIDE" ]]; then
  NO_FETCH=1
  TODAY="$DATE_OVERRIDE"
else
  TODAY=$(TZ=Asia/Manila date +%F)
fi

MONTH="${TODAY:0:7}"
DAY_DIR="briefings/${MONTH}/${TODAY}"

# Ensure fonts are downloaded (no-op if already present)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null | grep -v .gitkeep)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Fetch step
if [[ "$NO_FETCH" -eq 1 ]]; then
  if [[ ! -d "${DAY_DIR}/raw" ]] || [[ -z "$(ls -A "${DAY_DIR}/raw" 2>/dev/null)" ]]; then
    echo "ERROR: --no-fetch but ${DAY_DIR}/raw is empty. Run without --no-fetch first." >&2
    exit 3
  fi
  echo "[build] skipping fetch (--no-fetch)"
else
  FETCH_ARGS=(--date "$TODAY")
  if [[ "$FORCE_FETCH" -eq 1 ]]; then FETCH_ARGS+=(--force-fetch); fi
  "$PY" fetch-briefings.py "${FETCH_ARGS[@]}"
fi

# Filter step — always runs (idempotent; overwrites filtered/)
"$PY" filter-briefings.py --date "$TODAY"

# Parse + (optional) rewrite — always runs
PARSE_ARGS=(--date "$TODAY")
if [[ "$NO_REWRITE" -eq 1 ]]; then PARSE_ARGS+=(--no-rewrite); fi
"$PY" parse-briefing.py "${PARSE_ARGS[@]}"

# Typst reads `assets/` by convention; symlink to today's staged dir.
rm -f assets
ln -s "${DAY_DIR}/staged" assets

# Render main PDF
typst compile typst-template.typ "${DAY_DIR}/briefing.pdf" --font-path fonts
PAGES=$(pdfinfo "${DAY_DIR}/briefing.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
echo "Done: ${DAY_DIR}/briefing.pdf (${PAGES:-?} pages)"

# Render spillover PDF (only if overflow)
if typst compile typst-spillover.typ "${DAY_DIR}/briefing-spillover.pdf" --font-path fonts 2>/dev/null; then
  SPILL_PAGES=$(pdfinfo "${DAY_DIR}/briefing-spillover.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
  echo "Done: ${DAY_DIR}/briefing-spillover.pdf (${SPILL_PAGES:-?} pages)"
else
  rm -f "${DAY_DIR}/briefing-spillover.pdf"
  echo "No spillover today (all items fit)"
fi

# Note: --send-email attaches only the main briefing PDF, not the spillover.

# Email step (opt-in) — failure is non-fatal; PDF is already rendered
if [[ "$SEND_EMAIL" -eq 1 ]]; then
  "$PY" send-briefing.py --date "$TODAY" --pdf "${DAY_DIR}/briefing.pdf" \
    || echo "[build] WARNING: email delivery failed (PDF is at ${DAY_DIR}/briefing.pdf)" >&2
fi
