"""Convert commentary transcriptions into the site's format. Standard library only.

    {book: {chapter: [entry, ...]}}
    entry = {"vs": 1, "ve": 5, "title": "...", "text": "..."}     a comment on those verses
          | {"title": "...", "text": "..."}                       on the whole chapter
          | {"kind": "preface" | "intro", "title", "text"}        front matter, kept with chapter 1
Paragraphs in "text" are separated by a blank line; *words* are emphasis.
"""
import html
import re
from pathlib import Path

from canon import NAMES, ORDER

SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
VERSE_NUMBER = re.compile(r"^>\s*\*\*([⁰¹²³⁴⁵⁶⁷⁸⁹]+)\*\*", re.M)


def _body(path):
    """A markdown file without its front matter, its "# Title" line """
    s = path.read_text(encoding="utf-8")
    if s.startswith("---\n"):
        s = s.split("\n---\n", 1)[1]
    return re.sub(r"^# .*$", "", s, flags=re.M)


def _quoted(block):
    """The passage Henry comments on, quoted above his comment: each of its lines a paragraph of its own, without the
    quotation mark and the bold of the verse numbers. A line that does not end in a break runs on into the next."""
    out, run = [], []
    for line in block.group(0).split("\n"):
        body = line[1:].lstrip(" ")
        text = body.rstrip().removesuffix("\\")
        run.append(text)
        if body.endswith(("  ", "\\")) or not text.strip():
            out.append(" ".join(run))
            run = []
    out.append(" ".join(run))
    # the file writes the angle brackets around an epistle's closing note as &lt; and &gt;
    text = html.unescape("\n\n".join(re.sub(r"\*\*([⁰¹²³⁴⁵⁶⁷⁸⁹]+)\*\*", r"\1", x) for x in out))
    return f"\n\n{text}\n\n"


def _clean(s):
    s = re.sub(r"^>.*(?:\n>.*)*", _quoted, s, flags=re.M)
    s = re.sub(r"\\(.)", r"\1", s)  # "I\." -> "I."
    return "\n\n".join(p for p in (" ".join(x.split()) for x in re.split(r"\n\s*\n", s)) if p)


def _key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def mhenry_to_commentary(folder):
    """lyteword/mhenry-complete: volume-N/<book>/{_index.md, chapter-N.md or psalm-N.md}, volume-N/preface.md."""
    folder = Path(folder)
    names = {_key(NAMES[b]): b for b in ORDER}
    books, prefaces = {}, {}
    for volume in sorted(folder.glob("volume-*")):
        first = None
        for d in sorted(x for x in volume.iterdir() if x.is_dir()):
            book = names.get(_key(d.name))
            if not book:
                raise ValueError(f"unknown book folder {d.relative_to(folder)}")
            first = book if first is None or ORDER.index(book) < ORDER.index(first) else first
            chapters = books.setdefault(book, {})
            for f in d.glob("*.md"):
                m = re.fullmatch(r"(?:chapter|psalm)-(\d+)", f.stem)
                if not m:
                    continue
                head, *parts = re.split(r"^## +", _body(f), flags=re.M)
                entries = [{"title": "Overview", "text": _clean(head)}] if _clean(head) else []
                for part in parts:
                    title, _, rest = part.partition("\n")
                    verses = [int(n.translate(SUPERSCRIPT)) for n in VERSE_NUMBER.findall(rest)]
                    entry = {"vs": verses[0], "ve": verses[-1]} if verses else {}
                    entries.append({**entry, "title": title.strip(), "text": _clean(rest)})
                chapters[int(m.group(1))] = entries
            index = d / "_index.md"
            if index.exists():
                intro = _clean(re.sub(r"^## +Introduction\s*$", "", _body(index), flags=re.M))
                if intro:
                    chapters.setdefault(1, []).insert(0, {"kind": "intro", "title": f"Introduction to {NAMES[book]}", "text": intro})
        preface = volume / "preface.md"
        if first and preface.exists():
            number = volume.name.split("-")[1]
            prefaces[first] = {"kind": "preface", "title": f"Matthew Henry's preface to volume {number}", "text": _clean(_body(preface))}
    for book, preface in prefaces.items():
        books[book].setdefault(1, []).insert(0, preface)
    if not books:
        raise ValueError(f"No volume-*/<book>/chapter-N.md files found in {folder}")
    return link_refs({b: {str(c): books[b][c] for c in sorted(books[b])} for b in ORDER if b in books})[0]


# ---- Bible references inside comments ------------------------------------------------------------------------------
# One code path for every commentary: "Ro 10:17, 19" in the text becomes "{Rom.10.17|Ro 10:17}, {Rom.10.19|19}", the form
# the viewers turn into a link. Only references to verses that exist (KJV numbering) are coded; the rest stay text.
_REF = re.compile(r"(?<![A-Za-z0-9.])((?:[1-3] ?)?[A-Z][a-z]{1,11}\.? ?\d+:\d+(?:[-\u2013]\d+)?(?:, ?\d+(?![\d:A-Za-z])(?:[-\u2013]\d+)?)*)")
_CODED = re.compile(r"(\{[^{}]*\})")


def link_refs(data, counts=None):
    """Code the references in every entry of {book: {chapter: [entry]}}. Returns (data, tally). Safe to run twice."""
    import collections
    import sword
    from versify import kjv_counts
    counts, tally = counts or kjv_counts(), collections.Counter()
    for short, b in (("Exo", "Exod"), ("Psa", "Ps"), ("Mat", "Matt"), ("Act", "Acts"), ("Deu", "Deut"), ("Luk", "Luke"), ("Mar", "Mark"),
                     ("Jdg", "Judg"), ("Pro", "Prov"), ("Ecc", "Eccl"), ("Sol", "Song"), ("Zac", "Zech"), ("Phi", "Phil"), ("Jam", "Jas"), ("Amo", "Amos"), ("Est", "Esth"), ("Rut", "Ruth"),
                     ("Jde", "Jude"), ("Plm", "Phlm"), ("1Thes", "1Thess"), ("2Thes", "2Thess")):
        sword.BOOKS.setdefault(sword._key(short), b)  # Clarke's and Henry's spellings

    def one(m):
        return sword.links(m.group(1).replace("\u2013", "-"), counts, tally)

    def text(t):
        return "".join(x if i % 2 else _REF.sub(one, x) for i, x in enumerate(_CODED.split(t)))

    for chapters in data.values():
        for entries in chapters.values():
            for e in entries:
                e["text"] = text(e["text"])
    return data, tally


if __name__ == "__main__":
    import json
    import sys
    for f in sys.argv[1:]:
        f = Path(f)
        d, t = link_refs(json.loads(f.read_text(encoding="utf-8")))
        f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{f}: {dict(t)}")
