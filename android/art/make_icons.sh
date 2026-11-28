#!/usr/bin/env bash
# Make the phone app images from logo.svg (the project logo) (needs rsvg-convert and ImageMagick).
#   bash art/make_icons.sh [output folder]      (default: src/assets)
# logo.png: white mark, transparent (the app tints it with the theme colour)
# icon.png: the launcher icon, white mark on the indigo accent
set -e
cd "$(dirname "$0")"
SVG=../../logo.svg
OUT="${1:-../src/assets}"
mkdir -p "$OUT"
TMP="$(mktemp -d)"
sed "s/currentColor/#ffffff/g" "$SVG" > "$TMP/white.svg"
rsvg-convert -w 512 -h 512 "$TMP/white.svg" -o "$OUT/logo.png"
# launcher icon: the mark at 60% so round / squircle icon masks never cut it
rsvg-convert -w 620 -h 620 "$TMP/white.svg" -o "$TMP/mark.png"
magick -size 1024x1024 xc:'#4F5BD5' "$TMP/mark.png" -gravity center -geometry +0+10 \
       -composite "$OUT/icon.png"
rm -rf "$TMP"
echo "made $OUT/logo.png and $OUT/icon.png"
