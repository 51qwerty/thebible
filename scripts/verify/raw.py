#!/usr/bin/env python3
"""Is content/ what sources/ says? (docs/DATA_VERIFICATION.md, stage S1.) Standard library only.

    python3 scripts/verify/raw.py             # every Bible listed in config/sources.json, and the SWORD works
    python3 scripts/verify/raw.py dra tftp    # some of them

This reads the files in sources/ with its own code. It imports nothing from the importers or from the build, so that a
wrong reading there shows up here. The differences it allows are listed in config/verify/rules.json.
"""
import collections
import csv
import hashlib
import html
import json
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path
from xml.parsers import expat

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import errata as corrections  # noqa: E402  only the list of corrections, which it holds content/ to

ROOT = Path(__file__).resolve().parent.parent.parent
RULES = json.loads((ROOT / "config" / "verify" / "rules.json").read_text(encoding="utf-8"))
BOOKS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam "
         "Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil "
         "Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev").split()
USFM = dict(zip(("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS "
                 "JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI "
                 "TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split(), BOOKS))
USFM.update(dict(p.split(":") for p in (
    "TOB:Tob JDT:Jdt ESG:AddEsth WIS:Wis SIR:Sir BAR:Bar LJE:EpJer S3Y:PrAzar SUS:Sus BEL:Bel 1MA:1Macc 2MA:2Macc 3MA:3Macc "
    "4MA:4Macc 1ES:1Esd 2ES:2Esd MAN:PrMan PS2:Ps151 DAG:DanGr").split()))
USFM.update(RULES["usfx"]["book_aliases"])
OTHER_BOOKS = set(USFM.values()) | {"EsthGr"}
MAQAF = "־"


def nsp(s):
    return " ".join(s.split())


def strongs(value):
    limit = RULES["strongs-limit"]
    return [f"{a.upper()}{int(n)}" for a, n in re.findall(r"\b([HGhg])\s*0*(\d+)", value or "") if 0 < int(n) <= limit[a.upper()]]


class Text:
    """Verses as the source has them: {(book, chapter, verse): [characters]}, their Strong's numbers, and faults."""

    def __init__(self):
        self.verses, self.ids, self.faults = collections.defaultdict(list), collections.defaultdict(list), []
        self.excluded = collections.Counter()
        self.cur = self.last = None

    def start(self, book, chapter, verse):
        self.cur = self.last = (book, chapter, verse) if book and chapter and verse > 0 else None
        if self.cur:
            self.add(" ")

    def add(self, s):
        if self.cur:
            self.verses[self.cur].append(s)

    def done(self):
        return {k: nsp("".join(v)) for k, v in self.verses.items()}


def files_of(path, tails):
    """(name, bytes) of the files with one of these endings in a file, a folder or a zip, in name order."""
    if path.is_dir():
        return [(f.name, f.read_bytes()) for f in sorted(path.rglob("*")) if f.is_file() and f.suffix.lower() in tails]
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            return [(n, z.read(n)) for n in sorted(z.namelist()) if n.lower().endswith(tails) and "__MACOSX" not in n
                    and not re.search(r"metadata|vernacular|booknames", n, re.I)]
    return [(path.name, path.read_bytes())]


def parse(path, start, end, data):
    p = expat.ParserCreate()
    p.buffer_text = True
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, data
    if path.suffix.lower() == ".zip":
        (_, raw), = files_of(path, (".xml",))
        p.Parse(raw, True)
        return
    with open(path, "rb") as f:
        p.ParseFile(f)


def read_xml(path, fmt, drop=()):
    """`drop` (USFX): the item's books.drop, elements such as "s" or paragraphs such as "p:sp" whose words are not verse text."""
    rules, t = RULES[fmt], Text()
    skip, block, headings = set(rules["skip"]), set(rules["block"]), set(rules["heading_elements"])
    stack = []  # (name, attributes, what it did)
    state = {"book": None, "chapter": 0, "skip": 0}
    jesus = set()

    def number(s):
        m = re.match(r"\d+", s or "")
        return int(m.group()) if m else 0

    def osis_ref(value):
        bits = (value or " ").split(" ")[0].split(".")
        return (bits[0], number(bits[1]), number(bits[2])) if len(bits) >= 3 else None

    def start(name, a):
        did = None
        if state["skip"] or name in skip:
            state["skip"] += 1
            stack.append((name, a, "skip"))
            return
        if fmt == "usfx":
            if name == "book":
                code = a.get("id", "").upper()
                state.update(book=USFM.get(code), chapter=0)
                t.cur = t.last = None
                if not state["book"] and code not in rules["not_scripture"]:
                    t.faults.append(f"book {code!r} is unknown")
            elif name == "c":
                state["chapter"] = number(a.get("id"))
                t.cur = t.last = None
            elif name == "v":
                t.start(state["book"], state["chapter"], number(a.get("id")))
            elif name == "ve":
                t.cur = None
        elif fmt == "osis":
            if name == "verse" and a.get("eID") and not a.get("osisID"):
                t.cur = None
            elif name == "verse":
                ref = osis_ref(a.get("osisID"))
                if ref and ref[0] not in BOOKS and ref[0] not in OTHER_BOOKS:
                    t.faults.append(f"book {ref[0]!r} is unknown")
                t.start(*ref) if ref else None
                did = None if a.get("sID") else "verse"
                if ref and not a.get("sID"):
                    t.last = t.cur
            elif name == "q" and a.get("who") == "Jesus":
                jesus.add(a.get("sID"))
        else:
            if name == "BIBLEBOOK":
                n = number(a.get("bnumber"))
                state.update(book=BOOKS[n - 1] if 0 < n <= 66 else None, chapter=0)
                if not state["book"]:
                    t.faults.append(f"book number {a.get('bnumber')!r} is unknown")
            elif name == "CHAPTER":
                state["chapter"] = number(a.get("cnumber"))
                t.last = None
            elif name == "VERS":
                t.start(state["book"], state["chapter"], number(a.get("vnumber")))
                did = "verse"
        if name in block:
            t.add(" ")
        ids = []
        if t.cur and not (drop and any(n in drop or f"{n}:{style(x)}" in drop for n, x in [(name, a), *((n, x) for n, x, _ in stack)])):
            if name == "w" and fmt == "usfx":
                ids = strongs(a.get("s") or a.get("strong") or a.get("lemma"))
            elif name == "w" and fmt == "osis" and "strong" in (a.get("lemma") or "").lower():
                ids = strongs(a.get("lemma"))
            elif name == "gr":
                ids = strongs(a.get("str"))
            t.ids[t.cur] += ids
        stack.append((name, a, did))

    def end(name):
        name, a, did = stack.pop()
        if did == "skip":
            state["skip"] -= 1
            return
        if name in block:
            t.add(" ")
        if did == "verse":
            t.cur = None
        elif did and did[0] == "resumed" and t.cur == did[1]:  # not if a verse began inside the paragraph
            t.cur = None

    def style(a):
        return a.get("sfm") or a.get("style") or ""

    def data(s):
        if state["skip"]:
            return
        if drop and any(n in drop or f"{n}:{style(a)}" in drop for n, a, _ in stack):
            t.add(" ")
            return
        if t.cur:
            # inside a verse an OSIS heading is kept only if it is part of the text ("canonical")
            if fmt == "osis" and any(n == "title" and a.get("canonical") != "true" for n, a, _ in stack):
                t.excluded["title inside a verse"] += len(s.split())
                return
            t.add(s)
            return
        if not s.strip():
            return
        for i, (name, a, did) in enumerate(stack):
            if (name in headings or (fmt == "usfx" and name == "p" and style(a) in rules["heading_paragraphs"])
                    or (fmt == "osis" and name == "p" and a.get("type") in rules["heading_paragraph_types"])):
                t.excluded[f"heading {name} {style(a)}".strip()] += len(s.split())
                return
        for i, (name, a, did) in enumerate(stack):
            if fmt == "usfx" and name == "p" and style(a) in rules["after_verse_paragraphs"] and t.last:
                t.cur = t.last
                stack[i] = (name, a, ("resumed", t.last))
                t.add(" " + s)
                return
        if state["book"] is None and fmt == "usfx":
            t.excluded["front matter"] += len(s.split())
            return
        if fmt == "usfx" and not t.last and not state["chapter"]:   # a book's introduction, before its first chapter
            t.excluded["book introduction"] += len(s.split())
            return
        t.faults.append(f"text outside any verse after {t.last or (state['book'], state['chapter'])}: {s.strip()[:50]!r} "
                        f"in {'/'.join(n for n, _, _ in stack[-3:])}")

    parse(path, start, end, data)
    return t


# ---- USX and USFM (written from the format descriptions, not from convert.py) -----------------------------------
HEADINGS = set("id ide usfm sts rem h h1 h2 h3 toc1 toc2 toc3 toca1 toca2 toca3 mt mt1 mt2 mt3 mt4 mte mte1 mte2 ms ms1 ms2 ms3 mr "
               "s s1 s2 s3 s4 s5 sr r sp qa cl cd cp periph lit imt imt1 imt2 is is1 is2 ip ipi im imi ipq imq ipr iq iq1 iq2 "
               "ili ili1 ili2 iot io io1 io2 io3 ior iex ib ie esb esbe".split())
NOTE_STYLES = {"f", "fe", "ef", "x", "ex", "fig", "va", "vp", "ca", "cp", "pro", "rq", "ior", "iqt", "fm"}  # fm: a footnote caller mark


def read_usfm(path):
    t = Text()
    for name, raw in files_of(path, (".usfm", ".sfm", ".ptx")):
        text = raw.decode("utf-8-sig")
        text = re.sub(r"\\(f|fe|ef|x|ex|fig|va|vp|ca|cp|pro|rq)\b.*?\\\1\*", "", text, flags=re.S)  # notes, number variants
        text = re.sub(r"\\\+?w\s([^\\|]*)(\|[^\\]*)?\\\+?w\*",                                   # words: the text; its numbers aside
                      lambda m: m[1] + "\x01" + " ".join(strongs(m[2] or "")) + "\x01", text)
        text = re.sub(r"\\[A-Za-z0-9-]+\s*(\|[^\\]*)?\\\*", "", text)                           # milestones
        book, chapter = None, 0
        for line in text.splitlines():
            m = re.match(r"\\(\+?[A-Za-z][A-Za-z0-9]*)\s?(.*)", line)
            if m and m[1] == "id":
                code = m[2].split()[0].upper() if m[2].split() else ""
                book = USFM.get(code)
                t.cur = t.last = None
                if not book and code not in RULES["usfx"]["not_scripture"]:
                    t.faults.append(f"{name}: book {code!r} is unknown")
                chapter = 0
                continue
            if m and m[1] in HEADINGS and m[1] != "id":
                continue
            if m and m[1] == "c":
                chapter = int(re.match(r"\s*(\d+)", m[2])[1])
                t.cur = t.last = None
                continue
            # verse markers can stand anywhere in a line
            for piece in re.split(r"(\\v\s+\S+)", line):
                v = re.match(r"\\v\s+(\d+)", piece)
                if v:
                    t.start(book, chapter, int(v[1]))
                else:
                    if t.cur:
                        t.ids[t.cur] += [n for g in re.findall(r"\x01([^\x01]*)\x01", piece) for n in g.split()]
                    t.add(" " + re.sub(r"\x01[^\x01]*\x01", "", re.sub(r"\\\+?[A-Za-z][A-Za-z0-9-]*(?:\*| ?)", "", piece)))
            t.add(" ")
    return t


def default_publication(path):
    """The book files a Digital Bible Library zip lists for its default publication, or None where it lists none."""
    if not zipfile.is_zipfile(path):
        return None
    with zipfile.ZipFile(path) as z:
        meta = z.read("metadata.xml").decode("utf-8-sig") if "metadata.xml" in z.namelist() else ""
    found = [p for p in re.findall(r"<publication\b[^>]*>.*?</publication>", meta, re.S) if 'default="true"' in p.split(">")[0]]
    return set(re.findall(r'<content\b[^>]*\bsrc="([^"]+)"', found[0])) or None if found else None


def read_usx(path):
    t = Text()
    listed = default_publication(path)
    for name, raw in [f for f in files_of(path, (".usx",)) if not listed or f[0] in listed]:
        state = {"book": None, "chapter": 0, "skip": 0, "heading": 0}
        stack = []

        def start(tag, a):
            if state["skip"] or tag in ("note", "figure", "ms", "optbreak") or (tag == "char" and a.get("style") in NOTE_STYLES):
                state["skip"] += 1
                stack.append("skip")
                return
            if tag == "para" and a.get("style") in HEADINGS:
                state["skip"] += 1
                stack.append("skip")
                return
            stack.append(tag)
            if tag == "book":
                code = a.get("code", "").upper()
                state.update(book=USFM.get(code), chapter=0)
                t.cur = t.last = None
                if not state["book"] and code not in RULES["usfx"]["not_scripture"]:
                    t.faults.append(f"{name}: book {code!r} is unknown")
                state["skip"] += 1
                stack[-1] = "skip"
            elif tag == "chapter":
                if a.get("number"):
                    state["chapter"] = int(re.match(r"\d+", a["number"])[0])
                t.cur = t.last = None if a.get("number") else t.cur
            elif tag == "verse":
                if a.get("eid"):
                    t.cur = None
                else:
                    t.start(state["book"], state["chapter"], int(re.match(r"\d+", a["number"])[0]))
            elif tag == "char" and a.get("style") == "w" and a.get("strong"):
                t.ids[t.cur] += strongs(a["strong"]) if t.cur else []
            elif tag == "para" and a.get("style") in ("lh", "lf") and t.cur is None and t.last:
                t.cur = t.last
                t.add(" ")
            elif tag in ("para", "row", "cell"):
                t.add(" ")

        def end(tag):
            what = stack.pop()
            if what == "skip":
                state["skip"] -= 1
            elif what in ("para", "row", "cell"):
                t.add(" ")

        def data(s):
            if not state["skip"]:
                t.add(s)

        p = expat.ParserCreate()
        p.buffer_text = True
        p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, data
        p.Parse(raw.lstrip(b"\xef\xbb\xbf"), True)
    return t


def read_json(path, fmt):
    t = Text()
    number = lambda n: BOOKS[n - 1] if 0 < n <= 66 else None  # noqa: E731
    if fmt == "fordham-json":
        for f in sorted(path.glob("[0-9][0-9]*-*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            book = number(int(d.get("number") or 0))
            book = book or d.get("abbreviation")
            for ch in d["chapters"]:
                for v in ch["verses"]:
                    if v.get("verse"):
                        t.start(book, int(ch["chapter"]), int(v["verse"]))
                        t.add(v.get("text") or "")
    else:
        for f in sorted(path.glob("*/*.json")):
            if not (f.parent.name.isdigit() and f.stem.isdigit()):
                continue
            book = number(int(f.parent.name))
            if not book:
                t.faults.append(f"book number {f.parent.name} is unknown")
                continue
            for v in json.loads(f.read_text(encoding="utf-8")):
                if v.get("verseId"):
                    t.start(book, int(v["chapterId"]), int(v["verseId"]))
                    t.add(v.get("text") or "")
    return t


# The 73 books of scrollmapper's Crampon file (the Vulgate's order, with the seven deuterocanonical books among the others),
# written out here and not taken from the importer
CRAMPON_ORDER = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Tob Jdt Esth 1Macc 2Macc Job Ps Prov Eccl "
                 "Song Wis Sir Isa Jer Lam Bar Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts "
                 "Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev").split()


# Files whose books are in an order of their own, by file name (two of them have 78 books), written out here too
_NT = BOOKS[39:]
FILE_ORDERS = {
    "CSlElizabeth": (BOOKS[:14] + ["PrMan", "Ezra", "Neh", "1Esd", "Tob", "Jdt"] + BOOKS[16:22] + ["Wis", "Sir", "Isa", "Jer", "Lam", "EpJer", "Bar"]
                     + BOOKS[25:39] + ["1Macc", "2Macc", "3Macc", "2Esd"] + _NT[:5] + _NT[19:26] + _NT[5:19] + _NT[26:]),
    "FinBiblia": (BOOKS[:39] + "Tob Jdt EsthGr Wis Sir Bar PrAzar Sus Bel 1Macc 2Macc 1Esd PrMan Ps151 3Macc 2Esd 4Macc".split() + _NT),
    "Wycliffe": (BOOKS[:16] + ["Tob", "Jdt"] + BOOKS[16:22] + ["Wis", "Sir"] + BOOKS[22:25] + ["Bar"] + BOOKS[25:39] + ["1Macc", "2Macc"]
                 + _NT + ["PrMan", "1Esd", "2Esd", "Ps151", "EpLao"]),
}


def read_scrollmapper(path):
    """scrollmapper/bible_databases: {"books": [{"name", "chapters": [{"chapter", "verses": [{"verse", "text"}]}]}]}.
    Books are taken by their place in the file, not by name (this reader is meant to catch a wrong name reading), and the
    file must have either the 66 books of the Protestant canon in order or the 73 of CRAMPON_ORDER. Brackets stay in the text."""
    t = Text()
    books = json.loads(path.read_text(encoding="utf-8"))["books"]
    order = FILE_ORDERS.get(path.stem) or {66: BOOKS, 73: CRAMPON_ORDER}.get(len(books))
    if not order or len(order) != len(books):
        t.faults.append(f"{len(books)} books in the file, which is not the number expected")
        return t
    for n, b in enumerate(books):
        for ch in b["chapters"]:
            for v in ch["verses"]:
                t.start(order[n], int(ch["chapter"]), int(v["verse"]))
                t.add(v.get("text") or "")
    return t


def read_morphgnt(path):
    t = Text()
    for f in sorted(path.glob("[0-9][0-9]-*-morphgnt.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            c = line.split()
            if c:
                key = (BOOKS[38 + int(c[0][:2])], int(c[0][2:4]), int(c[0][4:]))
                if t.cur != key:
                    t.start(*key)
                t.add(" " + c[3])
    return t


def read_morphhb(path):
    t = Text()
    marks = {"x-maqqef": MAQAF, "x-sof-pasuq": "׃", "x-paseq": " ׀"}
    for f in sorted(path.glob("*.xml")):
        if f.stem not in BOOKS:
            continue
        stack, word = [], []

        def start(name, a):
            stack.append((name, a))
            if name == "verse" and a.get("osisID"):
                b, c, v = a["osisID"].split(".")
                t.start(b, int(c), int(v))
            elif name == "w" and len(stack) > 1 and stack[-2][0] == "verse" and t.cur:
                word.clear()
                t.ids[t.cur] += strongs(" ".join("H" + n for n in re.findall(r"\d+", a.get("lemma", ""))))

        def end(name):
            nonlocal_name, a = stack.pop()
            if name == "w" and stack and stack[-1][0] == "verse":
                joined = "".join(word).replace("/", "").strip()
                t.add(("" if t.verses[t.cur][-1].endswith(MAQAF) else " ") + joined)
            elif name == "seg" and stack and stack[-1][0] == "verse" and a.get("type") in marks:
                t.add(marks[a["type"]])
            elif name == "verse":
                t.cur = None

        def data(s):
            if any(n == "w" for n, _ in stack) and not any(n == "note" for n, _ in stack):
                word.append(s)

        parse(f, start, end, data)
    return t


def read_nestle(path):
    t = Text()
    names = {"songofsolomon": "Song"}
    full = ("Matthew Mark Luke John Acts Romans 1Corinthians 2Corinthians Galatians Ephesians Philippians Colossians "
            "1Thessalonians 2Thessalonians 1Timothy 2Timothy Titus Philemon Hebrews James 1Peter 2Peter 1John 2John 3John "
            "Jude Revelation").split()
    names.update({n.lower(): BOOKS[39 + i] for i, n in enumerate(full)})
    names.update({b.lower(): b for b in BOOKS})
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        head = [h.strip().lower() for h in next(rows)]
        for r in rows:
            row = dict(zip(head, r))
            m = re.match(r"(.+?)\s+(\d+):(\d+)", row.get("bcv", ""))
            if not m:
                t.faults.append(f"row without a reference: {r[:2]}")
                continue
            book = names.get(m.group(1).replace(" ", "").lower())
            if not book:
                t.faults.append(f"book {m.group(1)!r} is unknown")
                continue
            key = (book, int(m.group(2)), int(m.group(3)))
            if t.cur != key:
                t.start(*key)
            t.add(" " + row.get("text", "").strip())
            t.ids[key] += strongs(" ".join("G" + n for n in re.findall(r"\d+", row.get("strongs", ""))))
    return t


# ---- comparison ------------------------------------------------------------------------------------------------
def content_verses(path):
    out = {}
    for b in json.loads(path.read_text(encoding="utf-8"))["books"]:
        for c in b["chapters"]:
            for v in c["verses"]:
                key = (b["osisID"], c["n"], v["n"])
                if key in out:
                    raise ValueError(f"{path}: {key} twice")
                out[key] = v
    return out


def spaces(s):
    """The positions, counted in other characters, that have a space before them."""
    out, n = set(), 0
    for ch in s:
        if ch == " ":
            out.add(n)
        else:
            n += 1
    return out


def compare(raw, content, errata, tally):
    faults = list(raw.faults)
    want = {k: v for k, v in raw.done().items() if any(c.isalnum() for c in v)}
    tally["verses without letters, not stored"] += len(raw.verses) - len(want)
    for ref, text in errata.items():
        b, c, v = ref.split(".")
        want[(b, int(c), int(v))] = text
    for key in sorted(want.keys() | content.keys()):
        name = "{}.{}.{}".format(*key)
        if key not in content:
            faults.append(f"{name} is missing from content/")
            continue
        if key not in want:
            faults.append(f"{name} is in content/ but not in the source")
            continue
        v, src = content[key], want[key]
        if "t" in v:
            if nsp(v["t"]) != src:
                faults.append(f"{name}: {_where(src, nsp(v['t']))}")
        else:
            tokens = v["w"]
            got = nsp("".join(t[0] + (t[1] if len(t) > 1 else "") + ("" if len(t) > 1 and t[1].endswith(MAQAF) else " ") for t in tokens))
            if got.replace(" ", "") != src.replace(" ", ""):
                faults.append(f"{name}: {_where(src, got)}")
                continue
            lost, added = spaces(src) - spaces(got), spaces(got) - spaces(src)
            tally["token separator spaces added"] += len(added)
            if lost:
                faults.append(f"{name}: a space of the source is gone: {_where(src, got)}")
        if name not in errata:
            have = [s for t in v.get("w", []) if len(t) > 2 for s in t[2].split()]
            # two tagged words that the source joins are one token, which lists a number once
            if raw.ids.get(key) and have != raw.ids[key] and list(dict.fromkeys(have)) != list(dict.fromkeys(raw.ids[key])):
                faults.append(f"{name}: Strong's numbers {have[:6]} for {raw.ids[key][:6]}")
    return faults


def _where(a, b):
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"source {a[max(0, i - 20):i + 20]!r}, content {b[max(0, i - 20):i + 20]!r}"


def bibles(ids, tally):
    reg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
    for frag in sorted((ROOT / "config" / "sources.d").glob("*.json")):   # the items of each import task (INFRA-02)
        part = json.loads(frag.read_text(encoding="utf-8"))
        reg["items"] += part if isinstance(part, list) else part.get("items", [])
    for it in reg["items"]:
        if it["type"] not in ("bible", "translation", "original") or not it.get("enabled", True) or ids and it["id"] not in ids:
            continue
        path = ROOT / "sources" / it["repo"] / ("" if it["path"] == "." else it["path"])
        fmt = it["format"]
        if it.get("sha256") and path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() != it["sha256"]:
            yield it["id"], 0, [f"{path.relative_to(ROOT)} is not the file whose SHA-256 is pinned in config/sources.json"]
            continue
        if fmt == "usfx-lxx":  # renumbered on import, so labels differ from the file; scripts/verify/lxx_greek.py compares it, in every build
            print(f"{it['id']:18} {'':6} see scripts/verify/lxx_greek.py")
            continue
        if fmt in ("usfx", "osis", "zefania"):
            raw = read_xml(path, fmt, (it.get("books") or {}).get("drop") or ())
        elif fmt in ("usx", "usfm"):
            raw = {"usx": read_usx, "usfm": read_usfm}[fmt](path)
        elif fmt in ("fordham-json", "freebible-json"):
            raw = read_json(path, fmt)
        elif fmt == "scrollmapper":
            raw = read_scrollmapper(path)
        else:
            raw = {"morphgnt": read_morphgnt, "morphhb": read_morphhb}[fmt](path)
        content = content_verses(ROOT / "content" / it["type"] / it["id"] / "text.generated.json")
        yield it["id"], len(content), compare(raw, content, corrections.verses("text/" + it["id"]), tally)
    path = ROOT / "content" / "original" / "nestle1904" / "text.json"
    source = ROOT / "sources" / "nestle1904" / "Nestle1904.csv"
    if source.exists() and (not ids or "nestle1904" in ids):
        content = content_verses(path)
        yield "nestle1904", len(content), compare(read_nestle(source), content, {}, tally)


# ---- SWORD modules ---------------------------------------------------------------------------------------------
def member(module, ending):
    pins = json.loads((ROOT / "config" / "sword.json").read_text(encoding="utf-8"))
    path = ROOT / "sources" / "sword" / f"{module}.zip"
    if hashlib.sha256(path.read_bytes()).hexdigest() != pins[module]:
        raise ValueError(f"{path.name} differs from config/sword.json")
    with zipfile.ZipFile(path) as z:
        return z.read(next(n for n in z.namelist() if n.endswith(ending)))


def decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def zcom(module, faults):
    """((book, chapter, verse), markup) of a zCom module. Every byte of every block must belong to an entry."""
    counts = json.loads((ROOT / "sources" / "versification" / "eng.json").read_text(encoding="utf-8"))["maxVerses"]
    codes = {book: code for code, book in USFM.items() if code in counts}
    wide = re.search(rb"(?m)^ModDrv=zCom4\s*$", member(module, ".conf"))
    for testament, books in (("ot", BOOKS[:39]), ("nt", BOOKS[39:])):
        slots = [None, None]
        for b in books:
            slots.append((b, 0, 0))
            verses = [int(n) for n in counts[codes[b]]]
            if b == "3John":
                verses = [14]
            if b == "Rev":
                verses[11] = 17
            for c, n in enumerate(verses, 1):
                slots += [(b, c, v) for v in range(n + 1)]
        index = list(struct.iter_unpack("<III" if wide else "<IIH", member(module, f"{testament}.bzv")))
        if len(index) != len(slots):
            faults.append(f"{testament}: {len(index)} index entries for {len(slots)} places")
        packed = member(module, f"{testament}.bzz")
        blocks = [zlib.decompressobj().decompress(packed[o:o + n], 1 << 28) if n else b""
                  for o, n, _ in struct.iter_unpack("<III", member(module, f"{testament}.bzs"))]
        starts = collections.defaultdict(set)
        for block, start, size in index:
            if size:
                starts[block].add(start)
        ends = {}
        for block, data in enumerate(blocks):
            order = sorted(starts[block])
            if data and (not order or order[0]):
                faults.append(f"{testament} block {block}: unclaimed bytes at its start")
            ends.update({(block, a): z for a, z in zip(order, order[1:] + [len(data)])})
        for ref, (block, start, size) in zip(slots, index):
            if ref and size:
                end = ends[(block, start)]
                extra = end - start - size
                if extra and (wide or extra % 65536):
                    faults.append(f"{ref}: {extra} bytes after the entry are unclaimed")
                yield ref, decode(blocks[block][start:end])


def bare(markup):
    markup = re.sub(r"<title\b[^>]*>|</title>|<br\s*/?>|<lb\s*/?>|</?(?:p|div|li|row|table|list|item|l|lg|ol|ul)\b[^>]*>", " ", markup)
    return html.unescape(re.sub(r"<[^>]*>", "", markup))


def unmarked(text):
    text = re.sub(r"\{[^|{}]*\|([^{}]*)\}", r"\1", text)
    return "".join(text.replace("*", "").replace("∗", "").replace("•", "").split())


def ascii_free(s):
    return "".join(s.replace("*", "").replace("∗", "").replace("•", "").split())


def commentary(tally):
    faults, want = [], collections.defaultdict(list)
    for (b, c, v), markup in zcom("Clarke", faults):
        if c and v:
            markup = re.sub(r"<hi type=\"bold\">\s*Verses? [\d\s,\-]+</hi>", " ", markup, count=1)
        s = ascii_free(bare(markup))
        chapter = want[(b, str(max(c, 1)))]
        if s and not (v and chapter and chapter[-1] == (True, s)):
            chapter.append((bool(v), s))
    data = json.loads((ROOT / "content" / "commentary" / "clarke" / "commentary.generated.json").read_text(encoding="utf-8"))
    got = {(b, c): "".join(unmarked(e["text"]) for e in entries) for b, chapters in data.items() for c, entries in chapters.items()}
    for key in sorted(set(got) | {k for k, v in want.items() if v}):
        a, z = "".join(s for _, s in want.get(key, [])), got.get(key, "")
        if a != z:
            faults.append(f"{key[0]} {key[1]}: {len(a)} characters in the source, {len(z)} in content/; {_where(a, z)}")
    yield "clarke", len(got), faults

    faults, want = [], collections.defaultdict(collections.Counter)
    headings = "|".join(re.escape(h) for h in RULES["sword"]["section-headings"])

    def words(s):
        return collections.Counter(re.findall(r"\w+", s))

    for (b, c, v), markup in zcom("TDavid", faults):
        if b != "Ps":
            continue
        markup = re.sub(r"(<title\b[^>]*>)(?:\s|<[^>]*>)*(?:%s)" % headings, r"\1 ", markup, flags=re.I)
        paragraphs = re.split(r"</?title\b[^>]*>|<div\b[^>]*x-p[^>]*>|<lb\s*/?>|<br\s*/?>|</?(?:p|row|table|list|item|l|lg)\b[^>]*>", markup)
        for p in map(nsp, map(bare, paragraphs)):
            if not re.fullmatch(r"Psalms? \d+:\d+\*?", p):  # stray anchors in the source
                want[str(c or 1)] += words(p)
    data = json.loads((ROOT / "content" / "commentary" / "treasury-of-david" / "commentary.generated.json").read_text(encoding="utf-8"))["Ps"]
    for c in sorted(set(data) | {c for c, w in want.items() if w}, key=int):
        got = collections.Counter()
        for e in data.get(c, []):
            got += words(re.sub(r"\{[^|{}]*\|([^{}]*)\}", r"\1", e["text"]).replace("*", " * ").replace(" * ", ""))
        lost, gained = want[c] - got, got - want[c]
        if lost or gained:
            faults.append(f"Ps {c}: words lost {dict(lost)}, gained {dict(gained)}")
    yield "treasury-of-david", len(data), faults


# the codes Smith's scripRef passages use for the books named in config/errata.tsv
SMITH_BOOKS = dict(zip("Gen Exod Num Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Isa Jer Amos Zech Matt Mark Luke Acts Rom".split(),
                       "ge ex nu jos jud ru 1sa 2sa 1ki 2ki 1ch 2ch ezr isa jer am zec mt mr lu ac ro".split()))


def smith_errata(word, body, rows, used):
    """The source's reference labels stay as printed; each one listed in config/errata.tsv is followed by the
    declared addition "[corrected: ...]". Anything else added or changed in content/ fails the comparison."""
    for n, (heading, book, wrong, right) in enumerate(rows):
        if heading.upper() != word.upper():
            continue
        (chapter, verses), (to, corrected) = wrong.split(":"), right.split(":")
        firsts = {v.split("-")[0] for v in verses.split(",")}

        def fix(m):
            if m[2] != chapter or m[3] not in firsts:
                return m[0]
            used.add(n)
            label = re.sub(rf"(?<!\d){chapter}:", f"{to}:", m[4])
            if corrected != verses:
                label = re.sub(rf"(?<=:){verses}(?!\d)", corrected, label)
            if label == m[4]:  # a label without its chapter
                label = f"{to}:{corrected}"
            elif f"{to}:" in label:
                label = label[label.index(f"{to}:"):]
            return f"{m[1]}{m[4]} [corrected: {label}]"

        body = re.sub(r'(<scripRef passage="%s (\d+):(\d+)[^"]*">)([^<]*)' % SMITH_BOOKS[book], fix, body)
    return body


def dictionaries(tally):
    errata = corrections.references()
    for item, module in (("torrey", "Torrey"), ("smith", "Smith")):
        idx, dat, faults = member(module, ".idx"), member(module, ".dat"), []
        want, used = [], set()
        for offset, size in struct.iter_unpack("<IH", idx):
            key, _, body = dat[offset:offset + size].partition(b"\r\n")
            body = re.sub(r"<br\s*/?>", " ", decode(body))
            if item == "smith":
                body = smith_errata(decode(key), body, errata, used)
            body = re.sub(r"(?:^|(?<=\n))\s*- ", "", body)
            s = ascii_free(bare(body))
            if key and s:
                want.append((decode(key), s))
        # entries filed under the same letters are one entry on the site, in source order, each under an added heading
        if item == "smith":
            faults += [f"config/errata.tsv: {e[0]} {e[1]} {e[2]} is not in the source"
                       for n, e in enumerate(errata) if n not in used]
        groups = {}
        for key, s in want:
            groups.setdefault(re.sub(r"[^a-z]", "", key.lower()), []).append((key, s))
        want = [(g[0][0], [s for _, s in g]) for g in groups.values()]
        data = json.loads((ROOT / "content" / "lexicon" / item / "dictionary.generated.json").read_text(encoding="utf-8"))
        if len(data) != len(want):
            faults.append(f"{len(want)} entries in the source, {len(data)} in content/")
        for (key, parts), e in zip(want, data):
            definition, a = e["definition"], "".join(parts)
            if len(parts) > 1:
                definition, n = re.subn(r"(?m)^\*[^*\n]+\* \(\d+ of %d entries with this name\)$" % len(parts), "", definition)
                if n != len(parts):
                    faults.append(f"{key}: {len(parts)} entries in the source, {n} headings in content/")
            z = unmarked(definition)
            if a.replace("-", "") != z.replace("-", ""):
                faults.append(f"{key}: {_where(a, z)}")
        yield item, len(data), faults


def main(ids):
    tally, failed = collections.Counter(), 0
    works = list(bibles(ids, tally))
    for make, names in ((commentary, {"clarke", "treasury-of-david"}), (dictionaries, {"torrey", "smith"})):
        if not ids or names & set(ids):
            works += list(make(tally))
    exceptions = json.loads((ROOT / "config" / "verify" / "exceptions.json").read_text(encoding="utf-8"))
    for item, n, faults in works:
        for e in (e for e in exceptions if e["item"] == item):
            found = [f for f in faults if re.search(e["match"], f)]
            faults = [f for f in faults if f not in found]
            if len(found) != e.get("count", 1):
                faults.append(f"exceptions.json: {e['match'][:40]!r} matched {len(found)} times, not {e.get('count', 1)}")
            tally["differences listed in exceptions.json"] += len(found)
        print(f"{item:18} {n:6} {'ok' if not faults else f'{len(faults)} DIFFERENCES'}")
        for f in faults[:6]:
            print("    ", f)
        failed += bool(faults)
    print(dict(tally))
    if failed:
        sys.exit(f"{failed} item(s) differ from their sources")


if __name__ == "__main__":
    main(sys.argv[1:])
