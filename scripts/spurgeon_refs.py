"""Read the Bible reference printed under the text of a Spurgeon sermon ("Revelation 14:4,5") as OSIS references.
Standard library only.

The parser is strict on purpose: a reference it cannot read with confidence gives None, and the sermon is then left
out of the passage index and listed (see import_spurgeon.py). It never guesses. A reference is refused when

  * a bare number follows a semicolon ("Isaiah 53:1-12; 54-55": a chapter range or verses?),
  * the chapter or verse does not exist in the King James numbering (scripts/checks.kjv_counts), or a range runs backwards,
  * anything is left over after the book, chapters and verses have been read.

Result: a list of OSIS strings, "Rev.14.4", "Ps.23" (a whole chapter), "Prov.8.22-Prov.8.30" (a range). The numbers
of a single-chapter book are verses ("Jude 24,25" is Jude 1:24 and 1:25).
"""
import re

from canon import NAMES, osis_id
from checks import kjv_counts

# Spellings of book names that Spurgeon's editors use and canon.osis_id does not know
EXTRA = {"solomonssong": "Song", "songofsongs": "Song", "canticles": "Song", "psalms": "Ps", "titleofpsalm": None}
ONE_CHAPTER = {"Obad", "Phlm", "2John", "3John", "Jude"}
COUNTS = kjv_counts()
CHAPTERS = {}
for (_b, _c), _n in COUNTS.items():
    CHAPTERS[_b] = max(CHAPTERS.get(_b, 0), _c)

NAMED = re.compile(r"^((?:[123] ?|I{1,3}(?:\. ?| )))?([A-Za-z][A-Za-z' ]*?)\.? +(\d.*)$")
NUM = r"\d+"
ROMAN = {"I": "1", "II": "2", "III": "3"}


def book_id(prefix, name):
    n = (prefix or "").strip(" .")
    key = re.sub(r"[^a-z0-9]", "", ROMAN.get(n, n) + name.lower())
    if key in EXTRA:
        return EXTRA[key]
    b = osis_id(key)
    return b if b in NAMES else None


def _ok(b, c, v=None):
    if c < 1 or c > CHAPTERS[b]:
        return False
    return v is None or 1 <= v <= COUNTS[(b, c)]


def _verses(b, c, text):
    """'4,5' or '1-3, 7' within chapter c -> OSIS strings, or None."""
    out = []
    for item in re.split(r"\s*,\s*", text.strip()):
        m = re.fullmatch(rf"({NUM})(?:\s*[-–]\s*({NUM}))?", item)
        if not m:
            return None
        v, z = int(m.group(1)), int(m.group(2) or m.group(1))
        if z < v or not _ok(b, c, v) or not _ok(b, c, z):
            return None
        out.append(f"{b}.{c}.{v}" if z == v else f"{b}.{c}.{v}-{b}.{c}.{z}")
    return out or None


def parse_clause(text, book=None):
    """One clause: (book, [osis]) or None. `book` is the book of the clause before it, for a clause that omits it."""
    text = text.strip()
    m = NAMED.match(text)
    named = bool(m)
    if m:
        book, rest = book_id(m.group(1), m.group(2)), m.group(3).strip()
    else:
        rest = text
    if not book:
        return None
    if book in ONE_CHAPTER:
        if not named:
            return None
        verses = _verses(book, 1, re.sub(r"^1:", "", rest))  # "Jude 1:24" and "Jude 24" are the same place
        return (book, verses) if verses else None
    # c:v-ec:ev
    m = re.fullmatch(rf"({NUM}):({NUM})\s*[-–]\s*({NUM}):({NUM})", rest)
    if m:
        c, v, ec, ev = map(int, m.groups())
        if ec <= c or not _ok(book, c, v) or not _ok(book, ec, ev):
            return None
        return book, [f"{book}.{c}.{v}-{book}.{ec}.{ev}"]
    # c:verses
    m = re.fullmatch(rf"({NUM}):(.+)", rest)
    if m:
        c = int(m.group(1))
        if not _ok(book, c):
            return None
        verses = _verses(book, c, m.group(2))
        return (book, verses) if verses else None
    # c or c-ec: only when the book is named in this clause (otherwise it may be verses)
    m = re.fullmatch(rf"({NUM})(?:\s*[-–]\s*({NUM}))?", rest)
    if m and named:
        c, ec = int(m.group(1)), int(m.group(2) or m.group(1))
        if ec < c or not _ok(book, c) or not _ok(book, ec):
            return None
        return book, [f"{book}.{c}" if c == ec else f"{book}.{c}-{book}.{ec}"]
    return None


def parse_reference(label):
    """The OSIS references a printed reference stands for, or None when it cannot be read with confidence."""
    if not label or not label.strip():
        return None
    out, book = [], None
    for clause in re.split(r"\s*;\s*|\s+and\s+", label.strip()):
        r = parse_clause(clause, book)
        if not r:
            return None
        book = r[0]
        out += r[1]
    return out
