#!/usr/bin/env python3
"""Evidence for per-text verse overrides: align a chapter (or two neighbouring chapters) of a text with the KJV.

    python3 scripts/versify_align.py danish [Gen.42 ...]

The texts are in other languages, so the alignment uses only what survives translation: the length of each verse (a verse
is about as long, in the text's own proportion, as its KJV verse), numbers, and proper names (capitalised words other than
the first, compared by their first four letters without accents). A monotone dynamic programme chooses, for the verses of the
text in order, 1-1, 1-2 (one verse holds two KJV verses) and 2-1 (two verses make one KJV verse) steps with the best total
score. It prints the alignment and a confidence; versify_overrides.json is written by hand from lines the person
reading them accepts, with this output as the evidence. Standard library only.
"""
import math
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import read_text  # noqa: E402
from versify import kjv_counts, to_english  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def fold(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))


def anchors(text):
    words = re.findall(r"\w+", text or "")
    out = {w for w in re.findall(r"\d+", text or "")}
    out |= {fold(w)[:4] for i, w in enumerate(words) if i and w[0].isupper() and len(w) > 3}
    return out


def pair(a, b, ratio):
    """Score of own text a for KJV text b: higher is better."""
    la, lb = len(a or ""), len(b or "")
    if not la or not lb:
        return -2.0
    s = -abs(math.log(la / (lb * ratio)))
    x, y = anchors(a), anchors(b)
    if x and y:
        s += 3 * len(x & y) / len(x | y)
    return s


def align(own, kjv, ratio):
    """own, kjv: lists of texts. Steps (i, j) -> (i+1, j+1), (i+1, j+2) and (i+2, j+1). Returns (steps, score)."""
    n, m = len(own), len(kjv)
    best = {(0, 0): (0.0, None)}
    for i in range(n + 1):
        for j in range(m + 1):
            if (i, j) not in best:
                continue
            sc = best[(i, j)][0]
            for di, dj in ((1, 1), (1, 2), (2, 1)):
                if i + di > n or j + dj > m:
                    continue
                a = " ".join(own[i:i + di])
                b = " ".join(kjv[j:j + dj])
                s = pair(a, b, ratio) - (0.35 if (di, dj) != (1, 1) else 0)
                if (i + di, j + dj) not in best or best[(i + di, j + dj)][0] < sc + s:
                    best[(i + di, j + dj)] = (sc + s, (i, j))
    if (n, m) not in best:
        return None, None
    steps, cur = [], (n, m)
    while best[cur][1]:
        prev = best[cur][1]
        steps.append((prev, cur))
        cur = prev
    return steps[::-1], best[(n, m)][0]


def plain(verse):
    if not isinstance(verse, list):
        return verse
    return "".join(t[0] + (t[1] if len(t) > 1 else "") + " " for t in verse).strip()


def load(tid):
    d = ROOT / "content" / "bible" / tid
    import json
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    books = to_english(read_text(d / meta.get("file", "text.json")), meta["versification"])[0]
    # a text with tagged words keeps each verse as a list of tokens: the alignment needs its plain text
    books = {b: [[plain(v) for v in ch] for ch in chs] for b, chs in books.items()}
    return books, read_text(ROOT / "content/bible/kjv/text.json")


def chapters_to_check(books):
    counts = kjv_counts()
    return [(b, c) for b, chs in books.items() for c, ch in enumerate(chs, 1) if (b, c) in counts and len(ch) != counts[(b, c)]]


def groups(books, kjv):
    """Runs of neighbouring chapters of one book, starting at a differing chapter, whose verse counts add up the same as the
    KJV's (a verse that crosses a chapter boundary needs both chapters), or the lone differing chapter."""
    counts = kjv_counts()
    todo = chapters_to_check(books)
    out, done = [], set()
    for b, c in todo:
        if (b, c) in done:
            continue
        run = [c]
        d = len(books[b][c - 1]) - counts[(b, c)]
        nxt = c + 1
        while d and nxt <= len(books[b]) and (b, nxt) in counts and len(run) < 3:
            run.append(nxt)
            d += len(books[b][nxt - 1]) - counts[(b, nxt)]
            nxt += 1
        if d:
            run = [c]
        done |= {(b, x) for x in run}
        out.append((b, run))
    return out


def run(tid, only=None):
    books, kjv = load(tid)
    total_own = sum(len(v or "") for b in books.values() for ch in b for v in ch)
    total_kjv = sum(len(v or "") for b in kjv.values() for ch in b for v in ch)
    ratio = total_own / total_kjv
    for b, cs in groups(books, kjv):
        if only and f"{b}.{cs[0]}" not in only:
            continue
        own_ref = [(c, v) for c in cs for v in range(1, len(books[b][c - 1]) + 1)]
        eng_ref = [(c, v) for c in cs for v in range(1, len(kjv[b][c - 1]) + 1)]
        own = [books[b][c - 1][v - 1] or "" for c, v in own_ref]
        eng = [kjv[b][c - 1][v - 1] or "" for c, v in eng_ref]
        steps, score = align(own, eng, ratio)
        if steps is None:
            print(f"{tid} {b} {cs}: no alignment")
            continue
        odd = [(p, q) for p, q in steps if (q[0] - p[0], q[1] - p[1]) != (1, 1)]
        moved = [(p, q) for p, q in steps if own_ref[p[0]] != eng_ref[p[1]]]
        first = moved[0][0] if moved else None
        print(f"{tid} {b} {cs}: mean score {score / len(steps):.2f}; " + "; ".join(
            f"own {own_ref[p[0]][0]}:{own_ref[p[0]][1]}" + (f"-{own_ref[q[0] - 1][0]}:{own_ref[q[0] - 1][1]}" if q[0] - p[0] > 1 else "") +
            f" = KJV {eng_ref[p[1]][0]}:{eng_ref[p[1]][1]}" + (f"-{eng_ref[q[1] - 1][0]}:{eng_ref[q[1] - 1][1]}" if q[1] - p[1] > 1 else "")
            for p, q in odd) + (f" [first moved verse: own {own_ref[first[0]]}]" if first else ""))


if __name__ == "__main__":
    args = sys.argv[1:]
    run(args[0], set(args[1:]))
