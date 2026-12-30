#!/usr/bin/env python3
"""Import the Old Testament of the Codex Sinaiticus Project's transcription of Codex Sinaiticus.

  python3 scripts/sinaiticus.py fetch     copy the transcription into sources/codex-sinaiticus/ (gzipped, unchanged)
  python3 scripts/sinaiticus.py import    write content/manuscript/codex-sinaiticus-text/ from it (no network)

Source: https://github.com/itsee-birmingham/codex-sinaiticus, CC BY-NC-SA 3.0 (non-commercial use only; the owner
approved it on 2026-12-30). The markup is described in XMLspecs_sinaiticus.pdf, kept beside the file.

What is shown is the text of each verse with the usual editorial signs. No letter is added, dropped or changed.
Left out: page, column and line breaks, and what stands in the margins (titles, numbers, liturgical and editorial
notes). The New Testament is not imported: scripts/cntr.py already has this manuscript's. Barnabas, Hermas and the
editors' English description of the loose fragments are not books of the site.
"""
import gzip
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinned  # noqa: E402
import versify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "codex-sinaiticus"
OUT = ROOT / "content" / "manuscript" / "codex-sinaiticus-text"
URL = "https://github.com/itsee-birmingham/codex-sinaiticus"
COMMIT = "af1633b5102cbe6200e79053cc618ac447e1bb16"
FILE = "sinaiticus_full_v195.xml"
XMLID = "{http://www.w3.org/XML/1998/namespace}id"

# The file's book codes that are imported -> the site's book ids. 2ESD is Greek Esdras B: Ezra and Nehemiah in one.
BOOKS = {
    "GEN": "Gen", "LEV": "Lev", "NUM": "Num", "DEUT": "Deut", "JOSH": "Josh", "JUDG": "Judg", "1CHR": "1Chr",
    "2ESD": "Ezra", "EST": "Esth", "TOB": "Tob", "JDT": "Jdt", "1MACC": "1Macc", "4MACC": "4Macc", "ISA": "Isa",
    "JER": "Jer", "LAM": "Lam", "JOEL": "Joel", "OBAD": "Obad", "JONAH": "Jonah", "NAH": "Nah", "HAB": "Hab",
    "ZEPH": "Zeph", "HAG": "Hag", "ZECH": "Zech", "MAL": "Mal", "PS": "Ps", "PROV": "Prov", "ECCL": "Eccl",
    "CANT": "Song", "WIS": "Wis", "SIR": "Sir", "JOB": "Job",
}
# The book's number on codexsinaiticus.org is the one in the file's verse ids
NAMES = {"Gen": "Genesis", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy", "Josh": "Joshua", "Judg": "Judges",
         "1Chr": "1 Chronicles", "Ezra": "Ezra", "Neh": "Nehemiah", "Esth": "Esther", "Tob": "Tobit", "Jdt": "Judith",
         "1Macc": "1 Maccabees", "4Macc": "4 Maccabees", "Isa": "Isaiah", "Jer": "Jeremiah", "Lam": "Lamentations",
         "Joel": "Joel", "Obad": "Obadiah", "Jonah": "Jonah", "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah",
         "Hag": "Haggai", "Zech": "Zechariah", "Mal": "Malachi", "Ps": "Psalms", "Ps151": "Psalm 151", "Prov": "Proverbs",
         "Eccl": "Ecclesiastes", "Song": "Song of Songs", "Wis": "Wisdom", "Sir": "Sirach", "Job": "Job"}
PAGE = "https://www.codexsinaiticus.org/en/manuscript.aspx?book={}&chapter={}&lid=en&side=r&zoomSlider=0"
# A second copy of part of a book, kept apart in the file
SECOND = {"B70"}

DOT, BAR, DIAERESIS, LOW = "\u0323", "\u0305", "\u0308", "\u0332"
HANDS = {"firsthand": "first hand", "corr": "corrector", "unknown": "unnamed corrector"}
SKIP = {"note", "pb", "cb", "fw", "graphic", "ptr", "handShift"}


def marked(text, marks):
    """Each letter of `text` followed by the combining marks in force."""
    return "".join(ch if ch.isspace() else ch + marks for ch in text) if marks else text


def render(e, marks="", word=False):
    """The text inside one element, with the editorial signs. `word`: the element is, or is inside, a <w>, where a new
    line never parts the letters."""
    word = word or e.tag == "w"
    out = [marked(flat(e.text), marks)]
    glued = False  # just after the break inside a divided word: white space there is the file's layout
    for i, c in enumerate(e):
        piece = element(c, marks, word)
        tail = flat(c.tail)
        if c.tag == "lb" and (word or divided(e, i)):
            out = ["".join(out).rstrip()]
            glued = True
        if glued:
            piece, tail = piece.lstrip(), tail if piece.strip() else tail.lstrip()
            glued = not (piece or tail)
        out += [piece, marked(tail, marks)]
        # two words that the file writes against each other are still two words
        if not c.tail and c.tag in ("w", "app") and i + 1 < len(e) and e[i + 1].tag in ("w", "app"):
            out.append(" ")
    return "".join(out)


def divided(e, i):
    """Whether the line break e[i], which stands between elements, parts one word the file writes in two halves (n="16-1",
    n="16-2"). The file marks a few other breaks between two whole words as dividing a word; those stay two words."""
    return e[i].get("break") == "no" and i + 1 < len(e) and e[i + 1].get("n", "").endswith("-2")


def flat(s):
    return re.sub(r"\s+", " ", s or "")


def element(e, marks, word):
    tag = e.tag
    if tag in SKIP:
        return ""
    if tag == "lb":
        return "" if word else " "
    if tag == "seg":
        return "" if e.get("type") == "margin" else render(e, marks, word)
    if tag == "gap":
        return "⋯"
    if tag == "supplied":
        return f"[{render(e, marks, word)}]"
    if tag == "unclear":
        return render(e, marks + DOT, word)
    if tag == "hi":
        rend = e.get("rend", "")
        add = BAR if rend in ("overline", "ol2", "overline underline") else ""
        add += LOW if rend in ("underline", "overline underline") else ""
        add += DIAERESIS if rend == "joined-diaeresis" else ""
        if not add and rend != "red":
            raise ValueError(f"unknown rend {rend!r}")
        return render(e, marks + add, word)
    if tag == "ex":
        rend = e.get("rend")
        if rend in ("¯", "ϗ"):  # the sign the scribe wrote, in place of the letters it stands for
            return rend
        if rend:
            raise ValueError(f"unknown abbreviation {rend!r}")
        return f"({render(e, marks, word)})"
    if tag == "app":
        readings = []
        for r in e:
            if r.tag != "rdg":
                raise ValueError(f"<{r.tag}> inside <app>")
            hand = HANDS.get(r.get("hand"), r.get("hand"))
            readings.append(f"{hand}: {tidy(render(r, marks, word)) or 'nothing'}")
        return f"⟨{'; '.join(readings)}⟩"
    if tag in ("w", "pc", "abbr", "rdg"):
        return render(e, marks, word)
    raise ValueError(f"unknown element <{tag}>")


def tidy(s):
    return re.sub(r"\s+", " ", s).strip()


def parse(data):
    return ET.fromstring(re.sub(rb"<!DOCTYPE[^>]*>", b"", data))


def verses(root):
    """[(file book, book code, chapter, verse label, text)] in file order, for the books that are imported."""
    out = []
    for book in root.iter("div"):
        if book.get("type") != "book":
            continue
        _, number, _, code = book.get(XMLID).split("-", 3)
        if code not in BOOKS or int(number[1:]) > 32 and number not in SECOND:
            continue
        for ab in book.iter("ab"):
            ident = ab.get(XMLID)
            m = re.match(rf"V-{number}K(\d+)V", ident)
            if not m:
                raise ValueError(f"unexpected verse id {ident}")
            try:
                text = tidy(render(ab))
            except ValueError as e:
                raise ValueError(f"{ident}: {e}")
            if text:
                out.append((number, code, int(m[1]), ab.get("n"), text))
    return out


def place(moves, code, chapter, verse):
    """The English (book, chapter, verse) of a verse numbered as the Greek editions number it."""
    book = BOOKS[code]
    if book == "Ps" and chapter == 151:
        return "Ps151", 1, verse
    b, c, v = moves.get((book, chapter, verse), (book, chapter, verse))
    return b, c, max(v, 1)  # a Psalm title is shown with verse 1, as in the site's Septuagint texts


def links(rows):
    """One link per book to the Project's photographs, opening at the first chapter the manuscript has of it."""
    moves, first = versify.table("lxx"), {}
    for number, code, chapter, label, _ in rows:
        b = place(moves, code, chapter, int(re.match(r"\d+", label)[0]))[0]
        first.setdefault(b, (int(number[1:]) if number not in SECOND else None, chapter))
    return [{"name": f"{NAMES[b]}: photographs of the pages (codexsinaiticus.org)", "url": PAGE.format(n, c), "books": [b]}
            for b, (n, c) in first.items() if n is not None]


def assemble(rows):
    """{book: {(c, v): [[tag, text]]}}. The tag is the manuscript's number, with the Greek verse where it differs."""
    moves = versify.table("lxx")
    books = {}
    for number, code, chapter, label, text in rows:
        verse = int(re.match(r"\d+", label)[0])
        b, c, v = place(moves, code, chapter, verse)
        notes = []
        if number in SECOND:
            notes.append("second copy")
        if (c, str(v)) != (chapter, label):
            notes.append(f"Greek {chapter}:{label}")
        tag = f"01 ({', '.join(notes)})" if notes else "01"
        books.setdefault(b, {}).setdefault((c, v), []).append([tag, text])
    return books


def fetch():
    with tempfile.TemporaryDirectory() as t:
        pinned.clone(URL, COMMIT, t)
        RAW.mkdir(parents=True, exist_ok=True)
        with open(RAW / f"{FILE}.gz", "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as z:
            z.write((Path(t) / FILE).read_bytes())
        for name in ("license.md", "README.md", "XMLspecs_sinaiticus.pdf"):
            shutil.copyfile(Path(t) / name, RAW / name)
        (RAW / "COMMIT").write_text(COMMIT + "\n")


def convert():
    commit = (RAW / "COMMIT").read_text().strip()
    rows = verses(parse(gzip.decompress((RAW / f"{FILE}.gz").read_bytes())))
    books = assemble(rows)
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "readings").mkdir(parents=True)
    for book, vs in books.items():
        data = {f"{c}.{v}": vs[c, v] for c, v in sorted(vs)}
        (OUT / "readings" / f"{book}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "codex-sinaiticus-text", "type": "manuscript", "lang": "grc",
        "name": "Codex Sinaiticus (4th century): Old Testament, transcribed", "short": "Sinaiticus OT", "order": 0,
        "description": "The Greek Old Testament of Codex Sinaiticus, with the books of the Apocrypha, as transcribed by the Codex "
                       "Sinaiticus Project. Only the parts of the manuscript that survive are here. Its New Testament is under Early "
                       "manuscripts, as 01. Besides the signs listed below: letters in round brackets are left out by an abbreviation, "
                       "ϗ is the scribe's sign for καί, and correctors are named by the Project's letters (ca, cb2, S1 and so on).",
        "license": "CC BY-NC-SA 3.0 (non-commercial use only)", "license_url": "https://creativecommons.org/licenses/by-nc-sa/3.0/",
        "share_alike": True,
        "attribution": "Codex Sinaiticus by The Codex Sinaiticus Project (www.codexsinaiticus.org), transcription version 1.95, "
                       "CC BY-NC-SA 3.0. Changed here: the markup is shown as editorial signs, verses are given English numbers, "
                       "and page, column and line breaks and the margins are left out.",
        "source_url": URL, "commit": commit, "links": links(rows),
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(books)} books, {sum(map(len, books.values()))} verses, {len(rows)} readings")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
