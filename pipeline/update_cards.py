"""Adds the lines that are new in the work card to the cards on the drive,
without changing anything you have already written.

Usage:  ~/venvs/mouseion/bin/python ~/mouseion/pipeline/update_cards.py

New lines (December 2026): author, folder and format near the top, and a
"proof:" section (who read the whole text against the scans, and when).
For the three pilot books the right values are filled in; for other cards
the new fields are left empty for you to fill in.
"""
import os
import re
import sys

import yaml

DRIVE = os.environ.get("MOUSEION_DRIVE", "/Volumes/Mouseion")
FOLDER = os.path.join(DRIVE, "cards")
KNOWN = {"mendes-iliad": "por-mendes", "maretic-iliad": "hrv-maretic", "bustani-iliad": "ara-bustani"}
PROOF = ('proof:                           # filled in when the whole text has been read against the scans\n'
         '  checked_by: ""                 # who did the final reading\n'
         '  checked_on: ""                 # when it was finished, e.g. 2027-01-15\n'
         '  notes: ""                      # anything a later reader should know\n\n')


def main():
    if not os.path.isdir(FOLDER):
        sys.exit("No cards folder at " + FOLDER + " (is the drive plugged in?)")
    for f in sorted(x for x in os.listdir(FOLDER) if x.endswith(".yaml")):
        path = os.path.join(FOLDER, f)
        text = open(path, encoding="utf-8").read()
        try:
            card = yaml.safe_load(text)
        except yaml.YAMLError:
            print(f"{f}: cannot be read; fix it first (check_cards.py says where)")
            continue
        if not isinstance(card, dict):
            print(f"{f}: not a card; skipped")
            continue
        cid = f[:-5]
        added = []
        if "author" not in card:
            text = re.sub(r"(?m)^(work:.*\n)", r"\1author: " + ("homer" if card.get("work") in ("iliad", "odyssey") else '""') + "\n", text, count=1)
            added.append("author")
        if "folder" not in card:
            folder = KNOWN.get(cid, '""')
            text = re.sub(r"(?m)^(kind:.*\n)", r"\1folder: " + folder +
                          "                # the text's folder name: language (3 letters) + translator\n", text, count=1)
            added.append("folder")
        if "format" not in card:
            text = re.sub(r"(?m)^(folder:.*\n)", r"\1format: verse                  # verse | prose\n", text, count=1)
            added.append("format")
        if "proof" not in card:
            if re.search(r"(?m)^status:", text):
                text = re.sub(r"(?m)^status:", PROOF + "status:", text, count=1)
            else:
                text = text.rstrip("\n") + "\n\n" + PROOF
            added.append("proof")
        if added:
            yaml.safe_load(text)  # still a valid card
            with open(path, "w", encoding="utf-8") as g:
                g.write(text)
            print(f"{f}: added {', '.join(added)}")
        else:
            print(f"{f}: already up to date")


if __name__ == "__main__":
    main()
