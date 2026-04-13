#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p fonts

fetch_zip() {
  local url="$1"
  local subdir="$2"
  local tmp
  tmp=$(mktemp -d)
  echo "[fonts] fetching $url"
  curl -fsSL "$url" -o "$tmp/font.zip"
  unzip -o -q "$tmp/font.zip" -d "$tmp/extracted"
  find "$tmp/extracted" -type f \( -name '*.ttf' -o -name '*.otf' \) \
    -exec cp {} "fonts/" \;
  rm -rf "$tmp"
}

# Newsreader (serif body + headlines)
fetch_zip "https://fonts.google.com/download?family=Newsreader" "Newsreader"

# Inter Display (sans labels — substitute for Helvetica Neue)
fetch_zip "https://fonts.google.com/download?family=Inter" "Inter"

# JetBrains Mono (source labels, dates, links)
fetch_zip "https://fonts.google.com/download?family=JetBrains+Mono" "JetBrainsMono"

echo "[fonts] installed:"
ls -1 fonts/ | grep -E '\.(ttf|otf)$' | head -20