# Works, texts and permanent links

Each work has a folder: `work.json` (the record: editions, translations, rights
data), `i18n.json` (its descriptions in other languages) and `texts/`, with one
folder per digital text and one file per book (`01.json`, `02.json` …).

## Addresses that never break

A passage address names the work, the text's folder, the book and the lines
(or the printed page): `/iliad/ita-monti/1/7-10`, `/iliad/fra-leconte/1/p5`.
These rules keep every such address working for good:

1. **A work id and a text folder never change their name.** If one ever must,
   the old folder name goes into the text's `formerNames` list in `work.json`,
   and old links still open the text.
2. **Line and page numbers come from the printed edition,** not from Mouseion,
   so corrections to the digital text do not move them.
3. **Corrections make a new version; old versions stay readable.**

## Versions

Each text's record lists its versions, the last one being the current text:

```json
"versions": [
  { "v": 1, "date": "2026-11-21", "note": "First published on Mouseion." },
  { "v": 2, "date": "2027-02-03", "note": "Corrected 12 misprints.", "books": [3, 5] }
]
```

- `/iliad/ita-monti/1/7-10` always shows the current version.
- `/iliad/ita-monti/1/7-10?v=1` shows version 1 exactly as it was, with a note
  that a newer version exists. Its files are kept in `texts/ita-monti/v1/`.
- Citations with the Mouseion link, notes and downloads name the version they
  were made from, so what they quote can always be found again.

The master copy of every text is in `library/` (see `library/README.md`); the
files here are made from it. To publish a correction, correct the master copy,
then run

    python3 tools/import_library.py library/<letter>/<author>/<work>/<folder> --note "What changed"

and commit. The tool keeps the previous website files in `v<n>/` and records the
new version with today's date and the books that changed. (`tools/new_version.js`
does the same for website files edited directly; prefer the master copy.)
