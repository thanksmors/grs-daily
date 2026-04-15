#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p fonts

fetch_zip() {
  local url="$1"
  local tmp
  tmp=$(mktemp -d)
  echo "[fonts] fetching $url"
  curl -fsSL "$url" -o "$tmp/font.zip"
  unzip -o -q "$tmp/font.zip" -d "$tmp/extracted"
  find "$tmp/extracted" -type f \( -name '*.ttf' -o -name '*.otf' \) \
    -exec cp {} "fonts/" \;
  rm -rf "$tmp"
}

# Newsreader (serif body + headlines) — variable font from Google Fonts GitHub
echo "[fonts] downloading Newsreader"
tmp=$(mktemp -d)
curl -fsSL "https://raw.githubusercontent.com/google/fonts/main/ofl/newsreader/Newsreader%5Bopsz%2Cwght%5D.ttf" -o "fonts/Newsreader.ttf"
curl -fsSL "https://raw.githubusercontent.com/google/fonts/main/ofl/newsreader/Newsreader-Italic%5Bopsz%2Cwght%5D.ttf" -o "fonts/Newsreader-Italic.ttf"
rm -rf "$tmp"

# Inter Display (sans labels — substitute for Helvetica Neue)
fetch_zip "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip" "Inter"

# JetBrains Mono (source labels, dates, links)
fetch_zip "https://github.com/ryanoasis/nerd-fonts/releases/download/v3.2.1/JetBrainsMono.zip" "JetBrainsMono"

# Poppins (serif display — all 18 static weights + italics)
echo "[fonts] downloading Poppins (all weights)"
POPPINS_BASE="https://raw.githubusercontent.com/google/fonts/main/ofl/poppins"
for name in \
  Poppins-Thin.ttf \
  Poppins-ThinItalic.ttf \
  Poppins-ExtraLight.ttf \
  Poppins-ExtraLightItalic.ttf \
  Poppins-Light.ttf \
  Poppins-LightItalic.ttf \
  Poppins-Regular.ttf \
  Poppins-Italic.ttf \
  Poppins-Medium.ttf \
  Poppins-MediumItalic.ttf \
  Poppins-SemiBold.ttf \
  Poppins-SemiBoldItalic.ttf \
  Poppins-Bold.ttf \
  Poppins-BoldItalic.ttf \
  Poppins-ExtraBold.ttf \
  Poppins-ExtraBoldItalic.ttf \
  Poppins-Black.ttf \
  Poppins-BlackItalic.ttf
do
  curl -fsSL "${POPPINS_BASE}/${name}" -o "fonts/${name}"
done

echo "[fonts] installed:"
ls -1 fonts/ | grep -E '\.(ttf|otf)$' | head -20
