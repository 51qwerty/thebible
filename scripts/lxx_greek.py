"""Brenton's Greek Septuagint (eBible `grcbrent`, USFX) in the English verse numbers of the English Brenton text.

    scripts/sources.py reads it as format "usfx-lxx": `to_tagged(path)` gives (tagged-1 books, labels).

The Greek file has the same books, chapters and verse labels as eBible's English Brenton (`englxxup`) in 46 of 52 books; the
other six differ in a few lettered verses and in Proverbs 30 and 31:1-9 (see docs/DATA_VERIFICATION.md, section 17). So each
verse is placed exactly as `scripts/import_brenton.py` places the English one (the `lxx` table, the evidenced overrides for
Deuteronomy, Psalm 12 and Ezra 17, the Prologue of Sirach as chapter 0), and the Greek lines up with the English Brenton and
with every other text. The verses with letters (22a, 22b ...) are joined into the verse of their number, and the Greek number
is kept as a label.

Wording is not changed: a verse is the text between its `<v>` and its `<ve/>` with runs of white space made one space, as
import_brenton.py does for the USFM. Text before the first verse of a chapter that is not a heading (the opening sentence of
Lamentations) is put in front of the next verse, as import_brenton.py does; headings (mt, is, s, d before a verse) are not
verse text and are not kept. Standard library only.
"""
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_brenton  # noqa: E402

SKIP = {"f", "fe", "x", "ef", "ex", "rem", "fig", "periph", "va", "vp", "ca", "cp", "cl", "sts", "ide", "toc", "h", "id"}
HEADINGS = {"mt", "mt1", "mt2", "is", "is1", "s", "s1", "s2", "h", "toc1", "toc2", "toc3"}  # loose text in these is a title


def _open(path):
    path = str(path)
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith("_usfx.xml")]
            if len(names) != 1:
                raise ValueError(f"expected one *_usfx.xml in the zip, found {len(names)}")
            return ET.fromstring(z.read(names[0]))
    return ET.parse(path).getroot()


def usfx_verses(path):
    """[(USFM book id, [(chapter, label, text)])] in file order. The label is the verse id as printed ("22a", "3-4").
    Also returns, as a second value, the text found outside any verse that is not a heading: [(book id, chapter, text)]."""
    root = _open(path)
    out, loose = [], []
    clean = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
    for book in root.iter("book"):
        code = (book.get("id") or "").upper()
        verses, st = [], {"chap": 0, "cur": None, "lead": []}

        def add(s, style):
            if not s or not s.strip():
                return
            if st["cur"] is not None:
                st["cur"][2] += s
            elif style not in HEADINGS and style != "d":
                st["lead"].append(s)
                loose.append((code, st["chap"], clean(s)))

        def walk(e, style):
            add(e.text, style)
            for c in e:
                t = c.tag
                if t in SKIP:
                    pass
                elif t == "c":
                    st["chap"], st["cur"] = int(re.match(r"\d+", c.get("id", "0")).group()), None
                elif t == "v":
                    st["cur"] = [st["chap"], c.get("id", ""), " ".join(st["lead"]) + " " if st["lead"] else ""]
                    st["lead"] = []
                    verses.append(st["cur"])
                elif t == "ve":
                    st["cur"] = None
                else:
                    if t in ("p", "d", "q", "s", "b", "li") and st["cur"] is not None:
                        st["cur"][2] += " "
                    walk(c, c.get("style") or c.get("sfm") or t)
                    if t in ("p", "d", "q", "s", "b", "li") and st["cur"] is not None:
                        st["cur"][2] += " "
                add(c.tail, style)

        walk(book, "")
        out.append((code, [(c, lab, clean(t)) for c, lab, t in verses if clean(t)]))
    return out, loose


def to_tagged(path):
    """(tagged-1, labels): the Greek in English Brenton numbering, and the Greek number of every verse that differs."""
    parsed, _ = usfx_verses(path)
    books, labels = import_brenton.assemble(parsed)
    return {"format": "tagged-1", "books": books}, labels
