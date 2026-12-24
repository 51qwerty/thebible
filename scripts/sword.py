#!/usr/bin/env python3
"""Works taken from CrossWire SWORD modules.

    python3 scripts/sword.py fetch    # download the modules (only what is missing) into sources/sword/
    python3 scripts/sword.py import   # write content/ from them

The module zips are kept in the repository, with their SHA-256 in config/sword.json: CrossWire replaces files in
place, so a changed download is refused. "Public domain" is CrossWire's statement about each module.
Standard library only.
"""
import collections
import hashlib
import html
import json
import re
import struct
import sys
import urllib.request
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import limits  # noqa: E402
from canon import NAMES, ORDER  # noqa: E402
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "sword"
PINS = ROOT / "config" / "sword.json"
BASE = "https://crosswire.org/ftpmirror/pub/sword/packages/rawzip"

ITEMS = {
    "torrey": ("Torrey", "lexicon", {
        "kind": "dictionary", "name": "Torrey's New Topical Textbook", "short": "Torrey", "order": 3,
        "description": "R. A. Torrey's topics (1897), each a list of points with the verses for them.",
        "caveat": "Torrey's headings state one position on some disputed matters (for example divorce and remarriage). "
                  "Read the passages themselves with what surrounds them, and ask your pastor.",
        "attribution": "R. A. Torrey. Digital text: Bible Foundation (bf.org), by way of CrossWire's Torrey module."}),
    "smith": ("Smith", "lexicon", {
        "kind": "dictionary", "name": "Smith's Bible Dictionary", "short": "Smith", "order": 4,
        "description": "William Smith's dictionary of Bible people, places and things (1884 edition).",
        "caveat": "Some Bible references in this digital copy point to the wrong verse. They are left as printed, and the "
                  "right reference follows in brackets, for example [corrected: 16:14,15].",
        "attribution": "Dr. William Smith. Digital text: CrossWire's Smith module."}),
    "clarke": ("Clarke", "commentary", {
        "name": "Adam Clarke: Commentary and Critical Notes", "short": "Clarke", "order": 2,
        "description": "Methodist commentary on the whole Bible (1810-1826).",
        "caveat": "Clarke affirmed the deity of Christ but rejected the doctrine of his eternal Sonship (see his note "
                  "on Luke 1:35), which the Nicene Creed teaches. Other Methodists of his day disputed him on it.",
        "attribution": "Adam Clarke. Digital text: Wikisource, by way of CrossWire's Clarke module."}),
    "keil-delitzsch": ("KD", "commentary", {
        "name": "Keil and Delitzsch: Commentary on the Old Testament", "short": "Keil & Delitzsch", "order": 4,
        "description": "The scholarly Lutheran commentary on all 39 books of the Old Testament, working from the Hebrew "
                       "(German 1864-1875, English translation from 1866).",
        "attribution": "C. F. Keil and F. Delitzsch. Digital text: Wikisource (public domain; transcription credit to its "
                       "contributors), by way of CrossWire's KD module."}),
    "treasury-of-david": ("TDavid", "commentary", {
        "name": "Spurgeon: The Treasury of David (Psalms)", "short": "Treasury of David", "order": 3,
        "description": "C. H. Spurgeon on every psalm (1869-1885): his exposition, with notes gathered from other writers "
                       "and hints for preachers folded beneath each verse. This digital text lacks the exposition of a few "
                       "verses, among them the first of Psalms 71, 110 and 119.",
        "attribution": "Charles H. Spurgeon. Digital text: archive.spurgeon.org (The Spurgeon Center), by way of "
                       "CrossWire's TDavid module."}),
}


def fetch(accept=False):
    RAW.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for module, _, _ in ITEMS.values():
        f = RAW / f"{module}.zip"
        if not f.exists():
            request = urllib.request.Request(f"{BASE}/{module}.zip", headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                f.write_bytes(r.read())
            print("  fetched", module)
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if module not in pins and not accept:
            sys.exit(f"{f.name}: no SHA-256 pinned in config/sword.json. Review the file, then run fetch --accept.")
        if pins.setdefault(module, digest) != digest:
            sys.exit(f"{f.name} differs from the SHA-256 in config/sword.json. Review it, then remove that line to accept it.")
    PINS.write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8")


class Module:
    def __init__(self, name):
        f = RAW / f"{name}.zip"
        if hashlib.sha256(f.read_bytes()).hexdigest() != json.loads(PINS.read_text(encoding="utf-8"))[name]:
            sys.exit(f"{f.name} differs from the SHA-256 in config/sword.json")
        self.zip = zipfile.ZipFile(f)

    def read(self, ending):
        return limits.member(self.zip, next(n for n in self.zip.namelist() if n.endswith(ending)))

    def dictionary(self):
        """A RawLD module: [(headword, markup)]."""
        index, data = self.read(".idx"), self.read(".dat")
        for offset, size in struct.iter_unpack("<IH", index):
            key, _, body = data[offset:offset + size].partition(b"\r\n")
            yield decode(key), decode(body)

    def verses(self, spans=False):
        """A zCom or zCom4 module compressed by book, KJV numbering: ((book, chapter, verse), markup). Chapter 0 and verse 0
        are introductions."""
        counts = kjv_counts()
        record = "<III" if re.search(rb"(?m)^ModDrv=zCom4\s*$", self.read(".conf")) else "<IIH"  # size of an entry's length
        for testament, books in (("ot", ORDER[:39]), ("nt", ORDER[39:66])):
            slots = [None, None]  # module and testament headings
            for b in books:
                slots.append((b, 0, 0))
                for c in range(1, max(c for x, c in counts if x == b) + 1):
                    slots.extend((b, c, v) for v in range(counts[(b, c)] + 1))
            sizes, data = self.read(f"{testament}.bzs"), self.read(f"{testament}.bzz")
            index = list(struct.iter_unpack(record, self.read(f"{testament}.bzv")))
            if len(index) != len(slots):
                sys.exit(f"sword: {testament} has {len(index)} entries where KJV numbering needs {len(slots)}")
            blocks = [limits.inflate(data[o:o + n]) if n else b"" for o, n, _ in struct.iter_unpack("<III", sizes)]
            # spans: KD records the length of only the first piece of each slot, with the next comments, unindexed,
            # following it in the block. An entry then runs to the next one, so that nothing is lost.
            sizes = whole_sizes(testament, blocks, index, 16 if record.endswith("H") else 32, spans)
            for ref, (block, start, size) in zip(slots, index):
                if ref and size:
                    yield ref, decode(blocks[block][start:start + sizes[(block, start)]])


def whole_sizes(testament, blocks, index, bits, spans=False):
    """{(block, start): length} of every entry. zCom stores a length in 16 bits, so a longer entry is recorded with what
    is left over; the rest of it lies before the next entry. Every byte of every block must belong to one entry."""
    entries = {}
    for block, start, size in index:
        if size:
            entries.setdefault(block, {})[start] = size
    out = {}
    for block, data in enumerate(blocks):
        starts = sorted(entries.get(block, {}))
        if not starts or starts[0]:
            if data:
                sys.exit(f"sword: {testament} block {block} has bytes that no entry claims")
            continue
        for start, end in zip(starts, starts[1:] + [len(data)]):
            size = entries[block][start]
            if spans and end - start >= size:
                out[(block, start)] = end - start
                continue
            if end - start < size or (end - start - size) % (1 << bits):
                sys.exit(f"sword: {testament} block {block} at {start}: {size} bytes recorded, {end - start} before the next entry")
            out[(block, start)] = end - start
    return out


def decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


# ---- references --------------------------------------------------------------------------------------------------
def _key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


BOOKS = {}
for _b in ORDER[:66]:
    _n = NAMES[_b] if isinstance(NAMES[_b], str) else NAMES[_b][0]
    BOOKS[_key(_n)] = BOOKS[_key(_b)] = _b
BOOKS.update({_key(k): v for k, v in {
    "Ge": "Gen", "Ex": "Exod", "Le": "Lev", "Nu": "Num", "De": "Deut", "Jos": "Josh", "Jud": "Judg", "Jg": "Judg", "Ru": "Ruth",
    "1Sa": "1Sam", "2Sa": "2Sam", "1Ki": "1Kgs", "2Ki": "2Kgs", "1Ch": "1Chr", "2Ch": "2Chr", "Ne": "Neh", "Es": "Esth", "Ezr": "Ezra",
    "Ps": "Ps", "Psalm": "Ps", "Pr": "Prov", "Ec": "Eccl", "So": "Song", "Song of Solomon": "Song", "Isa": "Isa", "Jer": "Jer",
    "La": "Lam", "Eze": "Ezek", "Da": "Dan", "Ho": "Hos", "Joe": "Joel", "Am": "Amos", "Ob": "Obad", "Jon": "Jonah", "Mic": "Mic",
    "Na": "Nah", "Hab": "Hab", "Zep": "Zeph", "Hag": "Hag", "Zec": "Zech", "Mal": "Mal", "Mt": "Matt", "Mr": "Mark", "Mk": "Mark",
    "Lu": "Luke", "Lk": "Luke", "Joh": "John", "Jn": "John", "Ac": "Acts", "Ro": "Rom", "1Co": "1Cor", "2Co": "2Cor", "Ga": "Gal",
    "Eph": "Eph", "Php": "Phil", "Col": "Col", "1Th": "1Thess", "2Th": "2Thess", "1Ti": "1Tim", "2Ti": "2Tim", "Tit": "Titus",
    "Phm": "Phlm", "Heb": "Heb", "Jas": "Jas", "1Pe": "1Pet", "2Pe": "2Pet", "1Jo": "1John", "2Jo": "2John", "3Jo": "3John",
    "1Jn": "1John", "2Jn": "2John", "3Jn": "3John", "Jude": "Jude", "Re": "Rev", "Canticles": "Song", "Revelations": "Rev",
}.items()})


def links(passage, counts, tally):
    """'Ps 46:5,7; 2Co 7:6' -> '{Ps.46.5|Ps 46:5}, {Ps.46.7|7}; {2Cor.7.6|2Co 7:6}'. What cannot be read stays text."""
    out, book, chapter = [], None, None
    for part in re.split(r"(\s*[;,]\s*)", " ".join(passage.replace("\xa0", " ").split())):
        m = re.fullmatch(r"((?:[1-3] ?)?[A-Za-z][A-Za-z .]*?)?\.?\s*(\d+)(?::(\d+))?(\s*-\s*(?:\d+:)?\d+)?", part)
        if not m:
            out.append(part)
            continue
        if m.group(1):
            book = BOOKS.get(_key(m.group(1)))
            chapter = None
        first, verse = int(m.group(2)), m.group(3) and int(m.group(3))
        if verse:
            chapter = first
        elif (book, 2) not in counts and book:  # "Jude 6" is a verse
            chapter, verse = 1, first
        elif not m.group(1) and out and re.search(r",\s*$", out[-1]) and chapter:  # "46:5,7"
            verse = first
        else:
            chapter = first
        if book and (book, chapter) in counts and (not verse or verse <= counts[(book, chapter)]):
            end = re.fullmatch(r"\s*-\s*(\d+)", m.group(4) or "")  # a range inside one chapter
            end = f"-{end.group(1)}" if verse and end and verse < int(end.group(1)) <= counts[(book, chapter)] else ""
            out.append("{%s.%s%s%s|%s}" % (book, chapter, f".{verse}" if verse else "", end, part))
            tally["linked"] += 1
        else:
            out.append(part)
            tally["left as text"] += 1
    return "".join(out)


# ---- the two kinds of work ---------------------------------------------------------------------------------------
SMALL = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "toward", "under", "with"}


def title_case(s):
    words = s.lower().split()
    return " ".join(w if i and w.strip(",.()") in SMALL else re.sub(r"[a-z]", lambda m: m.group().upper(), w, count=1)
                    for i, w in enumerate(words))


def entry_text(markup, counts, tally):
    if "<br" in markup:  # Torrey marks its own breaks; the other line ends are only source wrapping
        markup = markup.replace("\r", " ").replace("\n", " ")
    s = re.sub(r"<scripRef(?:\s+passage=\"([^\"]*)\")?[^>]*>(.*?)</scripRef>",
               lambda m: _ref(m.group(1), m.group(2), counts, tally), markup, flags=re.S)
    s = re.sub(r"<li[^>]*>", "\n\n• ", s)
    s = re.sub(r"<br\s*/?>|</?(?:p|ol|ul|div)\b[^>]*>", "\n", s)
    s = re.sub(r"</?i\b[^>]*>", "*", s)
    s = html.unescape(re.sub(r"<[^>]*>", "", s))
    return "\n".join(re.sub(r"^- ", "• ", x) for x in (" ".join(line.split()) for line in s.split("\n")) if x)


def _ref(passage, label, counts, tally):
    label = re.sub(r"<[^>]*>", "", re.sub(r"<br\s*/?>", " ", label))  # a line may break inside a reference
    label = " ".join(label.replace("\xa0", " ").split())
    if passage is None:  # Torrey: the text is the reference
        return links(label, counts, tally)
    tallied = collections.Counter()
    linked = links(passage, counts, tallied)  # Smith: the attribute carries the book, the text may not
    first = re.match(r"\{([^|}]+)\|", linked)  # if the first verse named does not exist, link nothing
    tally.update(tallied)
    return "{%s|%s}" % (first.group(1), label) if first else label


def errata(entries, rows):
    """The references listed in config/smith-errata.json stay as the module prints them, no longer linked, and the right
    reference follows as "[corrected: 16:14,15]" with the link. Each must be found, or the list is out of date."""
    for word, book, wrong, right in rows:
        (chapter, verses), (to, corrected) = wrong.split(":"), right.split(":")
        old = re.compile(r"\{%s\.%s(\.(?:%s)(?![0-9])[^|]*)\|([^{}]*)\}" % (book, chapter, "|".join(
            v.split("-")[0] for v in verses.split(","))))
        def fix(m):
            ref, label = m[1], re.sub(rf"(?<!\d){chapter}:", f"{to}:", m[2])
            if corrected != verses:  # the verse itself was wrong
                ref, label = f".{corrected}", re.sub(rf"(?<=:){verses}(?!\d)", corrected, label)
            if label == m[2]:  # a label without its chapter
                label = f"{to}:{corrected}"
            elif f"{to}:" in label:  # the printed reference just before it names the book
                label = label[label.index(f"{to}:"):]
            return "%s [corrected: {%s.%s%s|%s}]" % (m[2], book, to, ref, label)

        done = 0
        for e in entries:
            if e["word"] == word:
                e["definition"], n = old.subn(fix, e["definition"])
                done += n
        if not done:
            sys.exit(f"config/smith-errata.json: {word} {book} {wrong} is not in the module")


def distinct(entries):
    """Entries filed under the same letters become one, each marked with its own heading so they can be told apart."""
    groups = {}
    for e in entries:
        groups.setdefault(re.sub(r"[^a-z]", "", e["word"].lower()), []).append(e)
    return [g[0] if len(g) == 1 else {"word": g[0]["word"], "definition": "\n".join(
        f"*{e['word']}* ({i} of {len(g)} entries with this name)\n{e['definition']}" for i, e in enumerate(g, 1))}
        for g in groups.values()]


def dictionary(module):
    counts, tally = kjv_counts(), collections.Counter()
    out = []
    for key, markup in Module(module).dictionary():
        text = entry_text(markup, counts, tally)
        if key and text:
            out.append({"word": title_case(key), "definition": text})
    if module == "Smith":
        errata(out, json.loads((ROOT / "config" / "smith-errata.json").read_text(encoding="utf-8"))["errata"])
    out = distinct(out)
    return out, f"{len(out)} entries, references: {tally['linked']} linked, {tally['left as text']} left as text"


def _reference(m, counts):
    """<reference osisRef="Joh.3.8">Joh 3:8</reference>, with the module's own book codes -> {John.3.8|Joh 3:8}."""
    label = " ".join(re.sub(r"<[^>]*>", "", m[2]).split())
    parts = [x.split(".") for x in m[1].split("-")]
    book = BOOKS.get(_key(parts[0][0]))
    if not (label and book and all(len(p) in (2, 3) and all(n.isdigit() for n in p[1:]) for p in parts)):
        return label
    chapter, verse = int(parts[0][1]), int(parts[0][2]) if len(parts[0]) == 3 else 0
    if (book, chapter) not in counts or verse > counts[(book, chapter)]:
        return label
    end = parts[-1]
    last = verse and len(parts) == 2 and len(end) == 3 and BOOKS.get(_key(end[0])) == book and int(end[1]) == chapter
    ve = f"-{end[2]}" if last and verse < int(end[2]) <= counts[(book, chapter)] else ""
    return "{%s.%s%s%s|%s}" % (book, chapter, f".{verse}" if verse else "", ve, label.replace("|", "/"))


def plain(markup):
    markup = markup.replace("*", "\u2217")  # an asterisk in the source is a manuscript symbol, not emphasis
    # braces with a | would read as the references made below; other braces are the source's own and stay
    markup = re.sub(r"\{([^{}]*\|[^{}]*)\}", r"(\1)", markup)
    counts = kjv_counts()
    markup = re.sub(r"<reference\b[^>]*?osisRef=\"([^\"]*)\"[^>]*>(.*?)</reference>", lambda m: _reference(m, counts), markup,
                    flags=re.S)
    s = re.sub(r"<title\b[^>]*>(.*?)</title>", r"\n\n\1\n\n", markup, flags=re.S)
    s = re.sub(r"<div\b[^>]*x-p[^>]*>|<lb\s*/?>|<br\s*/?>|</?p\b[^>]*>|</?(?:row|table|list|item|l|lg)\b[^>]*>", "\n\n", s)
    s = re.sub(r"<hi type=\"italic\">(.*?)</hi>", r"*\1*", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]*>", "", s))
    return "\n\n".join(x for x in (" ".join(p.split()) for p in re.split(r"\n\s*\n", s)) if x)


def footnotes(markup):
    """(markup without its footnotes, [footnote text, ...]): a scholarly work sets its notes apart from the comment."""
    notes = [plain(n) for n in re.findall(r"<note\b[^>]*>(.*?)</note>", markup, flags=re.S)]
    return re.sub(r"<note\b[^>]*>.*?</note>", "", markup, flags=re.S), [n for n in notes if n]


def commentary(module):
    out = {}
    with_notes = module == "KD"  # Keil and Delitzsch: 8,000 footnotes of Hebrew and Greek detail
    marker = re.compile(r"<hi type=\"bold\">\s*Verses? [\d\s,\-]+</hi>")
    for (b, c, v), markup in Module(module).verses(spans=with_notes):
        chapter = out.setdefault(b, {}).setdefault(str(max(c, 1)), [])
        if not c or not v:
            markup, notes = footnotes(markup) if with_notes else (markup, [])
            text = plain(markup)
            if text:
                text += "".join(f"\n\nNote. {n}" for n in notes)
                chapter.append({"kind": "intro", "title": "Introduction to this " + ("chapter" if c else "book"), "text": text})
            continue
        notes = []
        if with_notes:
            markup, notes = footnotes(markup)
            markup = re.sub(r"^\s*<reference[^>]*>[^<]*</reference>\s*(?=<div)", "", markup)  # the verse label that heads each comment
        found = marker.search(markup)
        if found:  # anything before "Verse N" is a preface or chapter introduction filed with the first verse
            before, markup = plain(markup[:found.start()]), markup[found.end():]
            if before:
                chapter.append({"kind": "intro", "title": "Introduction", "text": before})
        text = plain(markup)
        if not text:
            continue
        if notes:
            text += "".join(f"\n\nNote. {n}" for n in notes)
        last = chapter[-1] if chapter else None
        if last and last.get("text") == text and "ve" in last:
            last["ve"] = v
        else:
            chapter.append({"vs": v, "ve": v, "text": text})
    out = {b: {c: e for c, e in chapters.items() if e} for b, chapters in out.items()}
    return out, f"{len(out)} books, {sum(map(len, out.values()))} chapters"


# The Treasury files each whole psalm in one block: sections under headings, verses marked at the start of paragraphs.
SECTIONS = (("EXPOSITION", None, "Exposition"), ("EXPLANATORY", "notes", "Explanatory notes and quaint sayings"),
            ("HINTS", "hints", "Hints to preachers"))
PROSE_IN_HEADING = re.compile(r"(?:HINTS|EXPOSITION)[A-Z ]*?\s*([*(].*[a-z].*)\Z", re.S)
VERSE = re.compile(r"^\*?(?:Verses|Verse|Vers|Ver)\b\.?\s*(\d+)((?:\s*(?:-|,|&|and|to)\s*\d+)*)")


def treasury(module):
    counts, out = kjv_counts(), {}
    preface = []
    for (b, c, v), markup in Module(module).verses():
        if b == "Ps" and not c and plain(markup):
            preface.append(plain(markup))
        if b != "Ps" or not c or not v:
            continue
        front, verses, section, current = [], {}, None, None  # verses: (first, section number, last) -> paragraphs
        pieces = re.split(r"<title\b[^>]*>(.*?)</title>", markup, flags=re.S)
        for heading, body in zip([""] + pieces[1::2], pieces[0::2]):
            name = plain(heading).upper()
            found = next((n for n, (start, _, _) in enumerate(SECTIONS) if name.startswith(start)), None)
            typed = PROSE_IN_HEADING.match(plain(heading))
            # prose typed inside the heading's own element; it is plain already, so it must not go through plain() again
            extra = typed.group(1).split("\n\n") if typed else []
            if found is not None:
                section = found
            elif name.startswith("WORKS") or (name and section is None):  # title, subject, division, list of books
                section = None
                front.append(plain(heading))
            elif name:  # a sub-heading inside a section
                body = heading + "\n\n" + body
            if found is not None or section is None:
                current = None
            for p in filter(None, extra + plain(body).split("\n\n")):
                if re.fullmatch(r"Psalms? \d+:\d+\u2217?", p):  # stray anchors in the source (plain() writes * as \u2217)
                    continue
                m = VERSE.match(p) if section is not None else None
                if m and (current[0] if current else 1) <= int(m.group(1)) <= counts[("Ps", c)]:
                    last = max([int(m.group(1))] + [int(x) for x in re.findall(r"\d+", m.group(2)) if int(x) <= counts[("Ps", c)]])
                    current = (int(m.group(1)), section, last)
                if current:
                    verses.setdefault(current, []).append(p)
                else:
                    front.append(p)
        entries = [{"kind": "intro", "title": "Overview", "text": "\n\n".join(front)}] if front else []
        for (first, n, last), paragraphs in sorted(verses.items()):
            _, kind, title = SECTIONS[n]
            entry = {"vs": first, "ve": last, "title": title, "text": "\n\n".join(paragraphs)}
            if kind:  # folded in the pane
                label = f"Verse {first}" if first == last else f"Verses {first}-{last}"
                entry.update(kind=kind, title=f"{label}: {title.lower()}")
            entries.append(entry)
        if entries:
            if preface:
                entries.insert(0, {"kind": "intro", "title": "Preface", "text": "\n\n".join(preface)})
                preface = []
            out.setdefault("Ps", {})[str(c)] = entries
    return out, f"{len(out.get('Ps', {}))} psalms, {sum(map(len, out.get('Ps', {}).values()))} entries"


def build():
    for item_id, (module, kind, meta) in ITEMS.items():
        convert = treasury if module == "TDavid" else commentary if kind == "commentary" else dictionary
        data, summary = convert(module)
        d = ROOT / "content" / kind / item_id
        d.mkdir(parents=True, exist_ok=True)
        file = f"{kind if kind == 'commentary' else 'dictionary'}.generated.json"
        full = {"id": item_id, "type": kind, "lang": "en", "license": "Public domain", **meta,
                "source": f"CrossWire SWORD module {module}", "source_url": f"{BASE}/{module}.zip", "file": file}
        if kind == "lexicon":
            full["index"] = True  # the viewer lists and searches headings, not only single words
        dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
        dump("meta.json", full)
        dump(file, data)
        print(f"  {item_id}: {summary}")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": lambda: fetch("--accept" in sys.argv), "import": build}.get(command, lambda: sys.exit(__doc__))()
