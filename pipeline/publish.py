"""Check a finished book and put it in the library.

Usage (on the Mac):
  ~/venvs/mouseion/bin/python ~/mouseion/pipeline/publish.py mendes-iliad --check   (check only)
  ~/venvs/mouseion/bin/python ~/mouseion/pipeline/publish.py mendes-iliad           (check, then copy)

It reads the work card  $DRIVE/cards/<id>.yaml
and the checked text    $DRIVE/texts/<id>/01.txt, 02.txt …
checks both, and if all is well copies the book into the library:
  $DRIVE/library/<letter>/<author>/<work>/<folder>/        (on the drive)
  ~/mouseion/library/<letter>/<author>/<work>/<folder>/    (your copy of the project, for GitHub)
with card.yaml (the card in the library's form), source.yaml (where it came
from, with fingerprints of the files) and the text files.

Then: commit and push with GitHub Desktop, and tell Claude.
Settings: MOUSEION_DRIVE (default /Volumes/Mouseion), MOUSEION_REPO (default ~/mouseion).
"""
import datetime
import hashlib
import os
import re
import shutil
import sys
import unicodedata

import yaml

DRIVE = os.environ.get("MOUSEION_DRIVE", "/Volumes/Mouseion")
REPO = os.path.expanduser(os.environ.get("MOUSEION_REPO", "~/mouseion"))
sys.path.insert(0, os.path.join(REPO, "tools"))
try:
    import textformat
except ImportError:
    sys.exit("Cannot find " + REPO + "/tools/textformat.py: is your copy of the project up to date? "
             "In GitHub Desktop press Fetch origin, then Pull origin.")

FOLDER_RE = re.compile(r"^[a-z]{3}-[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def get(d, dotted):
    for k in dotted.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    check_only = "--check" in sys.argv
    if len(args) != 1:
        sys.exit(__doc__)
    cid = args[0]
    if not os.path.isdir(DRIVE):
        sys.exit("Drive not found: " + DRIVE + " (plug it in, or set MOUSEION_DRIVE)")
    card_path = os.path.join(DRIVE, "cards", cid + ".yaml")
    text_dir = os.path.join(DRIVE, "texts", cid)
    problems, notes = [], []

    # ---------- the card ----------
    if not os.path.exists(card_path):
        sys.exit("No card at " + card_path)
    raw = open(card_path, encoding="utf-8").read()
    if "“" in raw or "”" in raw:
        sys.exit("The card has curly quotes “ ”: replace them with straight quotes \"")
    try:
        card = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        sys.exit("The card cannot be read" + (f" near line {mark.line + 1}" if mark else "") +
                 ": usually a missing space after a colon, or a wrong indent.")
    if not isinstance(card, dict):
        sys.exit("The card is not in the right form: every line must look like  name: value")

    needed = {
        "id": "the card's id", "work": "the work (e.g. iliad)", "author": "the author (e.g. homer)",
        "folder": "the text's folder name (e.g. por-mendes)", "kind": "original or translation",
        "language": "the language code (e.g. pt)", "format": "verse or prose", "title": "the title as printed",
        "published": "the year of this edition", "rights.pd_reason": "why it is public domain",
        "rights.checked_by": "who checked the rights", "rights.checked_on": "when the rights were checked",
        "proof.checked_by": "who read the whole text against the scans",
        "proof.checked_on": "when the proofreading was finished",
    }
    if card.get("kind") == "translation":
        needed.update({"translator": "the translator's name", "translator_died": "the year the translator died"})
    for key, what in needed.items():
        if get(card, key) in (None, ""):
            problems.append(f"card: '{key}' is empty ({what})")
    if card.get("id") and card["id"] != cid:
        problems.append(f"card: the id inside ({card['id']}) is not the file name ({cid})")
    if card.get("folder") and not FOLDER_RE.match(str(card["folder"])):
        problems.append(f"card: folder '{card['folder']}' should be 3 letters for the language, a dash, then the name, "
                        "in small letters without spaces (like por-mendes)")
    for key in ("work", "author"):
        if card.get(key) and not SLUG_RE.match(str(card[key])):
            problems.append(f"card: '{key}' should be in small letters without spaces (like {'iliad' if key == 'work' else 'homer'})")
    if card.get("format") not in (None, "", "verse", "prose"):
        problems.append("card: format must be verse or prose")
    if not (get(card, "sources.scans") or get(card, "sources.digital_text")):
        problems.append("card: 'sources.scans' is empty (the address of the scans the text was made from)")

    # ---------- the text ----------
    files = []
    if not os.path.isdir(text_dir):
        problems.append("no checked text: put the book files in " + text_dir + " (01.txt, 02.txt …)")
    else:
        files = sorted(f for f in os.listdir(text_dir) if f.endswith(".txt") and not f.startswith("."))
        odd = [f for f in files if not re.fullmatch(r"\d\d\.txt", f)]
        if odd:
            problems.append("text: these files are not named 01.txt, 02.txt …: " + ", ".join(odd))
        nums = [int(f[:2]) for f in files if f not in odd]
        if nums and nums != list(range(1, len(nums) + 1)):
            missing = sorted(set(range(1, max(nums) + 1)) - set(nums))
            problems.append("text: books missing: " + ", ".join("%02d.txt" % n for n in missing))
        files = [f for f in files if f not in odd]
    texts = {}
    total = marks = 0
    for f in files:
        path = os.path.join(text_dir, f)
        data = open(path, "rb").read()
        try:
            txt = data.decode("utf-8")
        except UnicodeDecodeError as e:
            line = data[:e.start].count(b"\n") + 1
            problems.append(f"{f}: line {line} is not in UTF-8 (save the file as UTF-8 in your text editor)")
            continue
        if not txt.strip():
            problems.append(f"{f}: the file is empty")
            continue
        if unicodedata.normalize("NFC", txt) != txt:
            txt = unicodedata.normalize("NFC", txt)
            notes.append(f"{f}: some accented letters were stored in two parts; they are joined in the copy (NFC)")
        for i, row in enumerate(txt.split("\n"), 1):
            s = row.strip()
            if "\t" in row:
                problems.append(f"{f}: line {i} contains a tab; use spaces")
            if re.match(r"^\[\s*[pl]\b", s, re.I) and not (textformat.MARK_P.fullmatch(s) or textformat.LINE_L.match(s)):
                problems.append(f"{f}: line {i} looks like a marker but is not written exactly like [p. 12] or [l. 462]: {s}")
            if len(problems) > 40:
                break
        parsed = textformat.from_text(txt, card.get("format") or "verse")
        items = parsed.get("lines") or parsed.get("passages") or []
        total += len(items)
        marks += len(parsed.get("pages", [])) + sum(len(p.get("pages", [])) for p in parsed.get("passages", []))
        texts[f] = txt

    print(f"Card: {card_path}")
    print(f"Text: {len(files)} book file(s), {total} {'lines' if card.get('format') != 'prose' else 'paragraphs'}, {marks} page marks")
    for n in notes:
        print("  note: " + n)
    if problems:
        print(f"\n{len(problems)} thing(s) to fix before publishing:")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    if card.get("trial"):
        print("\nThis is the practice text (trial: true).")
    print("\nEverything is in order.")
    if check_only:
        print("Nothing was copied (--check). Run the same command without --check to publish.")
        return

    # ---------- into the library ----------
    a, w, folder = card["author"], card["work"], card["folder"]
    record = card.get("record") or folder.split("-", 1)[1].replace("-", "")
    scans = get(card, "sources.scans") or ""
    lib_card = {
        "folder": folder, "work": w, "author": a, "kind": card["kind"], "record": record,
        "language": card["language"], "script": card.get("script", ""), "format": card["format"],
        "align": "book" if card["kind"] == "translation" else None,
        "title": card["title"],
        ("translators" if card["kind"] == "translation" else "editors"):
            [{"name": card.get("translator") or card.get("editor", ""), "died": card.get("translator_died") or card.get("editor_died")}],
        "published": str(card["published"]),
        "edition": card.get("edition", "") or "",
        "place_publisher": card.get("place_publisher", "") or "",
        "rights": card.get("rights", {}),
        "digitised_by": "Mouseion",
        "scans": scans,
        "checked_by": get(card, "proof.checked_by"),
        "checked_on": str(get(card, "proof.checked_on")),
        "workshop_card": cid,
        "status": "ready",
    }
    if card.get("trial"):
        lib_card["trial"] = True
    lib_card = {k: v for k, v in lib_card.items() if v is not None}
    ia = re.search(r"archive\.org/details/([^/?#]+)", scans)
    inbox = os.path.join(DRIVE, "inbox", ia.group(1)) if ia else None
    downloads = {}
    if inbox and os.path.isdir(inbox):
        print("Taking fingerprints of the downloaded scans (this can take a minute for big files)…")
        for f in sorted(os.listdir(inbox)):
            p = os.path.join(inbox, f)
            if os.path.isfile(p) and not f.startswith("."):
                downloads[f] = sha256(p)

    for base in (os.path.join(DRIVE, "library"), os.path.join(REPO, "library")):
        if not os.path.isdir(os.path.dirname(base)):
            print("  skipped (folder not found): " + base)
            continue
        dest = os.path.join(base, a[0], a, w, folder)
        os.makedirs(dest, exist_ok=True)
        for old in os.listdir(dest):
            if re.fullmatch(r"\d\d\.txt", old) and old not in texts:
                os.remove(os.path.join(dest, old))
        for f, txt in texts.items():
            with open(os.path.join(dest, f), "w", encoding="utf-8") as g:
                g.write(txt)
        with open(os.path.join(dest, "card.yaml"), "w", encoding="utf-8") as g:
            g.write("# Card for this text in the library (made from the work card " + cid + ".yaml).\n")
            yaml.safe_dump(lib_card, g, allow_unicode=True, sort_keys=False, width=1000)
        source = {
            "source": "Mouseion, from scans",
            "scans": scans,
            "scan_terms": get(card, "sources.scan_terms") or "",
            "scan_quality": get(card, "sources.scan_quality") or "",
            "ocr": card.get("ocr", {}),
            "downloads": downloads,
            "files": {f: sha256(os.path.join(dest, f)) for f in sorted(texts)},
        }
        with open(os.path.join(dest, "source.yaml"), "w", encoding="utf-8") as g:
            g.write("# Where this digital text came from. Fingerprints (SHA-256) show whether a file\n"
                    "# has changed: 'downloads' are the scans as received, 'files' the master copy.\n")
            yaml.safe_dump(source, g, allow_unicode=True, sort_keys=False, width=1000)
        print("  copied to " + dest)

    if raw.rstrip().splitlines()[-1].lstrip().startswith("- "):
        with open(card_path, "a", encoding="utf-8") as g:
            g.write(f'  - "{datetime.date.today().isoformat()} copied to the library ({folder})"\n')
    print("\nNext: open GitHub Desktop. Under Changes you will see the new files in library/.")
    print(f"Write a summary like  Add {card['title']} ({folder})  then press Commit, then Push origin.")
    print("Then tell Claude that the book is on GitHub.")


if __name__ == "__main__":
    main()
