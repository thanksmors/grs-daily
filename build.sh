#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Use venv python if available (so httpx/dotenv/jsonschema are importable).
if [[ -x "./venv/bin/python3" ]]; then
  PY="./venv/bin/python3"
else
  PY="python3"
fi

NO_FETCH=0
FORCE_FETCH=0
DATE_OVERRIDE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-fetch) NO_FETCH=1; shift ;;
    --force-fetch) FORCE_FETCH=1; shift ;;
    --date) DATE_OVERRIDE="$2"; shift 2 ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--no-fetch] [--force-fetch] [--date YYYY-MM-DD]

  (default)       Fetch today from Perplexity (if raw/ not complete) and render.
  --no-fetch      Skip the API call. Re-render today from cached raw/. Fails if raw/ missing.
  --force-fetch   Overwrite today's raw/ before rendering.
  --date DATE     Re-render a past day from its cached raw/. Implies --no-fetch.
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

# Parse/stage
"$PY" parse-briefing.py --date "$TODAY"

# Typst reads `assets/` by convention; symlink it to today's staged dir.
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
  # No spillover today; remove any stale spillover PDF from a previous run
  rm -f "${DAY_DIR}/briefing-spillover.pdf"
  echo "No spillover today (all items fit)"
fi
