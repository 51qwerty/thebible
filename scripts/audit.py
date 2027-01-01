#!/usr/bin/env python3
"""Is what a reader sees the same, word for word and paragraph for paragraph, as the source? Standard library only.

    python3 scripts/build.py --strict                      # the audit reads the built site
    python3 scripts/audit.py                               # every work
    python3 scripts/audit.py kjv smith spurgeon            # some of them
    python3 scripts/audit.py new-id --source sources/new   # a new work, before it is listed in config/audit.json

    python3 scripts/audit.py --jobs 4                      # several works at once
    python3 scripts/audit.py --changed origin/main  # only what the commits since there can have changed
    python3 scripts/audit.py --update-baseline             # after reading the findings: record what is known

It changes nothing but, with --update-baseline, config/audit-baseline.tsv. Every run writes one file per work, plus
summary.tsv, to --report.

A work passes if what is shown is the source, or the source with a correction listed in config/errata.tsv. A listed
correction that no longer matches is a fault. Differences already known but not yet traced are held, exactly, in
config/audit-baseline.tsv; any change to them is a fault. Works the script cannot compare are named in config/audit.json
("not_checked") and reported as NOT CHECKED, never as passing.

The question asked of each piece of displayed text (a verse, or a paragraph of anything else) is: do these characters
stand, unbroken, somewhere in the source files? And the other way round: which stretches of the source are shown nowhere?
It needs no knowledge of a source's layout, so a new source needs only its files named. Docs: docs/SOURCE_AUDIT.md.
"""
import argparse
import bisect
import collections
import contextlib
import copy
import csv
import gzip
import hashlib
import html
import io
import json
import multiprocessing
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import zlib
from html.parser import HTMLParser
from pathlib import Path
from xml.parsers import expat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import raw  # noqa: E402  the independent verse readers; nothing here comes from an importer or the build
sys.path.insert(0, str(ROOT / "scripts"))
import errata as corrections  # noqa: E402  the listed corrections, which are data, not an importer

PARA, SEP = "\x02", "\x03"  # a paragraph break; the end of a file or entry, which no match may cross
# a list of the Hebrew letters that heads Psalm 119's stanzas in some files: a heading, not a Psalm's title
ALPHABET = re.compile(r"(?i)^(ALEPH|ÁLEFE|アレフ|आलेफ)")
GRAM, STEP = 16, 8
KEY = 48  # characters of each word start that the index of a large source is sorted by
LARGE, SCANS = 3_000_000, 3000  # a source this long is indexed, and then read from end to end only this many times
LIST_HYPHEN = re.compile(r"^\s*-\s+")
# Characters that differ in looks, not in words: kinds of quotation mark and dash, the old long s, and the Windows-1252
# bytes some files hold in place of punctuation. One for one, so that places in the text stay where they are.
FORMATTING = {**{c: "'" for c in "`\u00b4\u2018\u2019\u201a\u2032\x91\x92"}, **{c: '"' for c in "\u201c\u201d\u201e\u00ab\u00bb\x93\x94"},
              **{c: "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2015\x96\x97"}, "\u017f": "s", "{": "(", "}": ")"}
DECORATION = str.maketrans("", "", "*∗•")  # the site's *italics* and bullets; removed from both sides
NOTE_TAGS = {"note", "footnote", "f", "x", "fn", "rdg"}
HIDDEN_TAGS = {"script", "style", "teiheader", "header", "status"}  # not "head": in TEI that is a heading
BLOCK_TAGS = set("p div l lg lb br li item list table tr row cell td th h1 h2 h3 h4 h5 h6 title sense entry entryfree "
                 "blockquote sp speaker ab cit section chapter book verse note def glossary dt dd".split())


# ---- the source, as one long string -----------------------------------------------------------------------------
class Extra(str):
    """Text a source holds aside (attribute values): it may be shown, but is not missed if it is not."""


class Stream:
    """The source's characters without white space, and where it had spaces and paragraph breaks."""

    def __init__(self, segments):
        out, spaces, breaks, n = [], set(), {0}, 0
        counted = None
        for seg in sorted(segments, key=lambda x: isinstance(x, Extra)):
            if isinstance(seg, Extra) and counted is None:
                counted = n
            for i, para in enumerate(seg.split(PARA)):
                if i:
                    breaks.add(n)
                for j, word in enumerate(LIST_HYPHEN.sub("", para.translate(DECORATION)).split()):
                    if j:
                        spaces.add(n)
                    out.append(word)
                    n += len(word)
                spaces.add(n)
            out.append(SEP)
            n += 1
            breaks.add(n - 1)
            breaks.add(n)
        self.text = "".join(out)
        self.counted = n if counted is None else counted
        self.spaces, self.breaks = spaces, sorted(breaks)
        self.covered = []
        self.grams = self.starts = None
        self.scans = SCANS if len(self.text) > LARGE else float("inf")

    def alike(self, table):
        """The same text with characters that only look different made one."""
        twin = copy.copy(self)  # the same places, spaces, paragraphs and list of what has been shown
        twin.text, twin.grams, twin.starts = self.text.translate(table), None, None
        return twin

    def find(self, s, cursor):
        at = self.text.find(s, cursor, cursor + 200_000 + len(s))
        if at >= 0:
            return at
        if len(self.text) > LARGE:
            at = self.at_word_start(s)
            if at >= 0:
                return at
        if self.scans <= 0 or not self.maybe(s):
            return -1
        self.scans -= 1  # it may begin in the middle of a word of the source, which the index does not hold
        return self.text.find(s)

    def near(self, s):
        """The place in the index of word starts (sorted by what follows) where `s` would stand."""
        if self.starts is None:
            text = self.text
            self.starts = sorted((self.spaces | set(self.breaks)) - {len(text)}, key=lambda p: text[p:p + KEY])
        return bisect.bisect_left(self.starts, s[:KEY], key=lambda p: self.text[p:p + KEY])

    def at_word_start(self, s):
        i, head = self.near(s), s[:KEY]
        for p in self.starts[i:i + 2000]:
            if not self.text.startswith(head, p):
                break
            if self.text.startswith(s, p):
                return p
        return -1

    def maybe(self, s):
        """False if `s` is certainly nowhere in the text, without reading the whole of it (which is slow, over and over,
        for a large source). Every occurrence of a long enough string holds one of the pieces noted here."""
        if len(s) < GRAM + STEP - 1:
            return True
        if self.grams is None:
            self.grams = {hash(self.text[i:i + GRAM]) for i in range(0, len(self.text) - GRAM + 1, STEP)}
        return any(hash(s[i:i + GRAM]) in self.grams for i in range(STEP))

    def longest_prefix(self, s):
        if len(self.text) > LARGE:  # the closest match that begins a word
            i = self.near(s)
            best = (0, 0)
            for p in self.starts[max(0, i - 3):i + 3]:
                n = 0
                while n < len(s) and self.text[p + n:p + n + 1] == s[n]:
                    n += 1
                best = max(best, (n, p))
            return best
        low, high, at = 0, len(s), 0
        while low < high:
            mid = (low + high + 1) // 2
            i = self.text.find(s[:mid]) if self.maybe(s[:mid]) else -1
            if i >= 0:
                low, at = mid, i
            else:
                high = mid - 1
        return low, at

    def breaks_inside(self, a, z):
        return bisect.bisect_left(self.breaks, z) - bisect.bisect_right(self.breaks, a)

    def break_at(self, a):
        i = bisect.bisect_left(self.breaks, a)
        return i < len(self.breaks) and self.breaks[i] == a

    def unshown(self):
        """(start, end) of the stretches of the source that no displayed text matched."""
        at = 0
        for a, z in sorted(self.covered):
            if a > at:
                yield at, a
            at = max(at, z)
        if at < self.counted:
            yield at, self.counted


# ---- readers, by kind of file -----------------------------------------------------------------------------------
class Out:
    def __init__(self):
        self.main, self.notes, self.depth, self.attributes = [], [], 0, []  # notes are kept apart, so that they never split a sentence

    def add(self, s):
        (self.notes if self.depth else self.main).append(s)

    def segments(self):
        extra = [Extra(PARA.join(self.attributes))] if self.attributes else []
        return ["".join(self.main)] + (["".join(self.notes)] if self.notes else []) + extra


BETA = dict(zip("abgdezhqiklmncoprstufxyw", "αβγδεζηθικλμνξοπρστυφχψω"))
BETA["v"] = "ϝ"
MARKS = {")": "\u0313", "(": "\u0314", "/": "\u0301", "\\": "\u0300", "=": "\u0342", "|": "\u0345", "+": "\u0308", "_": "\u0304", "^": "\u0306"}


def greek(text):
    """Beta code, as the Perseus files write Greek, to Unicode. Written apart from scripts/lsj.py, which it checks."""
    def letter(m):
        capital, before, c, variant, after = m.groups()
        out = BETA[c.lower()]
        if c.lower() == "s":
            out = {"1": "σ", "2": "ς", "3": "ϲ"}.get(variant) or ("σ" if re.match(r"[a-zA-Z*]|'", m.string[m.end():]) else "ς")
            variant = ""
        return unicodedata.normalize("NFC", (out.upper() if capital else out) + "".join(MARKS[x] for x in before + after)) + (variant or "")
    return re.sub(r"(\*?)([()/\\=|+_^]*)([a-zA-Z])([123]?)([()/\\=|+_^]*)", lambda m: letter(m) if m[3].lower() in BETA else m[0], text)


def read_xml(data, numbered=None, betacode=False):
    """`numbered` {tag: [attribute, format]}: a number the file holds in an attribute and the site prints as text."""
    out, stack, numbered = Out(), [], numbered or {}
    greekness = []  # for each open element, whether it says its words are Greek

    def start(name, a):
        tag = name.split(":")[-1].lower()
        kind = "hidden" if tag in HIDDEN_TAGS or a.get("ref") == "char:EOLhyphen" else "note" if tag in NOTE_TAGS else "block" if tag in BLOCK_TAGS else ""
        stack.append(kind)
        greekness.append(a.get("lang") == "greek" if "lang" in a else bool(greekness and greekness[-1]))
        out.attributes.extend(v for v in a.values() if v)
        if kind == "note":
            out.depth += 1
            out.add(PARA)
        elif kind == "block":
            out.add(PARA)
        if tag in numbered and a.get(numbered[tag][0]):
            out.add(numbered[tag][1].format(a[numbered[tag][0]]) + " ")

    def end(name):
        kind = stack.pop()
        greekness.pop()
        if kind == "note":
            out.add(PARA)
            out.depth -= 1
        elif kind == "block":
            out.add(PARA)

    def chars(s):
        if "hidden" not in stack:
            if betacode and any(greekness):
                s = greek(s)
            out.add(s.replace("\n", " "))

    p = expat.ParserCreate()
    p.buffer_text = True
    p.UseForeignDTD(True)  # named entities that the file does not declare are skipped instead of stopping the parse
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, chars

    def skipped(name, is_param):
        chars(html.unescape(f"&{name};"))

    p.SkippedEntityHandler = skipped
    try:
        p.Parse(data, True)
    except expat.ExpatError:
        return read_html(data)  # ill-formed markup: read it the forgiving way
    return out.segments()


class _Html(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.hidden, self.open = Out(), 0, []

    def handle_starttag(self, tag, attrs):
        self.out.attributes.extend(v for _, v in attrs if v)
        if tag in ("sup", "i") or tag in NOTE_TAGS:
            # <sup> alone may be a fraction or a figure letter; only a footnote's class makes it a note
            note = tag in NOTE_TAGS or "footnote" in (dict(attrs).get("class") or "")
            self.open.append((tag, note))
            self.out.depth += note
            if note:
                self.out.add(PARA)
        if tag in ("script", "style", "head"):
            self.hidden += 1
        elif tag in BLOCK_TAGS:
            self.out.add(PARA)

    def handle_endtag(self, tag):
        if self.open and self.open[-1][0] == tag:
            note = self.open.pop()[1]
            if note:
                self.out.add(PARA)
                self.out.depth -= 1
        if tag in ("script", "style", "head"):
            self.hidden -= 1
        elif tag in BLOCK_TAGS:
            self.out.add(PARA)

    def handle_data(self, s):
        if not self.hidden:
            self.out.add(s.replace("\n", " "))


def decode(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def read_html(data):
    p = _Html()
    p.feed(decode(data))
    p.close()
    return p.out.segments()


def read_text(data):
    """Plain text: a blank line ends a paragraph, a single line end is a space."""
    return [re.sub(r"\n[ \t\r]*\n\s*", PARA, decode(data))]


def read_wiki(data):
    """Wikisource wikitext: a blank line or a heading ends a paragraph; the header template and links are markup."""
    text = decode(data)
    text = text[re.search(r"(?m)^=+ *\d", text).start():]
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"''\(?\[\[:la:[^\]]*\]\]\)?''\)?|\[\[(?:Category|[a-z]{2}):[^\]]*\]\]", "", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text).replace("''", "")
    text = re.sub(r"(?m)^=+ *(.*?) *=+[ \t]*$", r"\n\1\n", text)
    return [re.sub(r"\n[ \t\r]*\n\s*", PARA, text)]


def unmarkdown(s):
    s = re.sub(r"<br\s*/?>", PARA, s)
    s = re.sub(r"(?<!<)</?[A-Za-z!][^>]*>(?!>)", "", s)  # tags only: "<<A printed note.>>" is text
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(rf"(?m)^({PARA}?)[ \t]*(#{{1,6}}|>+|[-+](?=\s))[ \t]*", r"\1", s)  # also after a broken line
    s = re.sub(r"(?<![\w_])_(?=[^_\s])(.+?)(?<=[^_\s])_(?![\w_])", r"\1", s)
    return html.unescape(re.sub(r"\\([\\`*_{}\[\]()#+\-.!>])", r"\1", s))


def read_markdown(data):
    text = re.sub(r"\A---\n.*?\n---\n", "", decode(data), flags=re.S)
    text = re.sub(r"(  |\\)\r?\n", "\n" + PARA, text)  # a line that ends with two spaces or a backslash is broken there
    blocks = re.split(r"\n[ \t\r]*(?:>[ \t]*)*\n|\n(?=#)|(?<=\n)(?=[ \t]*(?:[-*+]|\d+\.) )", text)
    return [PARA.join(unmarkdown(b) for b in blocks)]


def strings_of(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings_of(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings_of(v)


def markup_string(s):
    if re.search(r"<[a-zA-Z/][^<>]*>|&#?\w+;", s):
        return PARA.join(read_html(s.encode("utf-8")))
    return s.replace("\n", PARA)


def read_json(data, lines=False):
    text = decode(data)
    values = [json.loads(x) for x in text.splitlines() if x.strip()] if lines else [json.loads(text)]
    return [PARA.join(markup_string(s) for s in strings_of(values))]


def read_table(data, suffix):
    csv.field_size_limit(10 ** 9)
    text = decode(data)
    if suffix == "tsv":  # quotation marks are part of the text
        rows = csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE)
    else:
        rows = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in text.split("\n", 1)[0] else ",")
    return [PARA.join(markup_string(cell.replace("\\n", "\n")) for row in rows for cell in row)]


def read_usfm(data):
    text = decode(data)
    text = re.sub(r"\\(f|fe|x|ef|ex|fig)\b.*?\\\1\*", "", text, flags=re.S)
    text = re.sub(r"\|[^\\]*(?=\\\+?\w+\*)", "", text)
    text = re.sub(r"(?m)^\\(id|ide|usfm|rem|h|toc\d)\b.*$", "", text)
    text = re.sub(r"(?m)^\\(p|m|q\d?|s\d?|mt\d?|li\d?|pi\d?|nb|b|d|c)\b", PARA, text)
    return [re.sub(r"\\[cv]\s+\S+|\\\+?[A-Za-z]+\d?\*?", " ", text).replace("\n", " ")]


def read_sword(z):
    """A CrossWire module: every entry, whatever the driver."""
    names = z.namelist()
    conf = decode(z.read(next(n for n in names if n.endswith(".conf"))))
    driver = re.search(r"(?m)^ModDrv=(\w+)", conf).group(1).lower()
    member = lambda end: z.read(next(n for n in names if n.endswith(end)))  # noqa: E731
    entries = []
    if driver.startswith("zcom"):
        for t in ("ot", "nt"):
            packed = member(f"{t}.bzz")
            for o, n, _ in struct.iter_unpack("<III", member(f"{t}.bzs")):
                if n:
                    entries.append(zlib.decompressobj().decompress(packed[o:o + n]))
    elif driver.startswith("rawld"):
        dat = member(".dat")
        for o, n in struct.iter_unpack("<II" if driver == "rawld4" else "<IH", member(".idx")):
            entries.append(dat[o:o + n].partition(b"\r\n")[2])
    elif driver == "zld":
        dat, packed = member(".dat"), member(".zdt")
        blocks = [zlib.decompressobj().decompress(packed[o:o + n]) for o, n in struct.iter_unpack("<II", member(".zdx"))]
        for o, n in struct.iter_unpack("<II", member(".idx")):
            key, _, tail = dat[o:o + n].partition(b"\r\n")
            if len(tail) >= 8:
                b, e = struct.unpack("<II", tail[:8])
                if b >= len(blocks) or 4 + 8 * e + 8 > len(blocks[b]):
                    continue  # a link to another entry, which has no text of its own
                start, size = struct.unpack_from("<II", blocks[b], 4 + 8 * e)
                entries.append(blocks[b][start:start + size].rstrip(b"\0"))
    else:
        raise ValueError(f"SWORD driver {driver} is not read yet")
    out = []
    for e in entries:
        markup = decode(e)
        # CrossWire writes a list item as a line that opens with a hyphen, which the site shows as a bullet
        out += [type(seg)(re.sub(r"(^|\x02)(\s*)-(?=\w)", r"\1\2", seg)) for seg in read_xml(f"<module>{markup}</module>".encode("utf-8"))]
    return out


def read_bytes(name, data, numbered=None, betacode=False):
    low = name.lower()
    if low.endswith(".gz"):
        return read_bytes(low[:-3], gzip.decompress(data), numbered, betacode)
    if low.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if any(n.endswith(".conf") and "mods.d" in n for n in z.namelist()):
                return read_sword(z)
            return [s for n in sorted(z.namelist()) if not n.endswith("/") and "__MACOSX" not in n for s in read_bytes(n, z.read(n), numbered, betacode)]
    suffix = low.rsplit(".", 1)[-1]
    if suffix in ("xml", "usx", "tei", "osis", "thml"):
        return read_xml(data, numbered, betacode)
    if suffix in ("htm", "html", "xhtml"):
        return read_html(data)
    if suffix in ("md", "markdown"):
        return read_markdown(data)
    if suffix == "wiki":
        return read_wiki(data)
    if suffix in ("json", "jsonl"):
        return read_json(data, suffix == "jsonl")
    if suffix in ("tsv", "csv"):
        return read_table(data, suffix)
    if suffix in ("usfm", "sfm", "ptx"):
        return read_usfm(data)
    if suffix == "js":
        text = decode(data)
        return read_json(text[text.index("{"):text.rindex("}") + 1].encode("utf-8"))
    return read_text(data)


def read_sources(patterns, numbered=None, betacode=False):
    files = []
    for pattern in patterns:
        found = sorted(ROOT.glob(pattern)) if any(c in pattern for c in "*?[") else [ROOT / pattern]
        for f in found:
            files += sorted(p for p in f.rglob("*") if p.is_file()) if f.is_dir() else [f]
    files = [f for f in files if f.exists() and not re.match(r"(?i)(license|readme|sha256sums|source\.txt|commit$)", f.name)]
    if not files:
        raise FileNotFoundError(f"no source files at {', '.join(patterns)}")
    return [s for f in files for s in read_bytes(f.name, f.read_bytes(), numbered, betacode)]


def bible_sources(item, verses_out=None):
    """The verses of a Bible listed in config/sources.json, through the readers of scripts/verify/raw.py. None if it has
    no reader there (the generic readers above are used instead)."""
    path = ROOT / "sources" / item["repo"] / ("" if item["path"] == "." else item["path"])
    fmt = item["format"]
    if fmt in ("usfx", "osis", "zefania"):
        text = raw.read_xml(path, fmt, (item.get("books") or {}).get("drop") or ())
    elif fmt in ("usx", "usfm"):
        text = {"usx": raw.read_usx, "usfm": raw.read_usfm}[fmt](path)
    elif fmt in ("fordham-json", "freebible-json"):
        text = raw.read_json(path, fmt)
    elif fmt in ("scrollmapper", "morphgnt", "morphhb"):
        text = {"scrollmapper": raw.read_scrollmapper, "morphgnt": raw.read_morphgnt, "morphhb": raw.read_morphhb}[fmt](path)
    else:
        return None
    verses = dict(text.done())
    if verses_out is not None:
        verses_out.update({f"{b}.{c}.{v}": text for (b, c, v), text in verses.items()})
    if fmt == "freebible-json":  # one file per chapter, which read in the order 1, 10, 11 ... 2: put them by number
        verses = dict(sorted(verses.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])))
    # one segment for the whole text, so that verses the build splits or joins are still found
    return [PARA.join(v for v in verses.values() if any(c.isalnum() for c in v))]


# ---- what the reader sees, from the built site ------------------------------------------------------------------
def load(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.name.endswith(".gz") else data)


def natural(path):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(path))]


def files(folder, pattern="**/*.json*"):
    return sorted((p for p in folder.glob(pattern) if p.is_file()), key=natural)


def plain(s):
    """Takes off the marks the site adds around the source's words: {ref|label} links, ## headings, - list items."""
    s = re.sub(r"\{img\|data:image/png;base64,[A-Za-z0-9+/]+=*\}", "", s)  # a small picture the source holds (Swete)
    s = re.sub(r"\{[\^_]\|([^{}]*)\}", r"\1", s)  # raised or lowered letters: the words stay
    s = re.sub(r"\{[^|{}]*\|([^{}]*)\}", r"\1", s)
    return re.sub(r"(?m)^[ \t]*(#{1,6}|-)[ \t]+", "", s)


def paragraphs(ref, value):
    for i, p in enumerate(x for x in plain(value).split("\n") if x.strip()):
        yield f"{ref} ¶{i + 1}", p


def verse_text(v):
    if isinstance(v, str):
        return v
    return "".join(t[0] + (t[1] if len(t) > 1 else "") + ("" if len(t) > 1 and t[1].endswith(raw.MAQAF) else " ") for t in v)


ELEMENTS = {"s", "p", "q", "h", "i", "b", "l", "lg", "m", "br", "note", "del", "gap", "list", "item", "block", "table", "tr", "td", "sup"}


def pieces(nodes):
    """The words of a background text's node tree, as ("text" | "note" | "break", words). An element is a list that starts
    with its name; its words are in the list at its end. Headings and paragraphs come out as their own pieces."""
    for node in nodes:
        if isinstance(node, str):
            yield "text", node
            continue
        name = node[0] if node and isinstance(node[0], str) else None
        if name == "t" and len(node) == 2 and isinstance(node[1], str):
            continue  # a division of the printed work, to jump to: it prints nothing
        if name == "r" and len(node) == 3 and isinstance(node[2], list):
            yield from pieces(node[2])  # a Scripture reference: ["r", where it leads, the source's own words]
            continue
        element = name in ELEMENTS and (len(node) == 1 or name in ("m", "gap") or isinstance(node[-1], list))
        if not element:
            yield from pieces(node)
        elif name == "br":
            yield "text", " "
        elif name == "note":
            yield "note", "".join(s for k, s in pieces(node[-1]) if k == "text")
        elif name not in ("m", "gap") and len(node) > 1:
            edge = name in ("p", "h", "l", "item", "tr", "td")
            if edge:
                yield "break", ""
            yield from pieces(node[-1])
            if edge:
                yield "break", ""


def blocks_text(ref, blocks):
    for i, block in enumerate(blocks):
        if block[0] == "refs":
            continue
        for k, s in enumerate(strings_of(block[1:])):
            yield from paragraphs(f"{ref} block {i + 1}" + (f".{k + 1}" if k else ""), s)


def displayed(site, kind, item):
    """(reference, text) of every verse or paragraph of one work, in reading order."""
    if kind == "text":
        for f in sorted((site / kind / item).glob("*.json"), key=lambda p: (raw.BOOKS.index(p.stem) if p.stem in raw.BOOKS else 99, p.stem)):
            d = load(f)
            if not isinstance(d, dict) or "b" not in d:
                continue  # red letters, native numbering
            for c, chapter in enumerate(d["c"], 1):
                for v, verse in enumerate(chapter or [], 1):
                    if verse:
                        yield f"{d['b']}.{c}.{v}", verse_text(verse)
    elif kind == "commentary":
        for f in files(site / kind / item, "*/*.json*"):
            if f.parent.name == "_search":
                continue
            for e in load(f):
                ref = f"{f.parent.name}.{f.name.split('.')[0]}:{e.get('vs', e.get('kind', ''))}"
                if e.get("title"):
                    yield ref + " title", plain(e["title"])
                yield from paragraphs(ref, e["text"])
    elif kind == "sermon":
        for f in files(site / kind / item / "s"):
            for key, s in load(f).items():
                for field in ("quote", "ref"):
                    # with no quotation, a reference copied out of the sermon's own text is not a paragraph of its own
                    if field == "ref" and s.get("ref") and not s.get("quote") and any(s["ref"] in " ".join(b[-1].replace("*", "").split()) for b in s["blocks"]):
                        continue
                    if s.get(field):
                        yield f"sermon {key} {field}", s[field]
                yield from blocks_text(f"sermon {key}", s["blocks"])
    elif kind == "guide":
        for f in files(site / kind / item, "*.json"):
            if f.name != "index.json":
                for page, blocks in load(f).items():
                    yield from blocks_text(f"page {page}", blocks)
    elif kind == "lexica":
        for f in files(site / kind / item, "?/*.json"):
            for key, text in load(f).items():
                yield from paragraphs(key, text)
    elif kind == "articles":
        for f in files(site / kind / item, "[0-9]*.json.gz"):
            for key, text in load(f).items():
                yield from paragraphs(f"article {key}", re.sub(r"\{>[^|{}]*\|([^{}]*)\}", r"\1", text))
    elif kind == "dict":
        folder = site / kind / item
        if (folder / "shards.json").exists():
            for f in files(folder / "e"):
                for key, rows in load(f).items():
                    for head, text in rows:
                        yield f"{head} headword", head
                        yield from paragraphs(head, text)
        else:
            for f in files(folder, "*.json"):
                if f.name != "_index.json":
                    for key, text in load(f).items():
                        yield from paragraphs(key, text)
    elif kind == "lex":
        for f in files(site / kind / item, "[GH]/*.json"):
            for key, entry in load(f).items():
                for field, value in entry.items():
                    yield from paragraphs(f"{key} {field}", value) if isinstance(value, str) else ()
    elif kind == "notes":
        for f in files(site / kind / item):
            if f.name == "titles.json":
                continue  # the articles' own headings again; scripts/checks.py holds them to content/
            d = load(f)
            if "c" in d and "front" in d:
                for n in d["front"] + [n for chapter in d["c"].values() for n in chapter]:
                    yield from paragraphs(f"{f.name.split('.')[0]} {n.get('ref', n.get('id'))}", unmarkdown(n.get("t", "")))
            else:
                for key, a in d.items():
                    yield from paragraphs(key, unmarkdown(a["text"]))
    elif kind == "background":
        for f in files(site / kind / item):
            if f.name.startswith("index"):
                continue
            d = load(f)
            piece, notes, n = [], [], 0
            for k, s in list(pieces(d["front"] + d["nodes"])) + [("break", "")]:
                if k == "text":
                    piece.append(s)
                elif k == "note":
                    notes.append(s)
                elif "".join(piece).strip():
                    n += 1
                    yield f"{f.name} ¶{n}", " ".join("".join(piece).split())
                    piece = []
            for i, s in enumerate(notes):
                yield f"{f.name} note {i + 1}", s


PROSE_KINDS = ("text", "commentary", "sermon", "guide", "lexica", "articles", "dict", "lex", "notes", "background")


def works(site):
    """(kind, id) of everything in the built site."""
    return [(k, p.name) for k in sorted(p.name for p in site.iterdir() if p.is_dir())
            for p in sorted((site / k).iterdir()) if p.is_dir()]


# ---- the comparison ---------------------------------------------------------------------------------------------
def around(stream, at, width=60):
    return stream.text[max(0, at - width // 2):at + width].replace(SEP, " | ")


def shown_titles(site, item):
    """The Psalm titles and headings the page draws above the verses (text/<id>/Ps.extra.json, "Headings and footnotes")."""
    for path in (site / "text" / item).glob("Ps.extra.json*"):
        extra = load(path)
        yield from extra.get("t", {}).values()
        for headings in extra.get("h", {}).values():
            yield from headings


def psalm_titles(paths, fmt):
    """The Psalm titles ("A Psalm of David") that the source marks as titles, outside Psalm 119's letter names. None if the
    format does not mark them, so they cannot be checked."""
    alphabet = "118" if fmt.endswith("-lxx") else "119"  # the chapter whose titles are letter names
    fmt = fmt.removesuffix("-lxx")
    titles = []
    if fmt in ("usfm", "sfm"):
        for path in paths:
            for name, data in raw.files_of(path, (".usfm", ".sfm", ".ptx")):
                text = re.sub(r"\\(f|fe|x)\b.*?\\\1\*", "", decode(data), flags=re.S)
                if re.search(r"(?m)^\\id PSA", text):
                    chapter = 0
                    for marker, rest in re.findall(r"(?m)^\\(c|d)\b[ \t]*(.*)", text):
                        if marker == "c":
                            chapter = rest.strip()
                        elif chapter != alphabet:
                            titles.append(re.sub(r"\\v\s+\S+|\|[^\\]*|\\\+?\w+\*?", "", rest))
        return titles
    if fmt not in ("usfx", "osis", "usx"):
        return None
    for path in paths:
        stack, piece, state = [], [], {"psalms": False, "chapter": ""}

        def start(name, a):
            kind = ""
            if fmt == "usfx" and name == "book":
                state["psalms"] = a.get("id") == "PSA"
            elif fmt == "usx" and name == "book":
                state["psalms"] = a.get("code") == "PSA"
            elif fmt == "osis" and a.get("osisID"):
                state["psalms"] = a["osisID"].split(".")[0] == "Ps"
            if name == "c":
                state["chapter"] = a.get("id", "")
            elif name == "chapter":
                state["chapter"] = a.get("number") or (a.get("osisID") or "").partition(".")[2] or state["chapter"]
            if name in NOTE_TAGS:
                kind = "note"
            elif ((fmt == "usfx" and name == "d") or (fmt == "usx" and name == "para" and a.get("style") == "d")
                  or (fmt == "osis" and name == "title" and (a.get("type") == "psalm" or a.get("canonical") == "true"
                                                             or not a and stack[-1:] == ["chapter"]))):
                kind = "psalm-title"  # not the element's own name: other <title> elements are not Psalm titles
            stack.append(kind or name)

        def end(name):
            if stack.pop() == "psalm-title":
                if state["psalms"] and state["chapter"] != alphabet:
                    titles.append("".join(piece))
                piece.clear()  # also when not counted, or it would run into the next title

        def chars(t):
            if "psalm-title" in stack and "note" not in stack:
                piece.append(t)

        for _, data in raw.files_of(path, (".xml", ".usx")):
            parser = expat.ParserCreate()
            parser.buffer_text = True
            parser.StartElementHandler, parser.EndElementHandler, parser.CharacterDataHandler = start, end, chars
            parser.Parse(data, True)
            piece.clear()
    return titles


def missing_titles(titles, psalms, repairs=None):
    """[(title, times the source has it, times the site shows it)] for titles shown fewer times than the source has them.
    Counted over the whole book, so it holds however the psalms are numbered."""
    table = str.maketrans({**FORMATTING, **(repairs or {})})
    squeeze = lambda t: "".join(t.translate(DECORATION).translate(table).split())  # noqa: E731
    have = [squeeze(t) for t in titles]
    shown, out = squeeze(psalms), []
    for t, n in collections.Counter(x for x in have if x and not ALPHABET.match(x)).items():
        need = sum(h.count(t) for h in have)
        if shown.count(t) < need:
            out.append((t, n, max(0, n - (need - shown.count(t)))))
    return out


def without(text, patterns):
    for p in patterns:
        text = re.sub(p, "", text)
    return text


def squeeze(text):
    return "".join(text.translate(DECORATION).split())


def letters(word):
    return re.sub(r"[^a-z]", "", word.lower())


def apply_listed(units, rows, stream, verses=None):
    """Takes the listed corrections out of what is compared, after checking that each still matches: the site shows the
    listed words, and the source still holds what the row says it holds. Returns (units, rows used, findings)."""
    used, found = [], []
    if not rows:
        return units, used, found
    units, by_place, notes = list(units), {}, []
    for r in rows:
        note = corrections.NOTE.match(r["published"])
        (notes.append((r, note)) if note else by_place.setdefault(r["place"], r))
    out, seen = [], set()
    for ref, shown in units:
        r = by_place.get(ref)
        if r is not None:
            seen.add(ref)
            # where the source's verses are read one by one, the verse at this place; elsewhere, anywhere in the source
            held = squeeze(verses.get(ref, "")) == squeeze(r["source"]) if verses else stream.find(squeeze(r["source"]), 0) >= 0
            if squeeze(shown) == squeeze(r["published"]) and held and squeeze(r["source"]) != squeeze(r["published"]):
                used.append(r)
                for text in (r["source"], r["published"]):
                    at = stream.find(squeeze(text), 0)
                    if at >= 0:
                        stream.covered.append((at, at + len(squeeze(text))))
                continue
        for row, note in notes:  # a reference left as printed, the right one after it in brackets
            head = letters(row["place"].rsplit(", ", 1)[0])  # the site files entries under their letters
            if letters(ref.split(" ¶")[0]) == head and row["published"] in shown:
                shown = shown.replace(row["published"], row["source"])
                used.append(row)
        out.append((ref, shown))
    for r in rows:
        if r not in used:
            why = "the source no longer has this" if r["place"] in seen else "not on the site, or no longer as listed"
            found.append(("listed correction does not match", r["place"], r["published"][:200], f"{why}: {r['source'][:200]}"))
    return out, used, found


FAILING = ("different", "paragraphs joined", "paragraph split", "out of order", "psalm title missing")


def fingerprint(n, found):
    """{finding: (count, digest)} of what keeps a work from passing: the same findings give the same digest."""
    out = {}
    for sort in FAILING:
        rows = sorted(f"{ref}\t{shown}" if sort != "psalm title missing" else f"{ref}\t{source}"
                      for s, ref, shown, source in found if s == sort)
        if rows:
            out[sort] = (len(rows), hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()[:16])
    if n["source characters not shown"]:
        out["source not shown"] = (n["source characters not shown"], "-")
    return out


def read_baseline(path):
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            work, sort, count, digest = line.split("\t")
            out.setdefault(work, {})[sort] = (int(count), digest)
    return out


def write_baseline(path, baseline):
    lines = ["work\tfinding\tcount\tfingerprint"]
    lines += [f"{work}\t{sort}\t{count}\t{digest}" for work in sorted(baseline)
              for sort, (count, digest) in sorted(baseline[work].items())]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def changed_ids(base, ids):
    """The works the commits since `base` can have changed. None for all of them."""
    paths = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.splitlines()
    every = ("sources/", "scripts/audit.py", "scripts/build.py", "scripts/errata.py", "scripts/verify/raw.py",
             "config/audit", "config/errata.tsv")
    out = set()
    for p in paths:
        if p.startswith(every):
            return None
        if p.startswith("content/") and p.count("/") >= 3:
            item = p.split("/")[2]
            if item not in ids:
                return None
            out.add(item)
    return out


def audit(units, stream, allowed=(), paragraph_check=True, detail=100, order_check=False, prefixes=(), repairs=None):
    """Matches every unit against the stream. Returns counts and the findings [(sort, reference, shown, source)]."""
    n, found, cursor = collections.Counter(), [], 0
    anchor = (None, 0)  # chapter and place of the last long verse, for order_check
    table = str.maketrans({**FORMATTING, **(repairs or {})})
    twin = None
    for ref, shown in units:
        whole = shown
        for p in prefixes:  # a label the site writes in front of the source's words
            shown = re.sub(p, "", shown)
        words = LIST_HYPHEN.sub("", shown.translate(DECORATION)).split()  # as the source's paragraphs are read
        s = "".join(words)
        if not s:
            continue
        n["units"] += 1
        at = stream.find(s, cursor)
        if at < 0 and whole != shown:  # what looked like the site's label may be the source's own
            full = "".join(LIST_HYPHEN.sub("", whole.translate(DECORATION)).split())
            found_at = stream.find(full, cursor)
            if found_at >= 0:
                shown, s, at = whole, full, found_at
                words = LIST_HYPHEN.sub("", shown.translate(DECORATION)).split()
        if at < 0:
            twin = twin or stream.alike(table)
            at = twin.find(s.translate(table), cursor)
            if at >= 0:
                n["formatting only"] += 1
                found.append(("formatting only", ref, shown[:200], around(stream, at)))
        if at < 0 and order_check:
            # a Psalm's title or stanza letter that the site sets in braces at the head of a verse: the words may stand
            # apart in the source (at the end of the verse before, or as a heading)
            braced = re.match(r"\s*\{([^{}|]+)\}(.*)", shown, re.S)
            if braced:
                parts = ["".join(x.translate(DECORATION).split()).translate(table) for x in braced.groups()]
                twin = twin or stream.alike(table)
                places = [(twin.find(x, cursor), x) for x in parts if x]
                if places and all(a >= 0 for a, _ in places):
                    stream.covered += [(a, a + len(x)) for a, x in places]
                    cursor = places[-1][0] + len(places[-1][1])
                    n["formatting only"] += 1
                    found.append(("formatting only", ref, shown[:200], around(stream, places[0][0])))
                    continue
        if at < 0:
            if any(re.search(p, shown) for p in allowed):
                n["added by the site"] += 1
                continue
            n["DIFFERENT"] += 1
            if n["DIFFERENT"] <= detail:
                length, i = stream.longest_prefix(s)
                found.append(("different", ref, around_shown(s, length), around(stream, i + length) if length > 8 else "(no similar text)"))
            else:
                found.append(("different", ref, s[:80], ""))
            continue
        end = at + len(s)
        cursor = end
        stream.covered.append((at, end))
        n["same words"] += 1
        if order_check and len(s) >= 40:  # short verses recur, so their place says nothing
            book = ref.rsplit(".", 1)[0]  # within a chapter: renumbering moves whole chapters
            if anchor[0] == book and at < anchor[1]:
                n["out of order"] += 1
                found.append(("out of order", ref, shown[:200], around(stream, at)))
            anchor = (book, at)
        offsets, total = [], 0
        for w in words[:-1]:
            total += len(w)
            offsets.append(at + total)
        have = set(offsets)
        missing = [i for i in range(at + 1, end) if i in stream.spaces and i not in have and not stream.break_at(i)]
        extra = [i for i in offsets if i not in stream.spaces]
        if missing or extra:
            n["spacing"] += 1
            i = (missing or extra)[0]
            found.append(("spacing", ref, around_shown(s, i - at), around(stream, i)))
        if paragraph_check:
            if stream.breaks_inside(at, end):
                n["paragraphs joined"] += 1
                i = stream.breaks[bisect.bisect_right(stream.breaks, at)]
                found.append(("paragraphs joined", ref, around_shown(s, i - at), around(stream, i)))
            if not (stream.break_at(at) and stream.break_at(end)):
                n["paragraph split"] += 1
                found.append(("paragraph split", ref, shown[:200], around(stream, at if not stream.break_at(at) else end)))
    gaps = [(a, min(z, stream.counted)) for a, z in stream.unshown() if a < stream.counted]
    gaps = [(a, z) for a, z in gaps if stream.text[a:z].strip(SEP)]
    total = stream.counted - stream.text.count(SEP, 0, stream.counted)
    missed = sum(z - a - stream.text.count(SEP, a, z) for a, z in gaps)
    n["source characters"], n["source characters not shown"] = total, missed
    for a, z in sorted(gaps, key=lambda g: g[0] - g[1])[:200]:
        found.append(("source not shown", f"{z - a} characters", "", stream.text[a:min(z, a + 200)].replace(SEP, " | ")))
    return n, found


def around_shown(s, at, width=60):
    return s[max(0, at - width // 2):at + width]


def registry():
    reg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))["items"]
    for frag in sorted((ROOT / "config" / "sources.d").glob("*.json")):
        part = json.loads(frag.read_text(encoding="utf-8"))
        reg += part if isinstance(part, list) else part.get("items", [])
    return {i["id"]: i for i in reg if i["type"] in ("bible", "translation", "original")}


def titles_of(item, entry):
    if item and "sources" not in entry:
        fmt, paths = item["format"], [ROOT / "sources" / item["repo"] / ("" if item["path"] == "." else item["path"])]
    else:
        paths = [ROOT / p for p in entry.get("sources", [])]
        fmt = entry.get("reader") or ("osis" if paths and "osis-bibles" in str(paths[0]) else "")
    if paths and str(paths[0]).endswith(".gz"):
        return psalm_titles_gz(paths, fmt)
    return psalm_titles(paths, fmt)


def psalm_titles_gz(paths, fmt):
    with tempfile.TemporaryDirectory() as tmp:
        plain_files = []
        for p in paths:
            out = Path(tmp) / p.name[:-3]
            out.write_bytes(gzip.decompress(p.read_bytes()))
            plain_files.append(out)
        return psalm_titles(plain_files, fmt)


COLUMNS = ("units", "same words", "DIFFERENT", "spacing", "paragraphs joined", "paragraph split", "added by the site",
           "source characters", "source characters not shown", "out of order", "psalm titles", "titles missing", "formatting only",
           "listed corrections")


def audit_work(job):
    """(row of summary.tsv, what keeps it from passing) for one work. Writes the work's findings to the report."""
    kind, item, site, report, sources, baseline = job
    config = json.loads((ROOT / "config" / "audit.json").read_text(encoding="utf-8"))
    name = f"{kind}/{item}"
    entry = config["works"].get(name, {})
    rows = [r for r in corrections.rows() if r["work"] == name]

    def unread(result, why):
        return [name, result] + [""] * len(COLUMNS) + [why], {}

    why = config["not_checked"].get(name) or entry.get("no_source")
    if why or kind not in PROSE_KINDS:
        if rows:
            return unread("FAIL", "has listed corrections but is not checked")
        why = why or config["not_prose"].get(kind)
        return unread("NOT CHECKED", why) if why else unread("FAIL", "no reader for this kind of page")
    bibles, verses, titles = registry(), {}, None
    try:
        if sources:
            segments = read_sources(sources)
        elif entry.get("reader") == "nestle":
            segments = [PARA.join(raw.read_nestle(ROOT / entry["sources"][0]).done().values())]
        elif entry.get("reader") == "usfm":
            segments = [PARA.join(raw.read_usfm(ROOT / entry["sources"][0]).done().values())]
        elif "members" in entry:  # only these files of a zip hold the work's words
            segments = []
            for path in entry["sources"]:
                with zipfile.ZipFile(ROOT / path) as z:
                    for member in sorted(n for n in z.namelist() if re.fullmatch(entry["members"], n)):
                        segments += read_bytes(member, z.read(member))
        elif "html_remove" in entry:  # a web page: what is not the book's (page numbers, the site's own header) comes out first
            segments = []
            for path in entry["sources"]:
                data = (ROOT / path).read_bytes()
                page = decode(gzip.decompress(data) if path.endswith(".gz") else data)
                for pattern in entry["html_remove"]:
                    page = re.sub(pattern, "", page, flags=re.S)
                for pattern, repl in entry.get("html_replace", []):
                    page = re.sub(pattern, repl, page, flags=re.S)
                segments += read_text(page.encode("utf-8")) if re.search(r"\.txt(\.gz)?$", path) else read_html(page.encode("utf-8"))
        elif "sources" in entry:
            segments = read_sources(entry["sources"], entry.get("numbered"), entry.get("betacode", False))
        else:
            segments = bible_sources(bibles[item], verses) if kind == "text" and item in bibles else None
            if segments is None and kind == "text" and item in bibles:
                it = bibles[item]
                segments = read_sources([f"sources/{it['repo']}/{'' if it['path'] == '.' else it['path']}"])
        if segments is None:
            return unread("FAIL", "no source named in config/audit.json")
        if entry.get("markdown"):
            segments = [type(x)(unmarkdown(x)) for x in segments]
        for pattern, repl in entry.get("source_replace", []):
            segments = [type(x)(re.sub(pattern, repl, x)) for x in segments]
        if kind == "text" and not sources:
            titles = titles_of(bibles.get(item), entry)
        stream = Stream(segments)
        del segments
    except (OSError, ValueError, KeyError, StopIteration, zipfile.BadZipFile, zlib.error) as e:
        return unread("FAIL", f"source could not be read: {e}")
    units = displayed(site, kind, item)
    if entry.get("site_remove"):  # words the site writes inside the source's own: taken out, the rest still compared
        units = [(ref, without(t, entry["site_remove"])) for ref, t in units]
    psalms = []
    if titles:
        units = list(units)
        psalms = [t for ref, t in units if ref.startswith(("Ps.", "Ps151."))] + list(shown_titles(site, item))
    units, used, stale = apply_listed(units, rows, stream, verses)
    n, found = audit(units, stream, config.get("site_text", []) + entry.get("site_text", []),
                     paragraph_check=kind != "text", order_check=kind == "text",
                     prefixes=entry.get("site_prefix", []), repairs=entry.get("repairs"))
    n["listed corrections"] = len({(r["place"], r["source"]) for r in used})
    found = stale + [("listed correction", r["place"], r["published"][:200], r["source"][:200])
                     for r in rows if r in used] + found
    if titles and psalms:  # a work with no Psalms has no titles to miss
        n["psalm titles"] = len(titles)
        for title, has, shows in missing_titles(titles, " ".join(psalms), entry.get("repairs")):
            n["titles missing"] += has - shows
            found.insert(0, ("psalm title missing", f"source has it {has} times, site {shows}", "", title))
    with open(report / f"{kind}-{item}.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["finding", "where", "site shows", "source has"])
        w.writerows(found)
    now = fingerprint(n, found)
    known = baseline.get(name, {})
    faults = [f"{len(stale)} listed corrections do not match"] if stale else []
    for sort in sorted(set(now) | set(known)):
        if now.get(sort) != known.get(sort):
            faults.append(f"{sort}: {now.get(sort, (0,))[0]}, known {known.get(sort, (0,))[0]}")
    if not n["units"] and not used:
        faults.append("no displayed text read")
    result = ("FAIL" if faults else "known" if now else "listed" if used
              else "formatting" if n["spacing"] or n["formatting only"] else "same")
    return [name, result] + [n[c] for c in COLUMNS] + ["; ".join(faults)], now


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="works to audit (default: all)")
    ap.add_argument("--site", default=str(ROOT / "site" / "data"), help="the built site (default: site/data)")
    ap.add_argument("--source", action="append", help="source file, folder or glob, for one work given by id")
    ap.add_argument("--report", default=str(ROOT / "audit-report"), help="folder for the reports (default: audit-report)")
    ap.add_argument("--jobs", type=int, default=1, help="works audited at once (each may need a few GB)")
    ap.add_argument("--changed", metavar="REF", help="audit only what the commits since REF can have changed")
    ap.add_argument("--update-baseline", action="store_true", help="record the findings of this run as known")
    a = ap.parse_args(argv)
    site, report = Path(a.site), Path(a.report)
    if not (site / "manifest.json").exists() or not (site / "text").is_dir():
        ap.error(f"{site} is not a built site: run python3 scripts/build.py --strict first")
    if a.source and len(a.ids) != 1:
        ap.error("--source goes with exactly one work id")
    everything = works(site)
    ids = set(a.ids)
    if a.changed:
        only = changed_ids(a.changed, {i for _, i in everything})
        if only is not None:
            if not only:
                print("Nothing to audit: no text, source or audit rule changed.")
                return 0
            ids = only
    unknown = ids - {i for _, i in everything}
    if unknown:
        ap.error(f"not in the built site: {', '.join(sorted(unknown))}")
    todo = [(k, i) for k, i in everything if not ids or i in ids]
    report.mkdir(parents=True, exist_ok=True)
    path = ROOT / "config" / "audit-baseline.tsv"
    baseline = read_baseline(path)
    jobs = [(k, i, site, report, a.source, baseline) for k, i in todo]
    print(f"{'work':34} {'result':11} {'units':>7} {'differ':>7} {'listed':>7} {'para':>7}")
    rows, found = [], {}
    with multiprocessing.Pool(a.jobs) if a.jobs > 1 else contextlib.nullcontext() as pool:
        for row, now in (pool.imap(audit_work, jobs) if pool else map(audit_work, jobs)):
            rows.append(row)
            found[row[0]] = now
            c = dict(zip(COLUMNS, row[2:]))
            print(f"{row[0]:34} {row[1]:11} {c['units']:>7} {c['DIFFERENT']:>7} {c['listed corrections']:>7} "
                  f"{(c['paragraphs joined'] or 0) + (c['paragraph split'] or 0) if c['units'] != '' else '':>7}", flush=True)
    failed = [r for r in rows if r[1] == "FAIL"]
    if not ids:  # over the whole site: a row or a known finding for a work that is not there matches nothing
        here = {f"{k}/{i}" for k, i in everything}
        for work in sorted({r["work"] for r in corrections.rows()} | set(baseline)):
            if work not in here:
                failed.append([work, "FAIL"] + [""] * len(COLUMNS) + ["listed, but not in the built site"])
                rows.append(failed[-1])
    with open(report / "summary.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["work", "result", *COLUMNS, "why"])
        w.writerows(rows)
    if a.update_baseline:
        for work, now in found.items():
            baseline.pop(work, None)
            if now:
                baseline[work] = now
        if not ids:
            baseline = {w: v for w, v in baseline.items() if w in found}
        write_baseline(path, baseline)
        print(f"Recorded what is known in {path.relative_to(ROOT)}.")
    by = collections.Counter(r[1] for r in rows)
    print(f"{len(rows)} works: {by['same']} the same, {by['formatting']} differ in formatting only, {by['listed']} differ only "
          f"as listed, {by['known']} have known differences, {by['NOT CHECKED']} not checked, {by['FAIL']} FAIL. Reports: {report}")
    for r in failed:
        print(f"FAIL {r[0]}: {r[-1]}")
        sheet = report / f"{r[0].replace('/', '-')}.tsv"
        if sheet.exists():
            with open(sheet, encoding="utf-8") as f:
                shown = [x for x in f.read().splitlines()[1:] if not x.startswith(("formatting only", "spacing", "listed correction\t"))]
            for line in shown[:5]:
                print("    " + line[:240])
    return 1 if failed and not a.update_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
