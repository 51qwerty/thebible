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
import unicodedata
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


# The two English verses that the halves of a split Hebrew verse belong to
WLC_HALVES = {("1Kgs", 18, 34): ((18, 33), (18, 34)), ("1Kgs", 20, 3): ((20, 2), (20, 3)), ("1Kgs", 22, 21): ((22, 21), (22, 22)),
              ("Isa", 63, 19): ((63, 19), (64, 1)), ("Ps", 13, 6): ((13, 5), (13, 6))}


# eng.json follows newer English Bibles in two places; the KJV, which the site is numbered by, ends a verse earlier.
KJV_DIFFERS = {("3John", 1): 14, ("Rev", 12): 17}
KJV_MOVES = {("3John", 1, 15): ("3John", 1, 14), ("Rev", 12, 18): ("Rev", 13, 1)}
# Vulgate Psalms 115 and 147 are second halves. The table numbers them on from the first half (115:10, 147:12);
# some editions start again at 1.
VUL_RESTARTS = {115: 9, 147: 11}
# Chapters that some editions divide as no table says, told by their number of verses:
# {(scheme, book, chapter, verses in it): {own verse: English ref}}. Each was set by reading the verses.
EDITION_CHAPTERS = {
    # Douay-Rheims: one verse of the Vulgate printed as two
    ("vul", "Ps", 15, 11): {10: ("Ps", 16, 10), 11: ("Ps", 16, 11)},
    ("vul", "Ps", 42, 6): {6: ("Ps", 43, 5)},
    ("vul", "Ps", 125, 7): {7: ("Ps", 126, 6)},
    ("vul", "Ps", 135, 27): {27: ("Ps", 136, 26)},
    # Danish: the two last Hebrew chapters of Joel printed as one
    ("org", "Joel", 3, 26): {v: ("Joel", 2, 27 + v) if v <= 5 else ("Joel", 3, v - 5) for v in range(1, 27)},
}
# Daniel 3 with the Prayer of Azariah and the Song of the Three inside it (the Russian Synodal, which otherwise follows
# the Hebrew): a Daniel chapter 3 of this length is numbered as the Vulgate numbers it
DANIEL_3_WITH_ADDITIONS = 100


# In "org+vul" texts these books use the first scheme only: Job 38-41 reads out of order under the Vulgate table.
FIRST_ONLY = {"Job"}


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
        if eng[0] != "DanGr":  # the table also places Susanna and Bel in a Greek Daniel, which is no home for them
            to_english.setdefault(org, eng)
    moves = dict(_pairs(scheme)) if scheme != "org" else {}  # own -> original-language; then original -> English
    # Editions that print Susanna and Bel as Daniel 13 and 14 keep them there
    moves = {own: org for own, org in moves.items() if not (own[0] == "Dan" and own[1] >= 13)}
    return {r: to_english.get(moves.get(r, r), moves.get(r, r)) for r in set(moves) | set(to_english)}


def org_to_english(book, chapter, verse):
    """The English (KJV) verses of one verse given in Hebrew (BHS) or Nestle-Aland numbering, for references (not texts):
    two where the Hebrew verse divides inside an English one, none where the KJV has no such verse."""
    own = (book, chapter, verse)
    if own in WLC_HALVES:
        return [(book, *half) for half in WLC_HALVES[own]]
    b, c, v = table("org").get(own, own)
    b, c, v = KJV_MOVES.get((b, c, v), (b, c, v))
    v = max(v, 1) if (b, c, v) != own else v  # verse 0 is a Psalm title: it belongs to verse 1
    return [(b, c, v)] if 1 <= v <= kjv_counts().get((b, c), 0) else []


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


def overrides_for(text_id, books):
    """{(book, chapter): {own verse: English ref}} (books: the text in its own numbering, for the chapter lengths) from config/verify/versify_overrides.json, for one text."""
    path = ROOT / "config" / "verify" / "versify_overrides.json"
    out = {}
    counts = kjv_counts()
    for rule in json.loads(path.read_text(encoding="utf-8")).get(text_id, []):
        (c1, v1), (c2, v2) = (tuple(int(x) for x in p.split(":")) for p in rule["own"].split("-"))
        book, (kc, kv) = rule["book"], (int(x) for x in rule["kjv"].split(":"))
        c, v = c1, v1
        while (c, v) <= (c2, v2):
            out.setdefault((book, c), {})[v] = (book, kc, kv)
            if rule["as"] == "seq":
                kv += 1
                if kv > counts[(book, kc)]:
                    kc, kv = kc + 1, 1
            v += 1
            if v > len(books[book][c - 1]):
                c, v = c + 1, 1
    return out


def _edition(scheme, book, c, verses):
    """{own verse: English ref} for a chapter this edition divides its own way."""
    if scheme == "org" and book == "Dan" and c == 3 and len(verses) == DANIEL_3_WITH_ADDITIONS:
        return {v: ref for (b, chapter, v), ref in table("vul").items() if (b, chapter) == ("Dan", 3)}
    return EDITION_CHAPTERS.get((scheme, book, c, len(verses)), {})


def _pieces(scheme, book, chapters, overrides=None):
    """Yield (English ref, own ref, verse) for every verse of a book, in the text's own order."""
    moves = table(scheme) if scheme else {}
    for c, verses in enumerate(chapters, 1):
        shift = VUL_RESTARTS.get(c, 0) if scheme == "vul" and book == "Ps" else 0
        shift = shift if len(verses) <= 11 else 0
        edition = {**_edition(scheme, book, c, verses), **(overrides or {}).get((book, c), {})}
        for v, verse in enumerate(verses, 1):
            if verse is None:
                continue
            own = (book, c, v)
            n = WLC_SPLITS.get(own) if scheme == "wlc" else None
            if n:
                first, second = _split(verse, n)
                # which English verses the two halves belong to
                a, z = WLC_HALVES[own]
                yield (book, *a), own, first
                yield (book, *z), own, second
                continue
            look = (book, c, v + shift)
            b2, c2, v2 = edition.get(v) or moves.get(look, look)
            if scheme:
                b2, c2, v2 = KJV_MOVES.get((b2, c2, v2), (b2, c2, v2))
            yield (b2, c2, max(v2, 1)), own, verse  # verse 0 is a Psalm title: it belongs to verse 1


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


def _mismatches(book, chapters, only):
    """How far the converted chapters in `only` are from English verse counts. Blank verses at an end do not count."""
    counts = kjv_counts()
    bad = 0
    for c in only:
        have = chapters.get(c, {})
        last = max((v for v, text in have.items() if text not in ("", [])), default=0)
        bad += abs(last - counts.get((book, c), 0))
    return bad


def _groups(candidates, book):
    """Chapters that a conversion passes verses between (Joel 2 and 3, Malachi 3 and 4) have to be decided together;
    every other chapter is decided by itself. Returns {chapter: group}."""
    parent = {}

    def root(c):
        while parent.setdefault(c, c) != c:
            c = parent[c]
        return c

    for pieces in candidates:
        for (b, c, _), (_, own_chapter, _), _verse in pieces:
            root(own_chapter)
            if b == book:
                parent[root(c)] = root(own_chapter)
    return {c: root(c) for c in list(parent)}


def _choose(book, candidates):
    """For each group of chapters take the conversion that comes closest to English numbering. A tie keeps the text as it
    is, so a chapter that is already right is left alone even when another part of the book needs converting."""
    group = _groups(candidates, book)
    members = {}
    for c, g in group.items():
        members.setdefault(g, set()).add(c)
    out = []
    for g, chapters in members.items():
        parts = [[p for p in pieces if group[p[1][1]] == g] for pieces in candidates]
        out += min(parts, key=lambda p: _mismatches(book, _assemble(p)[0].get(book, {}), chapters))
    return sorted(out, key=lambda p: (p[1][1], p[1][2]))  # the text's own order, so merged verses keep theirs


def _second_corinthians(books):
    """2 Corinthians 13 has 13 verses in Greek editions and those that follow them: the last, the blessing, is the English
    13:14. In the Greek itself the English 13:13 ("All the saints salute you") is the end of verse 12."""
    chapters = books.get("2Cor", [])
    if len(chapters) < 13 or len(chapters[12]) != 13:
        return books, {}
    last = list(chapters[12])
    greeting = last[11]
    saints = None
    if isinstance(greeting, list):
        bare = lambda w: "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))  # noqa: E731
        at = next((i for i, t in enumerate(greeting) if bare(t[0]).startswith("ασπαζονται")), None)
        if at:
            greeting, saints = greeting[:at], greeting[at:]
    fixed = [*last[:11], greeting, saints, last[12]]
    return {**books, "2Cor": [*chapters[:12], fixed, *chapters[13:]]}, {"2Cor.13.14": "13:13"}


def to_english(books, scheme, overrides=None):
    """Convert {book: [chapter [verse, ...]]} to English numbering.

    Returns (books, labels, places): labels maps "Ps.51.1" to the text's own number ("51:1-3") where it differs;
    places maps an own ref "Ps.51.3" to (English ref, word offset inside it), for per-verse data such as red letters.
    """
    schemes = scheme.split("+")  # "org+vul": a text that follows one table in some books and the other elsewhere
    if any(s not in SCHEMES for s in schemes) or ("wlc" in schemes and len(schemes) > 1):
        raise ValueError(f"unknown versification {scheme!r}: use one of {', '.join(SCHEMES)}, or org+vul")
    counts = kjv_counts()
    books, moved_labels = _second_corinthians(books)
    pieces = []
    for book, chapters in books.items():
        if not any(b == book for b, _ in counts):  # deuterocanon: nothing to line up with
            candidates = [list(_pieces(None, book, chapters, overrides))]
        elif scheme == "wlc":
            candidates = [list(_pieces("wlc", book, chapters, overrides))]
        else:
            candidates = [list(_pieces(None, book, chapters, overrides))] + [list(_pieces(s, book, chapters, overrides)) for s in schemes[:1 if book in FIRST_ONLY else None]]
            if book == "Ps":
                candidates.append(list(_titles(book, chapters)))
        pieces += _choose(book, candidates) if len(candidates) > 1 else candidates[0]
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
    labels.update(moved_labels)
    places = {f"{s[0]}.{s[1]}.{s[2]}": (f"{k[0]}.{k[1]}.{k[2]}", off) for s, (k, off) in place.items()}
    return out, labels, places
