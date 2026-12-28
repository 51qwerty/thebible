"""What the converter leaves out of a text, read again from the vendored source file in sources/: translators'
footnotes, section headings, psalm superscriptions and the words a translation marks as added (printed in italics).
Standard library only. Verse text is not touched.

collect() returns {book: {"t": {chapter: title}, "h": {"c.v": [heading]}, "f": {"c.v": [note]}, "a": {"c.v": [[from, to]]}}}.
"a" ranges count words as site/js/viewers/bible.js does: tokens of a tagged verse, letter runs of a plain one.
"""
import gzip
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from canon import USFM_TO_OSIS
from convert import _default_publication, _text_members  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# Texts not converted from sources/ that can take italics and titles from a source of the same wording, verse by verse.
DONORS = {"kjv": "kjv-ob"}
# Texts whose translators' notes are not shown: the owner chose to keep vbl's verses (docs/reviews/adventist.md), and its
# notes, which the site has never shown, are commentary by the same translator that nobody has reviewed.
NO_NOTES = {"vbl"}
# Texts whose psalm titles come from their own source and not from the donor, whose wording differs in places: a plain
# <title> under the chapter, before its first verse.
OWN_TITLES = {"kjv": "sources/osis-bibles/en/kjv.xml.gz"}
# Sources that set psalm titles as plain paragraphs between the chapter mark and the first verse.
PLAIN_TITLES = {"bes", "swhulb", "ulb-ilo", "irv-bn"}
# Sources whose titles are only in scrollmapper's OSIS-tagged twin of the file the text is converted from.
TWIN_TITLES = {"cslelizabeth": "sources/scrollmapper/sources/cu/CSlElizabeth/CSlElizabeth-osis.json"}
WORD = re.compile(r"(?:[^\W\d_]|[̀-ͯ])(?:[^\W\d_]|[̀-ͯ’'-])*")
# footnote and cross-reference material, and file housekeeping
USFX_SKIP = {"fe", "x", "ef", "ex", "rem", "fig", "periph", "va", "vp", "ca", "cp", "cl", "sts", "ide", "toc", "h", "id"}


def source_of(item_id):
    """(path, format, name, titles only) of the vendored file behind a text, or None. An item of an import task's
    fragment (config/sources.d/LANG-*.json) gives psalm titles only: its headings and notes have not been reviewed."""
    for frag in sorted((ROOT / "config" / "sources.d").glob("OB-*.json")):  # open.bible's USX: psalm titles only
        part = json.loads(frag.read_text(encoding="utf-8"))
        for it in part.get("items", []):
            if it["id"] == item_id and it.get("format") == "usx":
                path = ROOT / "sources" / it["repo"] / it["path"]
                return (path, "usx", f"open.bible · {it['path']}", False) if path.is_file() else None
    reg = ROOT / "config" / "sources.json"
    if not reg.exists():
        return None
    main = json.loads(reg.read_text(encoding="utf-8"))
    parts = [(main, False)]
    parts += [(json.loads(f.read_text(encoding="utf-8")), True) for f in sorted((ROOT / "config" / "sources.d").glob("LANG-*.json"))]
    # English texts from a fragment show their headings and footnotes, as those in sources.json do.
    parts += [(json.loads(f.read_text(encoding="utf-8")), False) for f in sorted((ROOT / "config" / "sources.d").glob("EN-*.json"))]
    repos = {k: r for data, _ in parts for k, r in data.get("repos", {}).items()}
    for data, titles_only in parts:
        for it in data.get("items", []):
            if it["id"] != item_id:
                continue
            fmt = "twin" if item_id in TWIN_TITLES else it.get("format")
            if fmt not in ("usfx", "osis", "twin"):
                return None
            rel = TWIN_TITLES.get(item_id) or f"sources/{it['repo']}/{it['path']}"
            path = ROOT / rel
            name = f"{repos[it['repo']]['url'].split('github.com/')[-1]} · {it['path']}"
            return (path, fmt, name, titles_only) if path.is_file() else None
    return None


def left_out(item_id):
    """The elements a text's registry item leaves out of verses (`books.drop`, see convert._book_options)."""
    reg = ROOT / "config" / "sources.json"
    items = json.loads(reg.read_text(encoding="utf-8"))["items"] if reg.exists() else []
    for f in sorted((ROOT / "config" / "sources.d").glob("EN-*.json")):
        items = items + json.loads(f.read_text(encoding="utf-8")).get("items", [])
    return next((set((it.get("books") or {}).get("drop") or []) for it in items if it["id"] == item_id), set())


def tidy(s):
    return re.sub(r"\s+", " ", s or "").strip()


class Gather:
    def __init__(self, drop=()):
        self.drop, self.mute = set(drop), 0
        self.book = None
        self.chapter = 0
        self.verse = 0  # 0: between verses
        self.added = False
        self.waiting = []  # ("h" | "f" | "t", text) seen before the verse it belongs to
        self.found = {}  # (book, chapter, verse) -> {"h": [], "f": [], "segments": [(text, added)], "t": str}

    def at(self, verse=None):
        return self.found.setdefault((self.book, self.chapter, verse or self.verse), {"h": [], "f": [], "segments": [], "t": ""})

    def start_book(self, book):
        self.book, self.chapter, self.verse, self.waiting = book, 0, 0, []

    def start_verse(self, chapter, verse):
        self.chapter, self.verse = chapter, verse
        for kind, text in self.waiting:
            if kind == "t":
                self.at()["t"] = tidy(f"{self.at()['t']} {text}")
            else:
                self.at()[kind].append(text)
        self.waiting = []

    def note(self, kind, text):
        text = tidy(text)
        if not text or not self.book:
            return
        if self.verse and kind == "f":
            self.at()["f"].append(text)
        else:
            self.waiting.append((kind, text))

    def text(self, s):
        if s and self.verse and self.book and not self.mute:
            self.at()["segments"].append((s, self.added))


def twin(path, g):
    """Psalm titles of a scrollmapper "-osis.json" file. A title stands inside the verse before the psalm it heads
    (Psalm 151's at the end of 150:6) or at the start of the psalm's own first verse."""
    g.start_book("Ps")
    psalms = next(b for b in json.loads(path.read_text(encoding="utf-8"))["books"] if b["name"] == "Psalms")
    for ch in psalms["chapters"]:
        for v in ch["verses"]:
            for m in re.finditer(r'<title type="psalm"[^>]*>(.*?)</title>', v["text"], re.S):
                before = re.sub(r"<[^>]+>", "", v["text"][:m.start()]).strip()
                g.found.setdefault(("Ps", int(ch["chapter"]) + bool(before), 1), {"h": [], "f": [], "segments": [], "t": ""})["t"] = tidy(
                    re.sub(r"<[^>]+>", "", m.group(1)))


def own_titles(path, g):
    """Replaces the psalm titles gathered so far with those of the OSIS file at `path` (gzipped)."""
    for x in g.found.values():
        x["t"] = ""
    for ch in ET.fromstring(gzip.decompress(path.read_bytes())).iter():
        book, _, n = ch.get("osisID", "").partition(".")
        if ch.tag.split("}")[-1] != "chapter" or book != "Ps":
            continue
        for c in ch:
            tag = c.tag.split("}")[-1]
            if tag == "verse":
                break
            if tag == "title":
                g.found.setdefault(("Ps", int(n), 1), {"h": [], "f": [], "segments": [], "t": ""})["t"] = tidy("".join(c.itertext()))


def usfx(path, g, plain_titles=False):
    def footnote(e):  # the note's words, without the reference it repeats
        out = [e.text or ""]
        for c in e:
            if c.tag not in ("fr", "fv"):
                out.append(footnote(c))
            out.append(c.tail or "")
        return "".join(out)

    def words(e):
        out = [e.text or ""]
        for c in e:
            if c.tag not in USFX_SKIP and c.tag != "f":
                out.append(words(c))
            out.append(c.tail or "")
        return "".join(out)

    def opening(e):  # a paragraph's words up to its first verse mark
        out = [e.text or ""]
        for c in e:
            if c.tag == "v":
                break
            if c.tag not in USFX_SKIP and c.tag != "f":
                out.append(words(c))
            out.append(c.tail or "")
        return "".join(out)

    seen = {"verse": 0}  # the last chapter that has had a verse mark

    def walk(e):
        g.text(e.text)
        for c in e:
            t = c.tag
            if t == "f":
                g.note("f", footnote(c))
            elif t == "c":
                m = re.match(r"\d+", c.get("id", ""))
                g.chapter, g.verse = int(m.group()) if m else 0, 0
            elif t == "v":
                m = re.match(r"\d+", c.get("id", ""))
                if m:
                    g.start_verse(g.chapter, int(m.group()))
                    seen["verse"] = g.chapter
            elif t == "ve":
                g.verse = 0
            elif plain_titles and t in ("p", "q") and (c.get("sfm") or c.get("style")) in (None, "p", "q", "q1") and not g.verse and g.book == "Ps" and g.chapter and seen["verse"] != g.chapter:
                g.note("t", opening(c))
                walk(c)  # the first verse may start in the same paragraph
            elif t in ("s", "d") and not g.verse and c.find(".//v") is None:  # inside a verse they are part of its text already
                g.note("h" if t == "s" else "t", words(c))
                for f in c.iter("f"):
                    g.note("f", footnote(f))
            elif g.verse and (t in g.drop or f"{t}:{c.get('sfm') or c.get('style')}" in g.drop):
                g.text(" ")  # as the converter does, so the words either side stay two words
                g.mute += 1  # not part of the verse text, so not part of the words that italics count
                walk(c)
                g.mute -= 1
                g.text(" ")
            elif t == "add":
                was, g.added = g.added, True
                walk(c)
                g.added = was
            elif t not in USFX_SKIP and t != "book":
                walk(c)
            g.text(c.tail)

    for book in ET.parse(path).getroot().iter("book"):
        osis = USFM_TO_OSIS.get(book.get("id", "").upper())
        if osis:
            g.start_book(osis)
            seen["verse"] = 0
            walk(book)


def osis(path, g):
    def tag(e):
        return e.tag.split("}")[-1]

    def verse_of(e):
        bits = (e.get("osisID") or "").split()[0].split(".") if e.get("osisID") else []
        return (bits[0], int(bits[1]), int(bits[2])) if len(bits) == 3 and bits[1].isdigit() and bits[2].isdigit() else None

    def words(e):
        out = [e.text or ""]
        for c in e:
            if tag(c) != "note":
                out.append(words(c))
            out.append(c.tail or "")
        return "".join(out)

    def walk(e):
        g.text(e.text)
        for c in e:
            t = tag(c)
            if t == "verse":
                ref = verse_of(c)
                if c.get("eID") and not ref:
                    g.verse = 0
                elif ref:
                    if ref[0] != g.book:
                        g.start_book(ref[0])
                    g.start_verse(ref[1], ref[2])
                    if not c.get("sID"):  # a verse that contains its text
                        walk(c)
                        g.verse = 0
            elif t == "chapter" or (t == "div" and c.get("type") == "book"):
                if t == "div":
                    g.start_book(c.get("osisID"))
                walk(c)
            elif t == "title":
                if not g.verse and c.get("type") in (None, "psalm", "section", "sub") and c.get("canonical") != "false":
                    g.note("t" if c.get("type") == "psalm" else "h", words(c))
            elif t == "note":
                if c.get("type") != "crossReference":
                    g.note("f", words(c))
            elif t == "transChange" and c.get("type") == "added":
                was, g.added = g.added, True
                walk(c)
                g.added = was
            elif t not in ("header", "reference", "rdg", "figure", "index"):
                if t in ("lb", "l"):
                    g.text(" ")
                walk(c)
            g.text(c.tail)

    walk(ET.parse(path).getroot())


def _key(word):
    # Tubal-cain in one source is Tubalcain in another
    return unicodedata.normalize("NFC", word).replace("\u2019", "'").replace("-", "").strip("'").lower()


def added_ranges(verse, segments):
    """Word ranges of `verse` (as built) that the source marks as added, or None when the two do not have the same words."""
    text = "".join(s for s, _ in segments)
    flags = "".join(("1" if a else "0") * len(s) for s, a in segments)
    source = [(_key(m.group()), "1" in flags[m.start():m.end()]) for m in WORD.finditer(text)]
    if not any(a for _, a in source):
        return []
    if isinstance(verse, list):  # tagged: ranges count tokens
        per_token = [[_key(w) for w in WORD.findall(t[0])] for t in verse]
    else:
        per_token = [[_key(w)] for w in WORD.findall(verse)]
    if [w for ws in per_token for w in ws] != [w for w, _ in source]:
        return None
    marked, at = [], 0
    for i, ws in enumerate(per_token):
        if any(a for _, a in source[at:at + len(ws)]):
            marked.append(i)
        at += len(ws)
    out = []
    for i in marked:
        if out and out[-1][1] == i:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return out


def usx(path, g):
    """Psalm titles (style "d") that stand before a verse; the converter leaves those out of the verse text."""
    def words(e):
        out = [e.text or ""]
        for c in e:
            if c.tag == "verse":
                return None  # the title is a verse's own text
            if c.tag != "note":
                inner = words(c)
                if inner is None:
                    return None
                out.append(inner)
            out.append(c.tail or "")
        return "".join(out)

    def walk(e):
        for c in e:
            if c.tag == "chapter" and c.get("number"):
                g.chapter, g.verse = int(re.match(r"\d+", c.get("number"))[0]), 0
            elif c.tag == "verse":
                if c.get("eid"):
                    g.verse = 0
                else:
                    g.start_verse(g.chapter, int(re.match(r"\d+", c.get("number"))[0]))
            elif c.tag == "para" and c.get("style") == "d" and not g.verse and words(c) is not None:
                g.note("t", words(c))
            elif c.tag != "note":
                walk(c)

    listed = _default_publication(path)
    for name, raw in _text_members(path, (".usx",)):
        if listed and name not in listed:
            continue
        root = ET.fromstring(raw.decode("utf-8-sig").encode("utf-8"))
        book = root.find("book")
        osis_id = book is not None and USFM_TO_OSIS.get(book.get("code", "").upper())
        if osis_id:
            g.start_book(osis_id)
            walk(root)


def collect(item_id, books, places=None):
    """Extras for one built text (`books` under the site's verse numbers, `places` from versify.to_english), with the
    name of the file they came from when that is not the text's own source. None when there is nothing to add."""
    donor = DONORS.get(item_id)
    found = source_of(donor or item_id)
    if not found:
        return None
    path, fmt, name, titles_only = found
    g = Gather(left_out(donor or item_id))
    if fmt == "usfx":
        usfx(path, g, (donor or item_id) in PLAIN_TITLES)
    else:
        {"twin": twin, "usx": usx, "osis": osis}[fmt](path, g)
    if item_id in OWN_TITLES:
        own_titles(ROOT / OWN_TITLES[item_id], g)
    out = {}
    for (b, c, v), x in g.found.items():
        new = (places or {}).get(f"{b}.{c}.{v}", (f"{b}.{c}.{v}",))[0]
        try:
            b, c, v = new.split(".")
            c, v = int(c), int(v)
            verse = books[b][c - 1][v - 1]
        except (ValueError, KeyError, IndexError):
            continue
        if verse is None:
            continue
        key, dest = f"{c}.{v}", out.setdefault(b, {"t": {}, "h": {}, "f": {}, "a": {}})
        # a text of another source gives only what the wording itself shows to fit
        ranges = [] if titles_only else added_ranges(verse, x["segments"])
        if ranges:
            dest["a"][key] = ranges
        if x["t"]:
            start = verse if isinstance(verse, str) else " ".join(t[0] for t in verse)
            if not _key(start).startswith(_key(x["t"])[:20]):  # not already printed as part of the verse
                if str(c) not in dest["t"]:
                    dest["t"][str(c)] = x["t"]
                else:  # a later one in the same psalm (Psalm 119's letters) stands over its own verse, not over the psalm
                    dest["h"].setdefault(key, []).append(x["t"])
        if not donor and not titles_only:
            for kind in ("h" if item_id in NO_NOTES else "hf"):
                if x[kind]:
                    dest[kind].setdefault(key, []).extend(x[kind])
    out = {b: {k: v for k, v in d.items() if v} for b, d in out.items()}
    out = {b: d for b, d in out.items() if d}
    return (out, name if donor else None) if out else None
