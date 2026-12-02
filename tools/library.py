"""Shared helpers for the library: where a text lives, and reading/writing cards.

library/<first letter>/<author>/<work>/<folder>/
    card.yaml     who, which edition, rights, who checked it
    source.yaml   where the digital text came from, and file fingerprints
    01.txt …      the master copy, one file per book (format: tools/textformat.py)
"""
import hashlib
import json
import os
import re

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "library")
FOLDER_RE = re.compile(r"^[a-z]{3}-[a-z0-9]+(-[a-z0-9]+)*$")


def lib_dir(author, work, folder, base=LIB):
    return os.path.join(base, author[0], author, work, folder)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def book_files(folder):
    return sorted(f for f in os.listdir(folder) if re.fullmatch(r"\d\d\.txt", f))


def dump_yaml(data, path, header=""):
    with open(path, "w", encoding="utf-8") as f:
        if header:
            f.write(header.rstrip() + "\n")
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=1000)


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_work(work):
    path = os.path.join(ROOT, "data", "works", work, "work.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f), path


def save_work(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def licence_of(source):
    m = re.search(r"\((CC[^)]*|Public domain)\)\s*$", source or "")
    return m.group(1) if m else ""
