#!/usr/bin/env bash
# Make the Android app (APK). Run from the android folder:  bash build_apk.sh
# Add --only-notes for an app that you give to others: only RouSanGPT's own notes, no slides or books.
# Add --no-books to leave the textbooks out of the app (slides and homework only).
set -e
cd "$(dirname "$0")"
python copy_tools.py
python build_materials.py "$@"      # stops here if the materials cannot be packed
test -s src/course_materials.db
flet build apk -v
echo
echo "Done! Your APK is in: $(pwd)/build/apk/"
