#!/bin/bash
# Copies the recognised text of a work into your copy of the project, so that it can go to GitHub
# and Claude can compare, clean and structure it. The page images stay on the drive.
# Usage: bash ~/mouseion/pipeline/send_ocr.sh WORK_ID      e.g. mendes-iliad
set -e
W="$1"
[ -z "$W" ] && { echo "Usage: send_ocr.sh WORK_ID"; exit 1; }
D="${MOUSEION_DRIVE:-/Volumes/Mouseion}"
R="${MOUSEION_REPO:-$HOME/mouseion}"
[ -d "$D/ocr/$W" ] || { echo "Nothing recognised yet for $W: no folder $D/ocr/$W"; exit 1; }
for E in "$D/ocr/$W"/*/; do
  E=$(basename "$E"); TO="$R/workshop/$W/ocr/$E"; mkdir -p "$TO"
  find "$D/ocr/$W/$E" -maxdepth 1 \( -name "[0-9]*.txt" -o -name "[0-9]*.json" \) -exec cp {} "$TO/" \;
  echo "  $E: $(ls "$TO"/*.txt 2>/dev/null | wc -l | tr -d ' ') pages"
done
echo "Copied to $R/workshop/$W/ocr"
echo "Next: in GitHub Desktop write the summary  OCR of $W , then Commit and Push origin."
