"""Put a text from the library onto the website.

  python3 tools/import_library.py library/h/homer/iliad/por-mendes            (first time)
  python3 tools/import_library.py library/h/homer/iliad/ita-monti --note "Corrected 3 misprints."
  python3 tools/import_library.py library/h/homer/iliad/ita-monti --check     (report only)
  python3 tools/import_library.py --all --check                                (every text)

It reads card.yaml and the master copy (01.txt …), makes the website's book
files (data/works/<work>/texts/<folder>/NN.json) and adds or updates the
text's record in work.json.

  - A new text becomes version 1.
  - A changed text becomes a new version: the previous website files are kept
    in texts/<folder>/v<n>/ (so links to that version keep working) and --note
    says what changed. Only the books that changed are listed.
  - An unchanged text is left alone.

The fingerprints in source.yaml are brought up to date. A card marked
"trial: true" (the practice text) can only be checked, never published.
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textformat  # noqa: E402
from library import ROOT, LIB, load_yaml, dump_yaml, load_work, save_work, sha256, book_files, FOLDER_RE  # noqa: E402

TODAY = datetime.date.today().isoformat()


def write_book(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def year_of(s):
    m = re.search(r"\d{3,4}", str(s))
    return int(m.group(0)) if m else None


def make_books(folder, card, work):
    fmt = card.get("format", "verse")
    books = {}
    for f in book_files(folder):
        n = int(f[:2])
        with open(os.path.join(folder, f), encoding="utf-8") as g:
            data = {"book": n, **textformat.from_text(g.read(), fmt)}
        if (fmt == "verse" and card.get("kind") == "translation" and card.get("align") == "lines"
                and data.get("lines")):
            # A verse translation paired line by line with the original: note
            # where its line count differs, as the reader warns about it.
            orig = next((e for e in work["nodes"] if e.get("text") and e.get("lang") == work["originalLanguage"]), None)
            op = orig and os.path.join(ROOT, "data", "works", work["id"], orig["text"]["path"], "%02d.json" % n)
            if op and os.path.exists(op):
                last = json.load(open(op, encoding="utf-8"))["lines"][-1][0]
                if data["lines"][-1][0] != last:
                    data["lineCounts"] = {"translation": data["lines"][-1][0], "original": last}
        books[n] = data
    return books


def find_record(work, rid):
    for e in work["nodes"] + work["translations"]:
        if e.get("id") == rid:
            return e
    return None


def new_record(card):
    people = card.get("translators") or card.get("editors") or []
    rec = {
        "id": card["record"],
        "lang": card["language"],
        "title": card.get("title", ""),
        "date": str(card.get("published", "")),
        "year": year_of(card.get("published")),
        "creators": [{"name": p["name"], "died": p.get("died")} for p in people],
    }
    for k, key in (("edition", "edition"), ("place_publisher", "publisher")):
        if card.get(k):
            rec[key] = card[k]
    return rec


def text_info(card, existing):
    t = dict(existing or {})
    t["path"] = "texts/" + card["folder"]
    t["format"] = card.get("format", "verse")
    if card.get("kind") == "translation" and (card.get("align") or "align" not in t):
        t["align"] = card.get("align") or "book"
    if card.get("digitised_by") == "Mouseion":
        # Mouseion's own text: credited to Mouseion, linking to its scans.
        t["source"] = "Mouseion"
        if card.get("scans"):
            t["sourceUrl"] = card["scans"]
    else:
        t["source"] = t.get("source") or card.get("digitised_by", "")
        if card.get("source_url"):
            t["sourceUrl"] = card["source_url"]
    if card.get("pages_edition") or card.get("pages_scan"):
        t["pages"] = {k: v for k, v in (("edition", card.get("pages_edition")), ("scan", card.get("pages_scan"))) if v}
    return t


def import_one(folder, note, check):
    folder = os.path.abspath(folder)
    card = load_yaml(os.path.join(folder, "card.yaml"))
    name = os.path.relpath(folder, ROOT)
    for k in ("folder", "work", "author", "kind", "record", "language", "format"):
        if not card.get(k):
            sys.exit(f"{name}: card.yaml has no '{k}'")
    if card["folder"] != os.path.basename(folder) or not FOLDER_RE.match(card["folder"]):
        sys.exit(f"{name}: the card's folder '{card['folder']}' must match the folder name (like por-mendes)")
    if card.get("trial") and not check:
        sys.exit(f"{name}: this is the practice text (trial: true); it can only be checked: add --check")
    work, wpath = load_work(card["work"])
    books = make_books(folder, card, work)
    if not books:
        sys.exit(f"{name}: no book files (01.txt …)")

    out = os.path.join(ROOT, "data", "works", card["work"], "texts", card["folder"])
    old = {}
    if os.path.isdir(out):
        for f in glob.glob(os.path.join(out, "[0-9][0-9].json")):
            old[int(os.path.basename(f)[:2])] = json.load(open(f, encoding="utf-8"))
    changed = sorted(n for n in set(books) | set(old) if books.get(n) != old.get(n))
    rec = find_record(work, card["record"])
    lines = sum(len(b.get("lines") or b.get("passages")) for b in books.values())

    if not old:
        action = f"new text: {len(books)} books, {lines} lines or paragraphs"
    elif changed:
        action = f"changed: books {', '.join(map(str, changed))}"
    else:
        action = "no change"
    print(f"{name}: {action}" + ("" if rec else f"; new record '{card['record']}' in {card['work']}/work.json"))
    if check or (old and not changed):
        return False
    if old and not note:
        sys.exit("A changed text needs --note \"what changed\" (it is shown to readers with the new version).")
    if rec and rec.get("text") and rec["text"].get("path") != "texts/" + card["folder"]:
        sys.exit(f"The record '{card['record']}' already has another text ({rec['text']['path']}): "
                 "give this one its own 'record' name in card.yaml.")
    if not rec and card["kind"] != "translation":
        sys.exit("A new original-language edition also needs a place in the textual history: ask Claude to add it.")

    if not rec:
        rec = new_record(card)
        work["translations"].append(rec)
    text = text_info(card, rec.get("text"))
    versions = text.get("versions") or []
    if old:
        cur = versions[-1]["v"] if versions else 1
        keep = os.path.join(out, "v%d" % cur)
        if os.path.exists(keep):
            sys.exit(f"{os.path.relpath(keep, ROOT)} already exists")
        os.makedirs(keep)
        for f in glob.glob(os.path.join(out, "[0-9][0-9].json")):
            shutil.copy2(f, keep)
            os.remove(f)
        versions = versions or [{"v": 1, "date": "unknown", "note": "First published on Mouseion."}]
        versions.append({"v": cur + 1, "date": TODAY, "note": note, "books": changed})
    else:
        os.makedirs(out, exist_ok=True)
        versions = [{"v": 1, "date": TODAY, "note": note or "First published on Mouseion."}]
    for n, data in books.items():
        write_book(os.path.join(out, "%02d.json" % n), data)
    text["versions"] = versions
    rec["text"] = text
    save_work(work, wpath)

    src = os.path.join(folder, "source.yaml")
    meta = load_yaml(src) if os.path.exists(src) else {}
    meta["files"] = {f: sha256(os.path.join(folder, f)) for f in book_files(folder)}
    dump_yaml(meta, src, "# Where this digital text came from. 'files' are fingerprints (SHA-256) of the master copy:\n"
                         "# if a file changes, its fingerprint changes too.")
    if card.get("status") != "published":
        card["status"] = "published"
        dump_yaml(card, os.path.join(folder, "card.yaml"), "# Card for this text in the library. The master copy is 01.txt … next to it.")
    print(f"  written: {os.path.relpath(out, ROOT)} (version {versions[-1]['v']})")
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--all", action="store_true", help="every text in library/")
    ap.add_argument("--note", default="", help="what changed (for a new version)")
    ap.add_argument("--check", action="store_true", help="report only, write nothing")
    a = ap.parse_args()
    folders = a.folders
    if a.all:
        folders = sorted(os.path.dirname(p) for p in glob.glob(os.path.join(LIB, "*", "*", "*", "*", "card.yaml")))
    if not folders:
        ap.print_help()
        return
    wrote = [import_one(f, a.note, a.check) for f in folders]
    if any(wrote):
        subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "build_catalog.py")], check=False)


if __name__ == "__main__":
    main()
