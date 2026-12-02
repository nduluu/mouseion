#!/bin/bash
# Creates the folder layout on the external drive.
# Usage: bash pipeline/make_dirs.sh
set -e
D="${MOUSEION_DRIVE:-/Volumes/Mouseion}"
if [ ! -d "$D" ]; then echo "Drive not found: $D (plug it in, or set MOUSEION_DRIVE)"; exit 1; fi
mkdir -p "$D"/{inbox,pages,ocr,proof,texts,cards,queue,logs,archive,library}
cat <<EOF
Ready in $D (folders that already exist are left as they are):
  inbox/    downloads exactly as received (never edited)
  pages/    one PNG per page, per work   (pages/<work-id>/0001.png …)
  ocr/      raw OCR output, per engine   (ocr/<work-id>/tesseract/, ocr/<work-id>/vision/ …)
  proof/    pages you corrected by hand  (the reference for measuring errors)
  texts/    the checked text of each work: texts/<work-id>/01.txt, 02.txt … (the master copy)
  cards/    one work card per work       (copy pipeline/workcard.yaml)
  queue/    jobs for the night run       (one .sh file per job)
  logs/     what ran, when, and what went wrong
  archive/  finished jobs and old queue files
  library/  finished books, as on GitHub: library/<letter>/<author>/<work>/<folder>/
            (filled by pipeline/publish.sh; do not edit by hand)
EOF
