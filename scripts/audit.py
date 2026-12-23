#!/usr/bin/env python3
"""Is what a reader sees the same, word for word and paragraph for paragraph, as the source? Standard library only.

    python3 scripts/build.py --strict                      # the audit reads the built site
    python3 scripts/audit.py                               # every work
    python3 scripts/audit.py kjv smith spurgeon            # some of them
    python3 scripts/audit.py new-id --source sources/new   # a new work, before it is listed in config/audit.json

It changes nothing. Every run writes one file per work, plus summary.tsv, to --report.

The question asked of each piece of displayed text (a verse, or a paragraph of anything else) is: do these characters
stand, unbroken, somewhere in the source files? And the other way round: which stretches of the source are shown nowhere?
It needs no knowledge of a source's layout, so a new source needs only its files named. Docs: docs/SOURCE_AUDIT.md.
"""
import argparse
import bisect
import collections
import csv
import gzip
import html
import io
import json
import re
import struct
import sys
import zipfile
import zlib
from html.parser import HTMLParser
from pathlib import Path
from xml.parsers import expat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import raw  # noqa: E402  the independent verse readers; nothing here comes from an importer or the build

PARA, SEP = "\x02", "\x03"  # a paragraph break; the end of a file or entry, which no match may cross
GRAM, STEP = 16, 8
LIST_HYPHEN = re.compile(r"^\s*-\s+|^\s*-(?=\w)")
DECORATION = str.maketrans("", "", "*∗•")  # the site's *italics* and bullets; removed from both sides
NOTE_TAGS = {"note", "footnote", "f", "x", "fn", "rdg"}
HIDDEN_TAGS = {"script", "style", "head", "teiheader", "header", "status"}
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
        self.grams = None

    def find(self, s, cursor):
        at = self.text.find(s, cursor, cursor + 200_000 + len(s))
        if at >= 0 or not self.maybe(s):
            return at if at >= 0 else -1
        return self.text.find(s)

    def maybe(self, s):
        """False if `s` is certainly nowhere in the text, without reading the whole of it (which is slow, over and over,
        for a large source). Every occurrence of a long enough string holds one of the pieces noted here."""
        if len(s) < GRAM + STEP - 1:
            return True
        if self.grams is None:
            self.grams = {hash(self.text[i:i + GRAM]) for i in range(0, len(self.text) - GRAM + 1, STEP)}
        return any(hash(s[i:i + GRAM]) in self.grams for i in range(STEP))

    def longest_prefix(self, s):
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


def read_xml(data, numbered=None):
    """`numbered` {tag: [attribute, format]}: a number the file holds in an attribute and the site prints as text."""
    out, stack, numbered = Out(), [], numbered or {}

    def start(name, a):
        tag = name.split(":")[-1].lower()
        kind = "hidden" if tag in HIDDEN_TAGS else "note" if tag in NOTE_TAGS else "block" if tag in BLOCK_TAGS else ""
        stack.append(kind)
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
        if kind == "note":
            out.add(PARA)
            out.depth -= 1
        elif kind == "block":
            out.add(PARA)

    def chars(s):
        if "hidden" not in stack:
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
        self.out, self.hidden = Out(), 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.hidden += 1
        elif tag in BLOCK_TAGS:
            self.out.add(PARA)

    def handle_endtag(self, tag):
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


def unmarkdown(s):
    s = re.sub(r"<br\s*/?>", PARA, s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"(?m)^[ \t]*(#{1,6}|>+|[-+](?=\s))[ \t]*", "", s)
    s = re.sub(r"(?<![\w_])_(?=[^_\s])(.+?)(?<=[^_\s])_(?![\w_])", r"\1", s)
    return html.unescape(re.sub(r"\\([\\`*_{}\[\]()#+\-.!>])", r"\1", s))


def read_markdown(data):
    text = re.sub(r"\A---\n.*?\n---\n", "", decode(data), flags=re.S)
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
        out += read_xml(f"<x>{markup}</x>".encode("utf-8"))
    return out


def read_bytes(name, data, numbered=None):
    low = name.lower()
    if low.endswith(".gz"):
        return read_bytes(low[:-3], gzip.decompress(data), numbered)
    if low.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if any(n.endswith(".conf") and "mods.d" in n for n in z.namelist()):
                return read_sword(z)
            return [s for n in sorted(z.namelist()) if not n.endswith("/") and "__MACOSX" not in n for s in read_bytes(n, z.read(n), numbered)]
    suffix = low.rsplit(".", 1)[-1]
    if suffix in ("xml", "usx", "tei", "osis", "thml"):
        return read_xml(data, numbered)
    if suffix in ("htm", "html", "xhtml"):
        return read_html(data)
    if suffix in ("md", "markdown"):
        return read_markdown(data)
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


def read_sources(patterns, numbered=None):
    files = []
    for pattern in patterns:
        found = sorted(ROOT.glob(pattern)) if any(c in pattern for c in "*?[") else [ROOT / pattern]
        for f in found:
            files += sorted(p for p in f.rglob("*") if p.is_file()) if f.is_dir() else [f]
    files = [f for f in files if f.exists() and not re.match(r"(?i)(license|readme|sha256sums|source\.txt|commit$)", f.name)]
    if not files:
        raise FileNotFoundError(f"no source files at {', '.join(patterns)}")
    return [s for f in files for s in read_bytes(f.name, f.read_bytes(), numbered)]


def bible_sources(item):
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
    for ref, fixed in item.get("errata", {}).items():
        b, c, v = ref.split(".")
        verses[(b, int(c), int(v))] = fixed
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
    s = re.sub(r"\{[^|{}]*\|([^{}]*)\}", r"\1", s)
    return re.sub(r"(?m)^[ \t]*(#{1,6}|-)[ \t]+", "", s)


def paragraphs(ref, value):
    for i, p in enumerate(x for x in plain(value).split("\n") if x.strip()):
        yield f"{ref} ¶{i + 1}", p


def verse_text(v):
    if isinstance(v, str):
        return v
    return "".join(t[0] + (t[1] if len(t) > 1 else "") + ("" if len(t) > 1 and t[1].endswith(raw.MAQAF) else " ") for t in v)


def inline(node):
    """The words of a background text's node tree. Headings and paragraphs come out as their own pieces; notes apart."""
    if isinstance(node, str):
        yield "text", node
    elif node and node[0] == "note":
        yield "note", " ".join(s for k, s in inline_all(node[2:]) if k == "text")
    elif node and node[0] == "br":
        yield "text", " "
    elif node and node[0] == "m":
        return
    elif node and node[0] in ("p", "h", "l"):
        yield "break", ""
        yield from inline_all(node[1:])
        yield "break", ""
    else:
        yield from inline_all(node[1:] if node and isinstance(node[0], str) and len(node) > 1 and not node[0].startswith(" ") else node)


def inline_all(nodes):
    for n in nodes:
        if isinstance(n, list):
            yield from inline(n)
        elif isinstance(n, str) and (n.strip() == "" or len(n) > 12 or " " in n):  # not an attribute such as "section"
            yield "text", n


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
            d = load(f)
            if "c" in d and "front" in d:
                for n in d["front"] + [n for chapter in d["c"].values() for n in chapter]:
                    yield from paragraphs(f"{f.name.split('.')[0]} {n.get('ref', n.get('id'))}", n.get("t", ""))
            else:
                for key, a in d.items():
                    yield from paragraphs(key, a["text"])
    elif kind == "background":
        for f in files(site / kind / item):
            if f.name.startswith("index"):
                continue
            d = load(f)
            piece, notes, n = [], [], 0
            for k, s in list(inline_all(d["front"] + d["nodes"])) + [("break", "")]:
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


def audit(units, stream, allowed=(), paragraph_check=True, detail=100):
    """Matches every unit against the stream. Returns counts and the findings [(sort, reference, shown, source)]."""
    n, found, cursor = collections.Counter(), [], 0
    for ref, shown in units:
        words = LIST_HYPHEN.sub("", shown.translate(DECORATION)).split()  # as the source's paragraphs are read
        s = "".join(words)
        if not s:
            continue
        n["units"] += 1
        at = stream.find(s, cursor)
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="works to audit (default: all)")
    ap.add_argument("--site", default=str(ROOT / "site" / "data"), help="the built site (default: site/data)")
    ap.add_argument("--source", action="append", help="source file, folder or glob, for one work given by id")
    ap.add_argument("--report", default=str(ROOT / "audit-report"), help="folder for the reports (default: audit-report)")
    a = ap.parse_args(argv)
    site, report = Path(a.site), Path(a.report)
    if not (site / "manifest.json").exists() or not (site / "text").is_dir():
        ap.error(f"{site} is not a built site: run python3 scripts/build.py --strict first")
    if a.source and len(a.ids) != 1:
        ap.error("--source goes with exactly one work id")
    config = json.loads((ROOT / "config" / "audit.json").read_text(encoding="utf-8"))
    bibles = registry()
    todo = [(k, i) for k, i in works(site) if not a.ids or i in a.ids]
    unknown = set(a.ids) - {i for _, i in todo}
    if unknown:
        ap.error(f"not in the built site: {', '.join(sorted(unknown))}")
    report.mkdir(parents=True, exist_ok=True)
    rows, bad = [], 0
    columns = ("units", "same words", "DIFFERENT", "spacing", "paragraphs joined", "paragraph split", "added by the site",
               "source characters", "source characters not shown")
    print(f"{'work':34} {'result':11} {'units':>7} {'differ':>7} {'spacing':>7} {'para':>7} {'source not shown':>17}")
    for kind, item in todo:
        name = f"{kind}/{item}"
        entry = config["works"].get(name, {})
        stream, why = None, ""
        if kind not in PROSE_KINDS:
            why = config["not_prose"].get(kind, "no reader for this kind of page")
        else:
            try:
                if a.source:
                    segments = read_sources(a.source)
                elif entry.get("reader") == "nestle":
                    segments = [PARA.join(raw.read_nestle(ROOT / entry["sources"][0]).done().values())]
                elif entry.get("reader") == "usfm":
                    segments = [PARA.join(raw.read_usfm(ROOT / entry["sources"][0]).done().values())]
                elif "sources" in entry:
                    segments = read_sources(entry["sources"], entry.get("numbered"))
                else:
                    segments = bible_sources(bibles[item]) if kind == "text" and item in bibles else None
                    if segments is None and kind == "text" and item in bibles:
                        it = bibles[item]
                        segments = read_sources([f"sources/{it['repo']}/{'' if it['path'] == '.' else it['path']}"])
                if segments is not None:
                    for pattern, repl in entry.get("source_replace", []):
                        segments = [type(x)(re.sub(pattern, repl, x)) for x in segments]
                if segments is None:
                    why = entry.get("no_source", "no source named in config/audit.json")
                else:
                    stream = Stream(segments)
                    del segments
            except (OSError, ValueError, KeyError, StopIteration, zipfile.BadZipFile, zlib.error) as e:
                why = f"source could not be read: {e}"
        if stream is None:
            rows.append([name, "NOT AUDITED"] + [""] * len(columns) + [why])
            print(f"{name:34} NOT AUDITED  {why}")
            continue
        n, found = audit(displayed(site, kind, item), stream, config.get("site_text", []) + entry.get("site_text", []),
                         paragraph_check=kind != "text")
        if not n["units"]:
            result = "NOT AUDITED"
        elif n["DIFFERENT"] or n["spacing"] or n["paragraphs joined"] or n["paragraph split"]:
            result = "REVIEW"
        else:
            result = "same"
        bad += result != "same"
        rows.append([name, result] + [n[c] for c in columns] + ["" if n["units"] else "no displayed text read"])
        with open(report / f"{kind}-{item}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["finding", "where", "site shows", "source has"])
            w.writerows(found)
        share = 100 * n["source characters not shown"] / max(1, n["source characters"])
        print(f"{name:34} {result:11} {n['units']:7} {n['DIFFERENT']:7} {n['spacing']:7} "
              f"{n['paragraphs joined'] + n['paragraph split']:7} {share:16.1f}%", flush=True)
    with open(report / "summary.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["work", "result", *columns, "why not audited"])
        w.writerows(rows)
    skipped = sum(r[1] == "NOT AUDITED" for r in rows)
    print(f"{len(rows)} works: {len(rows) - skipped - sum(r[1] == 'REVIEW' for r in rows)} the same, "
          f"{sum(r[1] == 'REVIEW' for r in rows)} to review, {skipped} not audited. Reports: {report}")
    return 1 if any(r[1] != "same" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
