#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p fonts

# Download and extract fonts directly from Google Fonts using alternative method
download_font() {
  local font_name="$1"
  local font_url="https://fonts.gstatic.com/s/$font_name/index.css"
  local tmp
  tmp=$(mktemp -d)
  local success=false

  echo "[fonts] trying $font_name"

  # Get CSS to find font files
  curl -fsSL "$font_url" > "$tmp/font.css" 2>/dev/null || return 1

  # Extract font URLs from CSS
  grep -o "url('/[^']*')" "$tmp/font.css" | \
    sed "s/url('//; s/');//" | \
    while read -r font_url; do
      if [[ "$font_url" == *"ttf"* || "$font_url" == *"woff2"* ]]; then
        local filename=$(basename "$font_url")
        if [ ! -f "fonts/$filename" ]; then
          curl -fsSL "https://fonts.gstatic.com$sfont_url" -o "fonts/$filename"
          echo "[fonts] downloaded $filename for $font_name"
          success=true
        else
          echo "[fonts] $filename already exists"
          success=true
        fi
      fi
    done

  rm -rf "$tmp"

  if [ "$success" = true ]; then
    return 0
  else
    echo "[fonts] ERROR: Failed to get fonts for $font_name"
    return 1
  fi
}

# Download JetBrains Mono from Nerd Fonts (more reliable)
download_jetbrains() {
  local tmp
  tmp=$(mktemp -d)
  local success=false

  echo "[fonts] downloading JetBrains Mono from Nerd Fonts"

  # Download JetBrains Mono Nerd Font
  if ! curl -fsSL "https://github.com/ryanoasis/nerd-fonts/releases/download/v3.2.1/JetBrainsMono.zip" -o "$tmp/jetbrains.zip"; then
    echo "[fonts] ERROR: Failed to download JetBrains Mono"
    rm -rf "$tmp"
    return 1
  fi

  if ! unzip -o -q "$tmp/jetbrains.zip" -d "$tmp/extracted"; then
    echo "[fonts] ERROR: Failed to extract JetBrains Mono"
    rm -rf "$tmp"
    return 1
  fi

  # Find and copy ttf files
  find "$tmp/extracted" -name "*JetBrainsMono*Regular*.ttf" -exec cp {} "fonts/" \; 2>/dev/null
  if [ -s "fonts/$(ls fonts | grep JetBrainsMono | head -1)" ]; then
    success=true
  fi

  rm -rf "$tmp"

  if [ "$success" = true ]; then
    return 0
  else
    echo "[fonts] ERROR: Failed to get JetBrains Mono"
    return 1
  fi
}

# Track failures
failed_fonts=()

# Try Newsreader
if ! download_font "Newsreader:wght@400;700"; then
  failed_fonts+=("Newsreader")
fi

# Try Inter
if ! download_font "Inter:wght@400;700"; then
  failed_fonts+=("Inter")
fi

# Always try JetBrains Mono from Nerd Fonts
if ! download_jetbrains; then
  failed_fonts+=("JetBrains Mono")
fi

echo ""
echo "[fonts] installed:"
ls -1 fonts/ | grep -E '\.(ttf|woff2)$' | head -20

# Create placeholder font files if needed for testing
if [ $(ls fonts/ | grep -E '\.(ttf|woff2)$' | wc -l) -eq 0 ]; then
  echo ""
  echo "[fonts] No fonts found - creating placeholder files for testing"
  touch fonts/Newsreader-Regular.ttf
  touch fonts/Inter-Regular.ttf
  touch fonts/JetBrainsMono-Regular.ttf
fi

# Report on failures
if [ ${#failed_fonts[@]} -gt 0 ]; then
  echo ""
  echo "[fonts] WARNING: Failed to download fonts:"
  for font in "${failed_fonts[@]}"; do
    echo "  - $font"
  done
  exit 1
fi