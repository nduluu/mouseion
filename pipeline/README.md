# Mouseion text pipeline (laptop)

Small scripts for collecting public-domain texts on a Mac (Apple Silicon, 8 GB RAM is enough).
The step-by-step guides are `docs/mouseion-pipeline-guide.pdf` (scans to text) and
`docs/mouseion-library-guide.pdf` (from a checked text to the website, with GitHub Desktop and a trial run).

## The first rule: as printed

The text shows what stands on the page, misprints included (see `library/README.md`).
OCR settings, scripts and comparisons with other texts may only help to find out what
is printed; they never improve it. Wherever a rule would change a reading, the checking
page asks a person.

| Script | What it does |
|---|---|
| `setup_mac.sh` | Installs the tools with Homebrew and creates two Python environments. Run once. |
| `make_dirs.sh` | Creates the folder layout on the external drive. |
| `fetch_ia.sh` | Downloads the page images (or PDF) of an Internet Archive item into the inbox. |
| `pages.sh` | Turns the downloaded JP2 images or a PDF into numbered PNG pages. |
| `ocr_tesseract.sh` | OCR of a folder of pages with Tesseract, 3 pages at a time. |
| `ocr_vision.py` | OCR of a folder of pages with Apple's built-in text recognition (macOS only). |
| `send_ocr.sh` | Copies the recognised text (not the images) into `~/mouseion/workshop/`, so it can go to GitHub and Claude can compare and structure it. |
| `../tools/merge_ocr.py` | (Claude runs this.) Makes one text out of the two readings and writes `workshop/<work>/check.html`, a page that shows every doubtful place in the scan. |
| `check.py` | Opens that checking page with the scans from the drive and saves every answer. |
| `cer.py` | Measures the error rate of an OCR text against a page you corrected by hand. |
| `charset.py` | Lists every character in a text with its count, to catch wrong scripts and stray symbols. |
| `night.sh` | Runs the queued jobs overnight while keeping the Mac awake. |
| `workcard.yaml` | Template: one card per work, recording sources, rights and progress. |
| `cards/` | Ready-made cards for the three pilot books (copy them to the drive). |
| `check_cards.py` | Checks that every card on the drive can be read, and lists the fields still empty. |
| `publish.sh` | Checks a finished book (card and text) and copies it into the library, on the drive and in `~/mouseion/library/` for GitHub. `--check` only checks. |
| `update_cards.py` | Adds new card lines (author, folder, format, proof) to the cards on the drive, keeping what you wrote. |
| `trial/` | A practice card and text for the trial run in `docs/mouseion-library-guide.pdf`. |

Everything writes to the external drive (default `/Volumes/Mouseion`; change it with `export MOUSEION_DRIVE=/Volumes/YourDrive`).

When a text you digitised goes into the website, its record gets `"source": "Mouseion"` and
`"sourceUrl"` pointing to the scans it was made from. The site then credits it as
"digitised by Mouseion" (with a link to the scans), in the reader, in citations and in downloads.
Mouseion's own texts are released with no rights reserved (CC0).
