"""Convert a text's own chapter and verse numbering to the English (KJV) numbering the whole site uses.

The content files keep the numbering of their source. build.py converts them, so every text lines up:
"Psalm 23" is the shepherd psalm everywhere, and the original number is kept as a label.

Schemes (meta.json "versification"):
    org   Hebrew (BHS) and Nestle-Aland numbering       sources/versification/org.json
    vul   Latin Vulgate numbering                       sources/versification/vul.json
    wlc   the Open Scriptures Hebrew Bible              sources/morphhb/wlc/VerseMap.xml
The tables are used book by book, and only where they bring a book closer to the English verse counts: many texts
follow one scheme in the Psalms and English numbering elsewhere. "org" and "vul" also handle Psalm titles that a
text counts as verses without following either table exactly.

Tables: Copenhagen Alliance versification-specification (CC BY-SA 4.0); VerseMap.xml from openscriptures/morphhb
(CC BY 4.0). Standard library only.
"""
import json
import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from canon import USFM_TO_OSIS

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "sources" / "versification"
VERSEMAP = ROOT / "sources" / "morphhb" / "wlc" / "VerseMap.xml"
SCHEMES = ("org", "vul", "wlc")

# Where the Hebrew verse divides inside an English verse ("partial" in VerseMap.xml), the number of Hebrew words
# before the English verse boundary. Each was set by reading the KJV verses on either side.
WLC_SPLITS = {("1Kgs", 18, 34): 10, ("1Kgs", 20, 3): 6, ("1Kgs", 22, 21): 8, ("Isa", 63, 19): 9, ("Ps", 13, 6): 6}


# eng.json follows newer English Bibles in two places; the KJV, which the site is numbered by, ends a verse earlier.
KJV_DIFFERS = {("3John", 1): 14, ("Rev", 12): 17}
KJV_MOVES = {("3John", 1, 15): ("3John", 1, 14), ("Rev", 12, 18): ("Rev", 13, 1)}
# Vulgate Psalms 115 and 147 are second halves. The table numbers them on from the first half (115:10, 147:12);
# some editions start again at 1.
VUL_RESTARTS = {115: 9, 147: 11}


@lru_cache(maxsize=None)
def kjv_counts():
    """{(book, chapter): number of verses} in English numbering."""
    table = json.loads((TABLES / "eng.json").read_text(encoding="utf-8"))["maxVerses"]
    counts = {(USFM_TO_OSIS[b], c): int(n) for b, chapters in table.items() if b in USFM_TO_OSIS
              for c, n in enumerate(chapters, 1)}
    counts.update(KJV_DIFFERS)
    return counts


def _refs(text):
    """'PSA 51:1-19' -> [('Ps', 51, 1), ... ('Ps', 51, 19)]"""
    book, rest = text.split()
    chapter, verses = rest.split(":")
    a, _, z = (re.sub(r"[a-z]", "", x) for x in verses.partition("-"))  # "1a" (part of a verse) counts as verse 1
    return [(USFM_TO_OSIS.get(book, book), int(chapter), v) for v in range(int(a), int(z or a) + 1)]


def _pairs(name):
    """(own ref, original-language ref) for every verse a table moves."""
    table = json.loads((TABLES / f"{name}.json").read_text(encoding="utf-8"))
    for own, org in table["mappedVerses"].items():
        a, b = _refs(own), _refs(org)
        if not a or not b:  # one upstream entry has a range written backwards
            continue
        for i in range(max(len(a), len(b))):
            yield a[min(i, len(a) - 1)], b[min(i, len(b) - 1)]


@lru_cache(maxsize=None)
def table(scheme):
    """{own ref: English ref} for the verses whose number differs."""
    if scheme == "wlc":
        out = {}
        for e in ET.parse(VERSEMAP).iter():
            if e.tag.endswith("}verse") and e.get("type") == "full":
                (b, c, v), (kb, kc, kv) = e.get("wlc").split("."), e.get("kjv").split(".")
                out[(b, int(c), int(v))] = (kb, int(kc), int(kv))
        # the whole-verse halves of the split verses
        out[("1Kgs", 22, 44)] = ("1Kgs", 22, 43)
        return out
    to_english = {}
    for eng, org in _pairs("eng"):
        to_english.setdefault(org, eng)
    moves = dict(_pairs(scheme)) if scheme != "org" else {}  # own -> original-language; then original -> English
    return {r: to_english.get(moves.get(r, r), moves.get(r, r)) for r in set(moves) | set(to_english)}


def _split(verse, n):
    if isinstance(verse, list):
        return verse[:n], verse[n:]
    words = verse.split()
    return " ".join(words[:n]), " ".join(words[n:])


def _join(a, b):
    if a is None:
        return b
    if isinstance(a, list) or isinstance(b, list):
        as_tokens = lambda x: x if isinstance(x, list) else [[w] for w in x.split()]  # noqa: E731
        return as_tokens(a) + as_tokens(b)
    return f"{a} {b}".strip()


def _pieces(scheme, book, chapters, moves=None):
    """Yield (English ref, own ref, verse) for every verse of a book, in the text's own order."""
    moves = moves if moves is not None else (table(scheme) if scheme else {})
    for c, verses in enumerate(chapters, 1):
        shift = VUL_RESTARTS.get(c, 0) if scheme == "vul" and book == "Ps" else 0
        shift = shift if len(verses) <= 11 else 0
        for v, verse in enumerate(verses, 1):
            if verse is None:
                continue
            own = (book, c, v)
            n = WLC_SPLITS.get(own) if scheme == "wlc" else None
            if n:
                first, second = _split(verse, n)
                # which English verses the two halves belong to
                a, z = {("1Kgs", 18, 34): ((18, 33), (18, 34)), ("1Kgs", 20, 3): ((20, 2), (20, 3)),
                        ("1Kgs", 22, 21): ((22, 21), (22, 22)), ("Isa", 63, 19): ((63, 19), (64, 1)),
                        ("Ps", 13, 6): ((13, 5), (13, 6))}[own]
                yield (book, *a), own, first
                yield (book, *z), own, second
                continue
            look = (book, c, v + shift)
            b2, c2, v2 = moves.get(look, look)
            if scheme:
                b2, c2, v2 = KJV_MOVES.get((b2, c2, v2), (b2, c2, v2))
            yield (b2, c2, max(v2, 1)), own, verse  # verse 0 is a Psalm title: it belongs to verse 1


def _by_chapter(scheme, book, chapters):
    """Apply the scheme's moves one own chapter at a time, keeping a chapter's moves only where they bring the book
    closer to English verse counts. Many texts follow a scheme in some chapters only (Numbers 12-13 and 29-30 but not
    the rest of the book); choosing for the whole book, as _pieces does, then fixes some chapters and breaks others."""
    moves = table(scheme)
    groups = {}
    for key, to in moves.items():
        if key[0] == book:
            groups.setdefault(key[1], {})[key] = to
    chosen = {}
    best = _mismatches(book, _assemble(list(_pieces(None, book, chapters, {})))[0].get(book, {}))
    for c in sorted(groups):
        trial = {**chosen, **groups[c]}
        score = _mismatches(book, _assemble(list(_pieces(scheme, book, chapters, trial)))[0].get(book, {}))
        if score < best:
            best, chosen = score, trial
    return list(_pieces(scheme, book, chapters, chosen))


def _titles(book, chapters):
    """Psalm titles counted as verses: fold the first one or two verses into verse 1."""
    for c, verses in enumerate(chapters, 1):
        extra = len(verses) - kjv_counts().get((book, c), len(verses))
        extra = extra if book == "Ps" and extra in (1, 2) else 0
        for v, verse in enumerate(verses, 1):
            if verse is not None:
                yield (book, c, max(v - extra, 1)), (book, c, v), verse


def _assemble(pieces):
    books, own, place, order = {}, {}, {}, {}
    for (b, c, v), src, verse in pieces:
        key = (b, c, v)
        have = books.setdefault(b, {}).setdefault(c, {}).get(v)
        offset = 0 if have is None else len(have if isinstance(have, list) else have.split())
        books[b][c][v] = _join(have, verse)
        own.setdefault(key, []).append(src)
        place.setdefault(src, (key, offset))
    return books, own, place


def _mismatches(book, chapters):
    """How far a converted book is from English verse counts."""
    counts = kjv_counts()
    want = {c: n for (b, c), n in counts.items() if b == book}
    bad = 0
    for c in set(want) | set(chapters):
        have = chapters.get(c, {})
        bad += abs(max(have, default=0) - want.get(c, 0)) if c in want else len(have)
    return bad


def to_english(books, scheme):
    """Convert {book: [chapter [verse, ...]]} to English numbering.

    Returns (books, labels, places): labels maps "Ps.51.1" to the text's own number ("51:1-3") where it differs;
    places maps an own ref "Ps.51.3" to (English ref, word offset inside it), for per-verse data such as red letters.
    """
    schemes = scheme.split("+")  # "org+vul": a text that follows one table in some books and the other elsewhere
    if any(s not in SCHEMES for s in schemes) or ("wlc" in schemes and len(schemes) > 1):
        raise ValueError(f"unknown versification {scheme!r}: use one of {', '.join(SCHEMES)}, or org+vul")
    counts = kjv_counts()
    pieces = []
    for book, chapters in books.items():
        if not any(b == book for b, _ in counts):  # deuterocanon: nothing to line up with
            candidates = [list(_pieces(None, book, chapters))]
        elif scheme == "wlc":
            candidates = [list(_pieces("wlc", book, chapters))]
        else:
            candidates = [list(_pieces(None, book, chapters))]
            for s in schemes:
                candidates += [list(_pieces(s, book, chapters))] + ([] if book == "Ps" else [_by_chapter(s, book, chapters)])
            if book == "Ps":
                candidates.append(list(_titles(book, chapters)))
        # fewest mismatches wins; a tie keeps the text as it is
        pieces += min(candidates, key=lambda p: _mismatches(book, _assemble(p)[0].get(book, {})))
    new, own, place = _assemble(pieces)
    out = {}
    for b in list(books) + [b for b in new if b not in books]:
        if b in new:
            out[b] = [[new[b].get(c, {}).get(v) for v in range(1, max(new[b].get(c, {0: None})) + 1)]
                      for c in range(1, max(new[b]) + 1)]
    labels = {}
    for (b, c, v), sources in own.items():
        if sources != [(b, c, v)]:
            first, last = sources[0], sources[-1]
            label = f"{first[1]}:{first[2]}"
            if last != first:
                label += f"–{last[2]}" if last[1] == first[1] else f"–{last[1]}:{last[2]}"
            labels[f"{b}.{c}.{v}"] = label
    places = {f"{s[0]}.{s[1]}.{s[2]}": (f"{k[0]}.{k[1]}.{k[2]}", off) for s, (k, off) in place.items()}
    return out, labels, places
