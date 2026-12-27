# The library: master copies of every text

This folder holds the **master copy** of every digital text on Mouseion: the
version people read, correct and keep. The website's files
(`data/works/<work>/texts/<folder>/NN.json`) are made from it by
`tools/import_library.py` and can always be made again.

```
library/<first letter>/<author>/<work>/<folder>/
    card.yaml     who, which edition, rights, who checked it
    source.yaml   where the digital text came from, and fingerprints (SHA-256) of the files
    01.txt …      the text, one file per book
```

`author.yaml` and `work.yaml` one and two levels up name the author and the
work; their full records are in `data/`.

## Writing a text file

UTF-8, one file per book (`01.txt` is book 1). Copy the edition exactly: its
spelling, punctuation and accents.

**Verse.** One printed line per line; lines are numbered 1, 2, 3 … by
themselves. A blank line marks a gap in the printed text.

**Prose.** Paragraphs are separated by a blank line; the lines of a paragraph
are joined with a space. End a line with ` \` to keep a line break inside a paragraph.

**Markers**, each written exactly like this:

| Marker | Meaning |
|---|---|
| `[p. 12]` | printed page 12 starts here (own line before a line or paragraph, or inside a prose paragraph) |
| `[p. 12, vol. II, scan 38]` | … in volume II, on scan image 38 |
| `[=] text` | verse: a line the book prints but does not count, such as one the printer set twice. It is shown in its place without a number of its own |
| `[l. 462]` | verse: the next line is line 462 (where the edition skips numbers). Prose: the paragraph below corresponds to line 462 of the original |

Full details: `tools/textformat.py`. New books arrive here through
`pipeline/publish.sh`; corrections go into these files and then
`tools/import_library.py <folder> --note "what changed"` makes a new version.
