#!/bin/bash
# OCR of a folder of pages with Tesseract (tessdata_best models), 3 pages at a time.
# Usage: bash pipeline/ocr_tesseract.sh WORK_ID LANGS [PSM] [FIRST-LAST]
#   LANGS  Tesseract language codes joined with +, e.g. por, hrv, ara, grc+ell, deu_latf
#   PSM    page layout mode: 4 = one column of lines of different sizes (good for verse) [default]
#                            6 = one uniform block of text
#                            1 = automatic (use for two-column pages)
#   FIRST-LAST  only these pages, e.g. 20-30 (to test settings on a sample first)
# Output: $DRIVE/ocr/WORK_ID/tesseract/0001.txt … and 0001.hocr (text with positions)
set -e
W="$1"; L="$2"; PSM="${3:-4}"; RANGE="$4"
[ -z "$L" ] && { echo "Usage: ocr_tesseract.sh WORK_ID LANGS [PSM] [FIRST-LAST]"; exit 1; }
D="${MOUSEION_DRIVE:-/Volumes/Mouseion}"
IN="$D/pages/$W"; OUT="$D/ocr/$W/tesseract"; mkdir -p "$OUT"
TD="$(brew --prefix)/share/tessdata/best"
[ -f "$TD/${L%%+*}.traineddata" ] || TD="$(brew --prefix)/share/tessdata"
FILES=$(ls "$IN"/*.png | sort)
if [ -n "$RANGE" ]; then
  A=${RANGE%-*}; B=${RANGE#*-}
  FILES=$(for f in $FILES; do n=$((10#$(basename "$f" .png))); if [ $n -ge $A ] && [ $n -le $B ]; then echo "$f"; fi; done)
fi
[ -z "$FILES" ] && { echo "No page images for this range in $IN"; exit 1; }
ERR="$D/logs/tesseract-$W.err"; : > "$ERR"
for f in $FILES; do rm -f "$OUT/$(basename "$f" .png).txt"; done   # no old results left to mislead
START=$(date +%s)
export OMP_THREAD_LIMIT=1   # one processor per page; otherwise the 3 pages slow each other down
# The outputs are switched on with settings (-c), not with the "txt" and "hocr" files of
# Tesseract's configs folder: those are missing next to the models in best/.
echo "$FILES" | parallel --will-cite -j 3 \
  "tesseract {} $OUT/{/.} --tessdata-dir $TD -l $L --psm $PSM -c preserve_interword_spaces=1 -c tessedit_create_txt=1 -c tessedit_create_hocr=1 2>>$ERR && echo '  page {/.} read'" || true
N=$(echo "$FILES" | wc -l | tr -d ' ')
S=$(( $(date +%s) - START ))
MISSING=$(for f in $FILES; do b=$(basename "$f" .png); [ -s "$OUT/$b.txt" ] || echo -n "$b "; done)
if [ -n "$MISSING" ]; then
  echo
  echo "PROBLEM: no text for these pages: $MISSING"
  echo "What Tesseract said (first lines of $ERR):"
  { grep -v "Estimating resolution" "$ERR" || true; } | sort | uniq -c | head -8
  echo "(A blank page has no text either. Otherwise send these lines to Claude.)"
fi
echo "$(date '+%F %T') tesseract $W $L psm$PSM: $N pages in ${S}s" | tee -a "$D/logs/ocr.log"
