"""Make one text out of two OCR readings of a verse book, helped by a typed text.

  python3 tools/merge_ocr.py mendes-iliad

Reads workshop/<id>/merge.yaml and workshop/<id>/ocr/{tesseract,vision}/NNNN.txt and
writes workshop/<id>/text/01.txt … (the library's format, with [p. N] marks) and
workshop/<id>/doubts.tsv, the places a person has to look up in the scan.

How it decides, verse by verse:
  1. Running heads, page numbers and pages of notes are left out.
  2. Every verse of the reference (a text of the same translation, here in modern
     spelling) is looked up in both readings, in order. This finds missing verses,
     verses too many, and notes mixed in.
  3. Where both readings agree on a word, that is the word. Where they differ, the
     reference and the words both readings agree on elsewhere in the book decide.
     The reference is never copied into the text: it only helps to choose between
     what the two programs read on the page.
"""
import collections
import difflib
import json
import os
import re
import sys
import unicodedata

import numpy as np
import yaml
from rapidfuzz import fuzz, process

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def fold(s):
    """Old and modern spelling of a word look alike: Achilles, Aquiles → akiles."""
    s = "".join(c for c in strip(s.lower()) if c.isalpha() or c == " ")
    for a, b in (("ph", "f"), ("th", "t"), ("chr", "cr"), ("ch", "k"), ("qu", "k"), ("sce", "ce"), ("sci", "ci"), ("y", "i"), ("h", ""),
                 ("mpt", "nt"), ("pt", "t"), ("ct", "t"), ("cç", "ç"), ("gm", "m"), ("mn", "n"), ("z", "s"), ("k", "c")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", re.sub(r"\s+", " ", s)).strip()


def tidy(s):
    s = re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip()
    s = re.sub(r"\s+([;:?!,.»)])", r"\1", s)
    s = re.sub(r"([«(])\s+", r"\1", s)
    return s


def read_page(folder, n):
    p = os.path.join(folder, "%04d.txt" % n)
    if not os.path.exists(p):
        return []
    return [x for x in (tidy(l) for l in open(p, encoding="utf-8")) if x]


def align(ref, got):
    """Pairs of (reference line, read line) in order: the best path, gaps allowed."""
    R, G = [fold(x) for x in ref], [fold(x) for x in got]
    S = process.cdist(R, G, scorer=fuzz.ratio, workers=-1).astype(float) / 100 - 0.52
    n, m = S.shape
    D = np.zeros((n + 1, m + 1))
    for i in range(1, n + 1):
        best = np.maximum(D[i - 1, 1:], D[i - 1, :-1] + S[i - 1])
        D[i, 1:] = np.maximum.accumulate(np.maximum(best, 0))
    out, i, j = {}, n, m
    while i and j:
        if D[i, j] == D[i, j - 1]:
            j -= 1
        elif D[i, j] == D[i - 1, j]:
            i -= 1
        else:
            out[i - 1] = j - 1
            i -= 1
            j -= 1
    return out


def distance(a, b):
    from rapidfuzz.distance import Levenshtein
    return Levenshtein.distance(a, b)


def load(wid):
    base = os.path.join(ROOT, "workshop", wid)
    cfg = yaml.safe_load(open(os.path.join(base, "merge.yaml"), encoding="utf-8"))
    ref = {}
    for f in sorted(os.listdir(os.path.join(ROOT, cfg["reference"]))):
        if re.fullmatch(r"\d\d\.txt", f):
            rows = open(os.path.join(ROOT, cfg["reference"], f), encoding="utf-8").read().split("\n")
            ref[int(f[:2])] = [r for r in rows if r.strip() and not re.match(r"^\[[pl]\. ", r)]
    head = re.compile(cfg["running_head"])
    read = {}
    for e in ("tesseract", "vision"):
        rows = []
        for p in range(cfg["first_image"], cfg["last_image"] + 1):
            if p in cfg["notes_images"]:
                continue
            L = read_page(os.path.join(base, "ocr", e), p)
            k = 0
            while k < min(3, len(L)) and (head.search(L[k]) or len(fold(L[k])) < 5):
                k += 1
            rows += [(p, x, k + n) for n, x in enumerate(L[k:])]
        read[e] = rows
    return base, cfg, ref, read


def books(ref, rows, spare=60):
    """Splits the rows by book: aligns the whole poem in overlapping stretches."""
    text = [r[1] for r in rows]
    pos, res = 0, {}
    for b, lines in ref.items():
        win = text[pos:pos + int(len(lines) * 1.15) + spare]
        a = align(lines, win)
        res[b] = {i: pos + j for i, j in a.items()}
        pos = max(res[b].values()) + 1 if a else pos
    return res


WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*'?|\d+|\S")


def tokens(s):
    s = s.replace("--", "-").replace("”", "»").replace("“", "«").replace('"', "»")
    T = WORD.findall(s)
    # A zero standing alone is the letter o; dust read as signs is left out.
    T = [("O" if i == 0 else "o") if w == "0" else w for i, w in enumerate(T)]
    return [w for w in T if isword(w) or w in ";:?!,.»«()-—"]


def isword(t):
    return any(c.isalpha() for c in t)


def main(wid, proof=True):
    base, cfg, ref, read = load(wid)
    third = os.path.join(base, "ocr", "archive.txt")
    if os.path.exists(third):
        read["archive"] = [(0, x, 0) for x in (tidy(l) for l in open(third, encoding="utf-8")) if x][cfg.get("archive_first_line", 0):]
    A = {e: books(ref, rows, 60 if e != "archive" else 260) for e, rows in read.items()}
    line = lambda e, b, i: read[e][A[e][b][i]] if i in A[e][b] else (0, "", 0)

    # Words on which the two good readings agree, over the whole book.
    lex, bare = collections.Counter(), collections.defaultdict(collections.Counter)
    for b in ref:
        for i in range(len(ref[b])):
            t, v = tokens(line("tesseract", b, i)[1]), tokens(line("vision", b, i)[1])
            for q in difflib.SequenceMatcher(None, t, v, autojunk=False).get_matching_blocks():
                for w in t[q.a:q.a + q.size]:
                    if isword(w):
                        lex[w.lower()] += 1
                        bare[strip(w.lower())][w.lower()] += 1

    doubts, stats, misread3 = [], collections.Counter(), []
    cfg["misread3"] = misread3

    def near(w, R, at):
        """How well word w fits the typed text around its place (0-1), and that word."""
        best = (0, "")
        for k in range(max(0, at - 3), min(len(R), at + 4)):
            if isword(R[k]):
                best = max(best, (fuzz.ratio(fold(w), fold(R[k])) / 100 - abs(k - at) * 0.01, R[k]))
        return best

    def score(seg, R, at, a3):
        """Points for one reading of a place."""
        sc = 0.0
        for k, w in enumerate(seg):
            if not isword(w):
                sc += (0.3 if w in R[max(0, at + k - 2):at + k + 3] else -0.2) + (0.15 if w in a3 else 0)
                if w not in ";:?!,.»«()-—":
                    sc -= 1
                continue
            fit, word = near(w, R, at + k)
            sc += 5 * (fit - 0.8) + min(lex[w.lower()], 5) * 0.12 + (0.6 if w in a3 else 0)
            forms = bare[strip(w.lower())]
            if sum(forms.values()) >= 3:
                sc += 0.8 * forms[w.lower()] / sum(forms.values()) - 0.4
            if strip(w.lower()) == strip(word.lower()):   # same letters: does the accent agree?
                sc += 0.4 if w.lower() == word.lower() else 0
            if re.search(r"[a-zà-ÿ][A-ZÀ-Þ]", w):         # feZ
                sc -= 1
            if word and w[0].isupper() != word[0].isupper():
                sc -= 0.3
        return sc

    # What a person decided in front of the scan always wins (saved by the checking page).
    look_at = set()
    if os.path.exists(os.path.join(base, "look_at.txt")):
        with open(os.path.join(base, "look_at.txt"), encoding="utf-8") as fh:
            look_at = {x.strip() for x in fh if x.strip() and not x.startswith("#")}
    cfg["look_at"] = look_at
    answers = {}
    for f in sorted(os.listdir(base)):
        if re.match(re.escape(wid) + r"-answers.*\.json$", f):
            for k, a in json.load(open(os.path.join(base, f), encoding="utf-8")).items():
                if k not in answers or a.get("t", 0) >= answers[k].get("t", 0):
                    answers[k] = a

    if not proof:                   # the text as it was before the final test
        answers = {k: a for k, a in answers.items() if not a.get("proof")}
    if proof:
        for k, a in list(answers.items()):
            for v, x in a.get("rows", {}).items():
                answers[v] = {"text": x, "t": a["t"], "proof": True}

    text = {}
    for b in ref:
        out, page = [], None
        for i, r in enumerate(ref[b]):
            (pt, lt, _), (pv, lv, _) = line("tesseract", b, i), line("vision", b, i)
            p = pt or pv
            if p and p != page:
                out.append("[p. %d]" % (p - cfg["page_offset"]))
                page = p
            T, V, R = tokens(lt), tokens(lv), tokens(r)
            a3 = tokens(line("archive", b, i)[1]) if "archive" in A else []
            if T and not V:
                V, a3 = a3, []       # the second program missed the verse: ask the third
            if not T or not V:
                stats["one reading only"] += 1
                doubts.append((3, b, i + 1, p, lt or lv, "", r, "only one program read this verse"))
                out.append(lt or lv)
                continue
            res = []
            for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, T, V, autojunk=False).get_opcodes():
                if op == "equal":
                    for k in range(a1, a2):
                        w = T[k]
                        if isword(w):
                            fit, word = near(w, R, k)
                            seen = lex[w.lower()]
                            if seen <= 3 and lex[word.lower()] >= 5 and w.lower() != word.lower() and strip(w.lower()) != strip(word.lower()) \
                                    and len(w) > 1 and abs(len(w) - len(word)) <= 1 and distance(w.lower(), word.lower()) == 1:
                                # Both read an odd word (qne), and the expected one stands elsewhere in this book.
                                # Only if the third reading saw it here too is it taken; an old spelling
                                # (fatiga, deuzes) must never be modernised silently.
                                saw = [x for x in a3 if x.lower() == word.lower()]
                                if saw and w.lower() != saw[0].lower():
                                    doubts.append((5, b, i + 1, p, w, saw[0], r, "two programs against one"))
                                if saw:
                                    stats["both misread, third reading right"] += 1
                                    w = saw[0]
                                else:
                                    stats["both agree, looks odd"] += 1
                                    doubts.append((1, b, i + 1, p, w, w, r, "all read this; misread, or the spelling of 1874?"))
                            elif fit < 0.55 and len(w) > 2 and seen <= 4 and not any(fold(w) in fold(x) for x in R if len(w) > 3):
                                stats["both agree, typed text differs"] += 1
                                doubts.append((1, b, i + 1, p, w, w, r, "both read the same, the typed text has another word"))
                        res.append(w)
                    continue
                if a2 - a1 == b2 - b1 and a2 - a1 > 1:      # word by word
                    pairs = [(T[a1 + k:a1 + k + 1], V[b1 + k:b1 + k + 1], a1 + k) for k in range(a2 - a1)]
                else:
                    pairs = [(T[a1:a2], V[b1:b2], a1)]
                for x, y, at in pairs:
                    n = len([w for w in x + y if isword(w)])
                    sx, sy = score(x, R, at, a3), score(y, R, at, a3)
                    pick, top = (x, sx) if sx >= sy else (y, sy)
                    if len(x) == len(y) == 1 and isword(x[0]) and isword(y[0]):   # what did the third program read?
                        for w in a3:
                            if isword(w) and fuzz.ratio(fold(w), fold(x[0])) > 65 and w not in (x[0], y[0]) and not set(w) & set("àòèù"):
                                sw = score([w], R, at, a3)
                                if sw > top + 0.5 and near(w, R, at)[0] > near(pick[0], R, at)[0]:
                                    pick, top = [w], sw
                                    stats["taken from the third reading"] += 1
                    stats["word" if n else "punctuation"] += 1
                    letters = lambda seg: fold("".join(w for w in seg if isword(w)))
                    known = bool([w for w in pick if isword(w)]) and all(lex[w.lower()] >= 2 or w in a3 or near(w, R, at)[0] > 0.97 for w in pick if isword(w))
                    if n and strip("".join(w for w in x if isword(w))) == strip("".join(w for w in y if isword(w))):
                        if abs(sx - sy) < 0.2:
                            stats["accent only, close"] += 1
                    elif n and (abs(sx - sy) < 0.35 or not known) and not (not letters(pick) and len(letters(x + y)) < 3):
                        stats["word, close call"] += 1
                        doubts.append((2, b, i + 1, p, " ".join(x), " ".join(y), r, "took: " + (" ".join(pick) or "nothing")))
                    res += pick
            s = " ".join(res)
            s = re.sub(r"\s+([;:?!,.»)])", r"\1", s)
            s = re.sub(r"([«(])\s+", r"\1", s)
            # Nothing is changed by a rule without a person looking at the page (library/README.md).
            key = "%d.%d" % (b, i + 1)
            ask = lambda w, o, why, b=b, i=i, p=p, r=r: doubts.append((7, b, i + 1, p, w, o, r, why))
            F = [fold(w) for w in R if isword(w)]
            W = tokens(s)
            for k in range(len(W) - 1):          # a word torn in two: linh gem
                x, y = W[k], W[k + 1]
                if isword(x) and isword(y) and {x.lower(), y.lower()} & look_at and fold(x + y) in F:
                    s = re.sub(r"(?<!\w)%s %s(?!\w)" % (re.escape(x), re.escape(y)), x + y, s, count=1)
                    stats["torn words joined"] += 1
                    ask(x + " " + y, x + y, "one word or two?")
            for x in W:                          # two words stuck together: murosdos
                for f, g in zip(F, F[1:]) if x.lower() in look_at else ():
                    cut = [c for c in range(1, len(x)) if fold(x[:c]) == f and fold(x[c:]) == g]
                    if cut:
                        s = s.replace(x, x[:cut[0]] + " " + x[cut[0]:], 1)
                        stats["stuck words parted"] += 1
                        ask(x, x[:cut[0]] + " " + x[cut[0]:], "one word or two?")
                        break
            for w in dict.fromkeys(tokens(s)):
                if w.lower() in look_at and w.lower() in (x.lower() for x in a3) :
                    stats["odd, but all three programs read it"] += 1
                    misread3.append((b, i + 1, w, r))
                elif w.lower() in look_at:
                    doubts.append((5, b, i + 1, p, w, w, r, "both read this, but it looks wrong"))
            grave = [w for w in dict.fromkeys(V) if isword(w) and re.search("[àÀ]", w)]
            for w in grave:
                ask(w, re.sub("à", "á", w).replace("À", "Á"), "Vision read a grave accent here")
            if key in [str(x) for x in cfg.get("look_again", [])]:
                ask(lt, lv, "changed by a rule, not yet seen by a person")
            if cfg.get("accent_on_a") == "vision":
                # The book prints both á and à. Tesseract often sees à where á stands; Vision's
                # reading was right in 113 of 114 places looked up, so it decides. The capital is A'.
                s = re.sub(r"[àá]*à[àáã]*", "á", s)
                s = re.sub(r"\b[ÀÁ](s?)(?!\w|')", (lambda m: "A" + m.group(1) + "'") if re.search(r"\bÀs?\b", r) else r"A\1", s)
                for w in grave:
                    s = re.sub(r"(?<!\w)%s(?!\w)" % re.escape(w.replace("à", "á")), w, s, count=1)
            # Leftovers where the two readings gave a different sign for the same speck of ink.
            s = re.sub(r"^[.,;:»\s]+(?=\w)", "", s)
            def one_sign(m, r=r):
                a = m.group(0)
                if a in ("...", "....") or len(set(a)) == 1:
                    return a if len(a) > 2 else a[0]
                ask(a[0], a[-1], "the programs read different signs")
                return next((c for c in a if c in r[-3:]), a[0])
            s = re.sub(r"[.,;:]{2,}", one_sign, s)
            key = "%d.%d" % (b, i + 1)
            if answers.get(key, {}).get("text"):
                s = answers[key]["text"]
                stats["decided by a person"] += 1
            fixed = {str(k): v for k, v in cfg.get("corrections", {}).items()}.get(key)
            if fixed:
                s = fixed["text"]
            extra = lambda where: ["[=] " + u["text"] for u in cfg.get("uncounted", []) if u.get(where) == [b, i + 1]]
            out += extra("before") + [s] + extra("after")
        text[b] = out
    accents(ref, text, answers, lambda e, b, i: line(e, b, i)[1] if e in A else "", doubts, stats,
            [str(x) for x in cfg.get("accents_fine", [])])
    return base, cfg, ref, read, A, text, doubts, stats, answers


def accents(ref, text, answers, line, doubts, stats, fine=()):
    """Words with another accent or cedilla than everywhere else in the book (nao, Gracas):
    the usual form if one of the two good readings saw it there, otherwise a question."""
    forms = collections.defaultdict(collections.Counter)
    rows = [(b, k) for b, t in text.items() for k, x in enumerate(t) if not x.startswith(("[p. ", "[=] "))]
    for b, k in rows:
        for w in tokens(text[b][k]):
            if isword(w):
                forms[strip(w.lower())][w.lower()] += 1
    count, page = collections.Counter(), 0
    for b, k in rows:
        i = count[b]
        count[b] += 1
        s, typed = text[b][k], ref[b][i]
        if answers.get("%d.%d" % (b, i + 1), {}).get("text") or "%d.%d" % (b, i + 1) in fine:
            continue
        new = re.sub(r"\b([NnDd]') (?=\w)", r"\1", s)          # d' alem
        T, R = [w for w in tokens(new)], [w.lower() for w in tokens(typed)]
        ask = []
        for w in T:
            if not isword(w) or len(w) < 3 or w.lower() in R:
                continue
            f, like = forms[strip(w.lower())], [x for x in R if strip(x) == strip(w.lower())]
            if not f:
                continue
            top, n = f.most_common(1)[0]
            if not (top != w.lower() and n >= 3 and f[w.lower()] * 4 <= n):
                top = like[0] if like and (set(like[0]) & set("çãõ")) - set(w.lower()) else None
            if not top:
                continue
            if any(top in [x.lower() for x in tokens(line(e, b, i))] for e in ("tesseract", "vision")):
                new = re.sub(r"(?<!\w)%s(?!\w)" % re.escape(w), w[0] + top[1:] if strip(top[0]) == top[0] else top, new, count=1)
                stats["accent or cedilla repaired"] += 1
            else:
                ask.append((w, w[0] + top[1:]))
        for w, o, near_ in ((T[0], T[1:2], R[:2]), (T[-1], T[-2:-1], R[-2:])) if len(T) > 2 else ():
            if isword(w) and len(w) == 1 and w.lower() not in [strip(x) for x in near_]:
                ask.append((w, w))                              # a single letter astray at the edge
        text[b][k] = new
        for w, o in ask:
            stats["accent, ask"] += 1
            doubts.append((6, b, i + 1, 0, w, o, typed, "an accent unlike the rest of the book, or a stray letter"))


def check_page(wid, base, cfg, ref, read, A, text, doubts, answers):
    """workshop/<id>/check.html: one question at a time, with the strip of the scan."""
    rows, pages = read["vision"], {}

    def spot(b, i):
        """Image, and height on the page (0 top, 1 bottom), of a verse."""
        for e, sign in ((i, 0), (i - 1, 1), (i + 1, -1), (i - 2, 2), (i + 2, -2), (i - 3, 3), (i + 3, -3)):
            j = A["vision"][b].get(e)
            if j is None:
                continue
            p, _, k = rows[j]
            if p not in pages:
                pages[p] = json.load(open(os.path.join(base, "ocr", "vision", "%04d.json" % p), encoding="utf-8"))
            ln = pages[p][k]
            y = 1 - sum(it["c"] for it in ln) / len(ln)
            t = A["tesseract"][b].get(i)
            if t is not None and read["tesseract"][t][0] != p:
                continue
            return p, round(y + sign * 0.0142, 4)
        t = A["tesseract"][b].get(i)
        return (read["tesseract"][t][0] if t is not None else 0), 0.1

    lines = {b: [x for x in t if not x.startswith(("[p. ", "[=] "))] for b, t in text.items()}
    Q = []
    for q in cfg.get("questions", []):       # written by hand in merge.yaml
        b, i = q["verse"]
        p, y = spot(b, i - 1)
        Q.append({"id": q["id"], "b": b, "i": i, "p": q.get("image", p), "y": q.get("y", y), "ask": q["ask"], "choices": q["choices"]})
    n = 0                                     # a sample of the accents on the little word à
    for b in ref:
        for i in range(len(ref[b])):
            t, v = A["tesseract"][b].get(i), A["vision"][b].get(i)
            if n < 12 and i % 9 == 4 and t is not None and v is not None and re.search(r"\bàs?\b", read["tesseract"][t][1]) and re.search(r"\bás?\b", rows[v][1]):
                p, y = spot(b, i)
                n += 1
                Q.append({"id": "accent-%d.%d" % (b, i + 1), "b": b, "i": i + 1, "p": p, "y": y,
                          "ask": "Which way does the accent on the little word “a” lean? (" + read["tesseract"][t][1] + ")",
                          "choices": ["à  (leans left, like \\)", "á  (leans right, like /)", "can’t tell"]})
    by = collections.OrderedDict()
    for d in sorted(doubts, key=lambda d: (d[1], d[2])):
        by.setdefault((d[1], d[2]), []).append(d)
    for (b, v), ds in by.items():
        p, y = spot(b, v - 1)
        k = "%d.%d" % (b, v)
        words = []
        for d in ds:
            w = [x for x in (d[4], d[5]) if x]
            words.append(list(dict.fromkeys(w)))
        Q.append({"id": "%d.%d" % (b, v), "b": b, "i": v, "p": p, "y": y, "text": lines[b][v - 1], "typed": ref[b][v - 1], "words": words})
        if k in [str(x) for x in cfg.get("ask_again", [])]:
            Q[-1]["again"] = True
    # The final test: whole pages, six verses at a time.
    for page in cfg.get("proof_pages", []):
        rows_ = [(b, i) for b in ref for i in range(len(ref[b])) if A["tesseract"][b].get(i) is not None
                 and read["tesseract"][A["tesseract"][b][i]][0] == page + cfg["page_offset"]]
        for k in range(0, len(rows_), 6):
            part = rows_[k:k + 6]
            ys = [spot(b, i)[1] for b, i in part]
            Q.append({"id": "proof-%d-%d" % (page, k // 6), "b": part[0][0], "i": part[0][1] + 1, "p": page + cfg["page_offset"],
                      "y": round(sum(ys) / len(ys), 4), "span": len(part),
                      "rows": [["%d.%d" % (b, i + 1), lines[b][i]] for b, i in part]})
    html = open(os.path.join(ROOT, "tools", "check_page.html"), encoding="utf-8").read()
    count = collections.Counter(w.lower() for t in lines.values() for x in t for w in tokens(x) if isword(w))
    known = sorted(({w for w, k in count.items() if k >= 3} | set(cfg.get("old_spellings", []))) - cfg["look_at"])
    data = json.dumps({"id": wid, "known": known, "images": cfg["images"], "offset": cfg["page_offset"], "q": Q, "done": answers}, ensure_ascii=False).replace("</", "<\\/")
    with open(os.path.join(base, "check.html"), "w", encoding="utf-8") as fh:
        fh.write(html.replace("/*DATA*/null", data))
    return len(Q)


if __name__ == "__main__":
    base, cfg, ref, read, A, text, doubts, stats, answers = main(sys.argv[1])
    os.makedirs(os.path.join(base, "text"), exist_ok=True)
    for b, rows in text.items():
        with open(os.path.join(base, "text", "%02d.txt" % b), "w", encoding="utf-8") as fh:
            fh.write("\n".join(rows) + "\n")
    with open(os.path.join(base, "doubts.tsv"), "w", encoding="utf-8") as fh:
        fh.write("kind\tbook\tverse\timage\ttesseract\tvision\ttyped text\twhy\n")
        for d in doubts:
            fh.write("\t".join(str(x) for x in d) + "\n")
    # Slips of the printer, confirmed in front of the scan: for the notes on the edition.
    with open(os.path.join(base, "misprints.tsv"), "w", encoding="utf-8") as fh:
        fh.write("book.verse\tprinted\ttyped text (modern)\n")
        for k in sorted((k for k, a in answers.items() if a.get("text") and (a.get("sure") or k in [str(x) for x in cfg.get("misprints", [])])), key=lambda k: [int(x) for x in k.split(".")]):
            b, v = (int(x) for x in k.split("."))
            fh.write("%s\t%s\t%s\n" % (k, answers[k]["text"], ref[b][v - 1]))
        fh.write("# Read the same way by all three programs, not looked up by a person:\n")
        for b, v, w, r in cfg["misread3"]:
            if "%d.%d" % (b, v) not in answers:
                fh.write("%d.%d\t%s\t%s\n" % (b, v, w, r))
    n = check_page(sys.argv[1], base, cfg, ref, read, A, text, doubts, answers)
    print("questions on the checking page:", n)
    if any(a.get("rows") for a in answers.values()):
        before = main(sys.argv[1], proof=False)[5]
        flat = lambda t: {"%d.%d" % (b, k + 1): x for b, L in t.items() for k, x in enumerate(y for y in L if not y.startswith(("[p. ", "[=] ")))}
        now, was = flat(text), flat(before)
        tested = [v for a in answers.values() for v in a.get("rows", {})]
        wrong = [(v, was[v], now[v]) for v in tested if was[v] != now[v]]
        errors, chars = sum(distance(x, y) for _, x, y in wrong), sum(len(now[v]) for v in tested)
        print("FINAL TEST: %d verses, %d characters, %d wrong = %.2f %%" % (len(tested), chars, errors, 100 * errors / max(chars, 1)))
        for w in wrong:
            print("  ", *w, sep=" | ")
    for e in A:
        print(e, "verses found", sum(len(a) for a in A[e].values()), "of", sum(len(r) for r in ref.values()))
    print(dict(stats), "doubts", len(doubts))
