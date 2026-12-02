"""One-time step: give every text already on the website its place in the library.

For each digital text in data/works/*/work.json it writes
library/<letter>/<author>/<work>/<folder>/ with the master copy (01.txt …),
card.yaml and source.yaml, plus author.yaml and work.yaml one level up.
From then on the master copy is the text people correct, and the website
files are made from it with tools/import_library.py.

Usage: python3 tools/export_library.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textformat  # noqa: E402
from library import ROOT, lib_dir, sha256, dump_yaml, licence_of, book_files  # noqa: E402

TOOL = {"Perseus": "tools/import_perseus.py", "Wikisource": "tools/import_wikisource.py",
        "Deutsches Textarchiv": "tools/import_dta.py"}
SCRIPT = {"grc": "Grek", "ru": "Cyrl"}


def main():
    for work_id in sorted(os.listdir(os.path.join(ROOT, "data", "works"))):
        wpath = os.path.join(ROOT, "data", "works", work_id, "work.json")
        if not os.path.exists(wpath):
            continue
        work = json.load(open(wpath, encoding="utf-8"))
        author = work["classification"]["authors"][0]
        author_rec = json.load(open(os.path.join(ROOT, "data", "authors", author + ".json"), encoding="utf-8"))
        adir = os.path.dirname(lib_dir(author, work_id, "x"))
        os.makedirs(os.path.dirname(adir), exist_ok=True)
        dump_yaml({"id": author, "names": {k: author_rec["names"][k] for k in ("en", "grc") if k in author_rec["names"]},
                   "record": "data/authors/" + author + ".json"},
                  os.path.join(os.path.dirname(adir), "author.yaml"),
                  "# The author. Names in every language are in the record named below.")
        os.makedirs(adir, exist_ok=True)
        dump_yaml({"id": work_id, "titles": {k: work["titles"][k] for k in ("en", work["originalLanguage"]) if k in work["titles"]},
                   "original_language": work["originalLanguage"], "record": "data/works/" + work_id + "/work.json"},
                  os.path.join(adir, "work.yaml"),
                  "# The work. Its editions and translations are listed in the record named below.")

        entries = [("original", e) for e in work["nodes"] if e.get("text")] + \
                  [("translation", e) for e in work["translations"] if e.get("text")]
        for kind, e in entries:
            t = e["text"]
            folder = t["path"].split("/")[-1]
            out = lib_dir(author, work_id, folder)
            os.makedirs(out, exist_ok=True)
            src_dir = os.path.join(ROOT, "data", "works", work_id, t["path"])
            for f in sorted(os.listdir(src_dir)):
                if f.endswith(".json") and f[:2].isdigit():
                    data = json.load(open(os.path.join(src_dir, f), encoding="utf-8"))
                    with open(os.path.join(out, f[:2] + ".txt"), "w", encoding="utf-8") as g:
                        g.write(textformat.to_text(data))
            lang = e.get("lang") or work["originalLanguage"]
            people = [{"name": c["name"], "died": c.get("died")} for c in e.get("creators", [])]
            card = {
                "folder": folder,
                "work": work_id,
                "author": author,
                "kind": kind,
                "record": e["id"],
                "language": lang,
                "script": SCRIPT.get(lang, "Latn"),
                "format": t.get("format", "verse"),
                # How a translation lines up with the original: lines (paired line by line),
                # passages (paragraphs that name the original's line) or book (book by book).
                **({"align": t["align"]} if t.get("align") else {}),
                "title": e.get("title", ""),
                ("editors" if kind == "original" else "translators"): people,
                "published": e.get("published") or e.get("date", ""),
                "edition": e.get("edition", ""),
                "place_publisher": e.get("publisher", ""),
                "rights": {"pd_reason": "creators died " + ", ".join(str(p["died"]) for p in people) +
                           "; checked by Mouseion's per-country rules"},
                "digitised_by": t.get("source", ""),
                "checked_by": "the source project (" + t.get("source", "").split(",")[0] + ")",
                "status": "published",
            }
            dump_yaml(card, os.path.join(out, "card.yaml"),
                      "# Card for this text in the library. The master copy is 01.txt … next to it.")
            source = t.get("source", "")
            dump_yaml({
                "source": source,
                "url": t.get("sourceUrl", ""),
                "licence": licence_of(source),
                "retrieved": (t.get("versions") or [{}])[0].get("date", ""),
                "converted_with": next((v for k, v in TOOL.items() if source.startswith(k)), ""),
                "files": {f: sha256(os.path.join(out, f)) for f in book_files(out)},
            }, os.path.join(out, "source.yaml"),
                "# Where this digital text came from. 'files' are fingerprints (SHA-256) of the master copy:\n"
                "# if a file changes, its fingerprint changes too.")
            print("library:", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
