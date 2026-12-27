"""The master copy format: one plain-text file per book, and its conversion
to and from the website's book files (data/works/<work>/texts/<folder>/NN.json).

The master copy is what people read, correct and keep (library/…/NN.txt).
The website files are made from it and can always be made again.

Format (UTF-8, one file per book: 01.txt is book 1)

  Verse
    One printed line per line. Lines are numbered 1, 2, 3 … by themselves.
    A blank line marks a gap in the printed text (a new paragraph).
    [l. 462]                 on its own line: the next line is line 462
                             (where the edition skips numbers)
    [=] text                 a line the book prints but does not count (one the printer
                             set twice, say). It is shown without a number of its own,
                             after the line before it; at the top of a page, before the
                             line that follows.
    [p. 12]                  on its own line: printed page 12 starts with the next line
    [p. 12, vol. II, scan 38]  … in volume II, shown on scan image 38

  Prose
    Paragraphs are separated by a blank line. The lines of a paragraph are
    joined with a space; end a line with \\ to keep a line break inside it.
    [l. 22]                  on its own line before a paragraph: the paragraph
                             corresponds to line 22 of the original
    [p. 12] (with vol./scan as above) on its own line before a paragraph, or
                             inside a paragraph exactly where the page starts
"""
import re

MARK_P = re.compile(r"\[p\. ((?:\[[^\]]*\]|[^,\]])+)(?:, vol\. ([^,\]]+))?(?:, scan (\d+))?\]")
UNCOUNTED = "[=] "
LINE_L = re.compile(r"^\[l\. (\d+)\]$")


def page_mark(label, scan=None, vol=None):
    s = "[p. " + str(label)
    if vol:
        s += ", vol. " + str(vol)
    if scan is not None:
        s += ", scan " + str(scan)
    return s + "]"


def _page(m):
    label, vol, scan = m.group(1), m.group(2), m.group(3)
    return label, (int(scan) if scan else None), vol


# ---------- website file → master text ----------

def to_text(data):
    out = []
    if "lines" in data:
        pages = {}
        for pg in data.get("pages", []):
            pages.setdefault(pg[0], []).append(pg)
        breaks = set(data.get("breaks", []))
        expect = 1
        for i, (n, text) in enumerate(data["lines"]):
            # Each break and page mark is used once, even where a number repeats.
            if n in breaks and i > 0:
                out.append("")
            breaks.discard(n)
            here = pages.pop(n, [])
            for pg in here:
                out.append(page_mark(pg[1], pg[2] if len(pg) > 2 else None, pg[3] if len(pg) > 3 else None))
            if n != expect:
                out.append("[l. %d]" % n)
            # Lines the book does not count sit in the same row (see _verse).
            parts = text.split("\n")
            counted = len(parts) - 1 if here else 0
            out += [x if k == counted else UNCOUNTED + x for k, x in enumerate(parts)]
            expect = n + 1
    else:
        for i, p in enumerate(data["passages"]):
            if i:
                out.append("")
            if p.get("from") is not None:
                out.append("[l. %d]" % p["from"])
            text = p["text"]
            marks = sorted(p.get("pages", []), key=lambda x: x[0])
            lead = [m for m in marks if m[0] == 0]
            for m in lead:
                out.append(page_mark(m[1], m[2] if len(m) > 2 else None, m[3] if len(m) > 3 else None))
            pieces, last = [], 0
            for m in marks:
                if m[0] == 0:
                    continue
                pieces.append(text[last:m[0]])
                pieces.append(page_mark(m[1], m[2] if len(m) > 2 else None, m[3] if len(m) > 3 else None))
                last = m[0]
            pieces.append(text[last:])
            body = "".join(pieces)
            # A line break kept inside a paragraph is written as "\" at the line's end.
            out.append(" \\\n".join(body.split("\n")) if "\n" in body else body)
    return "\n".join(out) + "\n"


# ---------- master text → website file ----------

def from_text(txt, fmt):
    lines = txt.replace("\r\n", "\n").replace("﻿", "").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return _verse(lines) if fmt == "verse" else _prose(lines)


def _verse(rows):
    out, pages, breaks = [], [], []
    n, gap, pending_pages, lead = 1, False, [], []
    for row in rows:
        if row.strip() == "":
            gap = True
            continue
        m = LINE_L.match(row)
        if m:
            n = int(m.group(1))
            continue
        pm = MARK_P.fullmatch(row.strip())
        if pm:
            pending_pages.append(_page(pm))
            continue
        if row.startswith(UNCOUNTED):
            if pending_pages or not out:
                lead.append(row[len(UNCOUNTED):])
            else:
                out[-1][1] += "\n" + row[len(UNCOUNTED):]
            continue
        if gap and out:
            breaks.append(n)
        gap = False
        for label, scan, vol in pending_pages:
            pages.append([n, label] + ([scan] if scan is not None or vol else []) + ([vol] if vol else []))
        pending_pages = []
        out.append([n, "\n".join(lead + [row])])
        lead = []
        n += 1
    data = {"lines": out}
    if breaks:
        data["breaks"] = [out[0][0]] + breaks
    if pages:
        data["pages"] = pages
    return data


def _prose(rows):
    paras, cur = [], None
    for row in rows + [""]:
        if row.strip() == "":
            if cur and cur["rows"]:
                paras.append(cur)
            cur = None
            continue
        if cur is None:
            cur = {"from": None, "lead": [], "rows": []}
        m = LINE_L.match(row)
        if m and not cur["rows"]:
            cur["from"] = int(m.group(1))
            continue
        pm = MARK_P.fullmatch(row.strip())
        if pm and not cur["rows"]:
            cur["lead"].append(_page(pm))
            continue
        cur["rows"].append(row)
    passages = []
    for p in paras:
        body = ""
        for i, r in enumerate(p["rows"]):
            if i:
                prev = p["rows"][i - 1]
                body = body[:-2] + "\n" if prev.endswith(" \\") else body + " "
            body += r
        if p["rows"][-1].endswith(" \\"):
            body = body[:-2]
        marks = [[0, l] + ([s] if s is not None or v else []) + ([v] if v else []) for l, s, v in p["lead"]]
        text, pos = "", 0
        for m in MARK_P.finditer(body):
            text += body[pos:m.start()]
            label, scan, vol = _page(m)
            marks.append([len(text), label] + ([scan] if scan is not None or vol else []) + ([vol] if vol else []))
            pos = m.end()
        text += body[pos:]
        q = {"from": p["from"], "text": text}
        if marks:
            q["pages"] = marks
        passages.append(q)
    return {"passages": passages}
