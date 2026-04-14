#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Ensure fonts are downloaded (no-op if already present)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null | grep -v .gitkeep)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Stage the four daily JSON inputs into assets/
python3 parse-briefing.py

# Render the main briefing PDF
typst compile typst-template.typ briefing.pdf --font-path fonts

PAGES=$(pdfinfo briefing.pdf 2>/dev/null | awk '/^Pages:/{print $2}')
echo "Done: briefing.pdf (${PAGES:-?} pages)"

# Render the spillover PDF (overflow items that didn't fit)
if typst compile typst-spillover.typ briefing-spillover.pdf --font-path fonts 2>/dev/null; then
  SPILL_PAGES=$(pdfinfo briefing-spillover.pdf 2>/dev/null | awk '/^Pages:/{print $2}')
  echo "Done: briefing-spillover.pdf (${SPILL_PAGES:-?} pages)"
else
  echo "No spillover today (all items fit)"
fi
