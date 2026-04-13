#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Ensure fonts are downloaded (no-op if cached)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Parse perplexity.md -> perplexity-brief.qmd
python3 parse-briefing.py

# Generate cartoon + quote + brief-meta.json
python3 generate-assets.py

SRC="perplexity-brief.qmd"
WORK="_build-brief.qmd"

cp "$SRC" "$WORK"

while true; do
  quarto render "$WORK" 2>&1

  WORK_PDF="${WORK%.qmd}.pdf"
  PAGES=$(pdfinfo "$WORK_PDF" 2>/dev/null | awk '/^Pages:/{print $2}')

  if [ "${PAGES:-0}" -le 1 ]; then
    mv "$WORK_PDF" "perplexity-brief.pdf"
    rm -f "$WORK"
    echo "Done: perplexity-brief.pdf (${PAGES} page)"
    break
  fi

  echo "PDF is ${PAGES} pages, removing last card..."

  python3 -c "
import re, sys

with open('$WORK') as f:
    content = f.read()

cards = list(re.finditer(r':::\{\.card\}.*?:::', content, re.DOTALL))
if not cards:
    print('No more cards to remove', file=sys.stderr)
    sys.exit(1)

last = cards[-1]
content = content[:last.start()].rstrip() + '\n' + content[last.end():].lstrip()

with open('$WORK', 'w') as f:
    f.write(content)

print(f'Removed card {len(cards)} of {len(cards)}, {len(cards)-1} cards remain', file=sys.stderr)
"
done
