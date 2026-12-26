"""OCR of a folder of pages with Apple's built-in text recognition (Vision framework), macOS only.

Usage:
  ~/venvs/mouseion/bin/python pipeline/ocr_vision.py WORK_ID LANG [FIRST-LAST]
  ~/venvs/mouseion/bin/python pipeline/ocr_vision.py --languages     # what this Mac can read

LANG is a locale from the --languages list, such as pt-BR, ar-SA, ru-RU, it-IT, zh-Hans, ja-JP.
Output: $DRIVE/ocr/WORK_ID/vision/0001.txt …, one line of text per recognised line,
top to bottom. A line the system recognised in several pieces is put together again.
0001.json beside it keeps the pieces with their places on the page (for finding indents,
page numbers and notes later).

Apple's recogniser is fast and good on clean modern print, but it knows only the languages
the current macOS offers (18 on the project MacBook Air in November 2026: no Croatian,
no Greek) and no historical forms: no polytonic Greek, no Fraktur, no pre-1918 Russian letters. Check the output with cer.py before trusting it.
"""
import json
import os
import sys
import time


def group_lines(res, rtl=False):
    """Joins the pieces of one printed line. res: [(text, confidence, (x, y, w, h))], y from the
    bottom of the page. Two pieces belong together when one begins to the right of where the
    other ends and they stand at the same height (within half a line, as pages are curved)."""
    items = [{"text": r[0], "conf": r[1], "x": r[2][0], "w": r[2][2], "h": r[2][3], "c": r[2][1] + r[2][3] / 2} for r in res]
    lines = []
    for it in sorted(items, key=lambda i: i["x"]):
        best = None
        for ln in lines:
            end = ln[-1]
            if it["x"] < end["x"] + end["w"] - 0.02:
                continue
            gap = abs(it["c"] - end["c"])
            if gap < 0.5 * min(it["h"], end["h"]) and (best is None or gap < best[0]):
                best = (gap, ln)
        if best:
            best[1].append(it)
        else:
            lines.append([it])
    lines.sort(key=lambda ln: -sum(i["c"] for i in ln) / len(ln))
    return [ln[::-1] if rtl else ln for ln in lines]


def drive():
    return os.environ.get("MOUSEION_DRIVE", "/Volumes/Mouseion")


def list_languages():
    import Vision  # from pyobjc, installed with ocrmac
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(0)  # accurate
    langs, err = req.supportedRecognitionLanguagesAndReturnError_(None)
    print("\n".join(sorted(langs)))


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--languages":
        return list_languages()
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    from ocrmac import ocrmac

    work, lang = sys.argv[1], sys.argv[2]
    first, last = 1, 10 ** 6
    if len(sys.argv) > 3:
        first, last = (int(x) for x in sys.argv[3].split("-"))
    src = os.path.join(drive(), "pages", work)
    out = os.path.join(drive(), "ocr", work, "vision")
    os.makedirs(out, exist_ok=True)
    pages = sorted(f for f in os.listdir(src) if f.endswith(".png") and first <= int(f[:-4]) <= last)
    t0 = time.time()
    for i, f in enumerate(pages, 1):
        res = ocrmac.OCR(os.path.join(src, f), recognition_level="accurate",
                         language_preference=[lang]).recognize()
        lines = group_lines(res, rtl=lang[:2] in ("ar", "he", "fa", "ur"))
        with open(os.path.join(out, f[:-4] + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(" ".join(i["text"] for i in ln) for ln in lines) + "\n")
        with open(os.path.join(out, f[:-4] + ".json"), "w", encoding="utf-8") as fh:
            json.dump([[{k: round(v, 4) if isinstance(v, float) else v for k, v in i.items()} for i in ln] for ln in lines], fh, ensure_ascii=False)
        print(f"\r{i}/{len(pages)}", end="", flush=True)
    secs = round(time.time() - t0)
    msg = f"{time.strftime('%F %T')} vision {work} {lang}: {len(pages)} pages in {secs}s"
    print("\n" + msg)
    with open(os.path.join(drive(), "logs", "ocr.log"), "a") as fh:
        fh.write(msg + "\n")


if __name__ == "__main__":
    main()
