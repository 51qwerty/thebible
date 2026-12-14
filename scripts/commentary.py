"""Convert commentary transcriptions into the site's format. Standard library only.

    {book: {chapter: [entry, ...]}}
    entry = {"vs": 1, "ve": 5, "title": "...", "text": "..."}     a comment on those verses
          | {"title": "...", "text": "..."}                       on the whole chapter
          | {"kind": "preface" | "intro", "title", "text"}        front matter, kept with chapter 1
Paragraphs in "text" are separated by a blank line; *words* are emphasis.
"""
import re
from pathlib import Path

from canon import NAMES, ORDER

SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
VERSE_NUMBER = re.compile(r"^>\s*\*\*([⁰¹²³⁴⁵⁶⁷⁸⁹]+)\*\*", re.M)


def _body(path):
    """A markdown file without its front matter, its "# Title" line and the quoted Bible verses."""
    s = path.read_text(encoding="utf-8")
    if s.startswith("---\n"):
        s = s.split("\n---\n", 1)[1]
    return re.sub(r"^# .*$", "", s, flags=re.M)


def _clean(s):
    s = re.sub(r"^>.*$", "", s, flags=re.M)  # the verse text: the reader already shows it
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
    return {b: {str(c): books[b][c] for c in sorted(books[b])} for b in ORDER if b in books}
