#!/usr/bin/env python3
"""Translators' notes and study notes: fetch the pinned upstream files into sources/ and convert them into content/notes/.

    python3 scripts/studynotes.py fetch    # download the pinned commits (config/notes.json) into sources/
    python3 scripts/studynotes.py import   # convert sources/ into content/notes/ (no network)

Wording is never changed. Check the result against the sources with python3 scripts/verify/notes.py.

content/notes/<id>/<Book>.json.gz = {"front": [entry], "c": {"<chapter>": [entry]}}
    entry = {"id", "ref" (the source's own reference), "v", "ve", "ec" (when it ends in a later chapter), "also" (more verses),
             "q" (Hebrew or Greek quoted), "o" (occurrence), "sr" (support article), "tags", "t" (the note, source Markdown),
             "l": [[label, "Book.c.v"]] (references in the note)}
    An entry without "v" introduces the book (in "front") or its chapter. Empty fields are left out.
content/notes/uw-academy/articles.json.gz = {"translate/figs-metaphor": {"title", "question", "text"}}

Standard library only.
"""
import collections
import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import ORDER, USFM_TO_OSIS  # noqa: E402
from versify import KJV_MOVES, kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PINS = ROOT / "config" / "notes.json"
RAW = ROOT / "sources"
OUT = ROOT / "content" / "notes"
TSV_HEADER = ["Reference", "ID", "Tags", "SupportReference", "Quote", "Occurrence", "Note"]
# Tyndale's book codes where they differ from the site's (OSIS)
TYNDALE_BOOKS = {"Pr": "Prov", "Hagg": "Hag", "Jon": "Jonah", "1Thes": "1Thess", "2Thes": "2Thess",
                 "1Jn": "1John", "2Jn": "2John", "3Jn": "3John"}


def fetch():
    import sources
    reg = json.loads(PINS.read_text(encoding="utf-8"))
    for key, repo in reg["repos"].items():
        item = {"id": key, "repo": key, "path": ".", "format": "notes", "sparse": repo["files"]}
        sources.fetch_repo(reg, key, [item])


# ---- unfoldingWord and Tyndale tables ------------------------------------------------------------------------------
def rows(path):
    """The rows of a translation-notes table as lists of the seven columns. Nothing is quoted or escaped in these files."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0].split("\t") != TSV_HEADER:
        raise ValueError(f"{path.name}: unexpected columns {lines[0]!r}")
    for number, line in enumerate(lines[1:], 2):
        if not line:
            continue
        p = line.split("\t")
        if len(p) == 6 and re.match(r"\d+ ", p[5]):  # one upstream row has a space where the last tab belongs
            p[5:] = p[5].split(" ", 1)
        if len(p) != 7:
            raise ValueError(f"{path.name}:{number}: {len(p)} columns")
        yield p


def note_text(raw):
    """The Note column: a line break is written as backslash-n."""
    return raw.replace("\\n", "\n").rstrip("\n")


def english(book, chapter, verse):
    """(chapter, verse) in the site's (KJV) numbering; the sources follow newer English Bibles in two places."""
    _, c, v = KJV_MOVES.get((book, chapter, verse), (book, chapter, verse))
    if not 0 < v <= kjv_counts().get((book, c), 0):
        raise ValueError(f"no verse {book} {chapter}:{verse} in English numbering")
    return c, v


def places(book, ref):
    """A table reference -> (chapter or None for the book, {"v", "ve", "also"} or {}).
    "front:intro", "3:intro", "3:front" (a psalm title, kept with verse 1), "3:4", "3:4-6", "3:4,8", "5:1,5:3,5:8, 5:12"."""
    if ref in ("front:intro", ""):
        return None, {}
    chapter = int(ref.split(":")[0])
    tail = ref.split(":", 1)[1]
    if tail == "intro":
        return chapter, {}
    if tail == "front":
        return chapter, {"v": 1, "title": 1}
    verses = []
    for part in tail.replace("–", "-").split(","):
        part = part.strip()
        if ":" in part:
            c, part = part.split(":")
            if int(c) != chapter:
                raise ValueError(f"{book} {ref}: verses in more than one chapter")
        a, _, z = part.partition("-")
        verses.append((int(a), int(z or a)))
    out = {}
    (a, z), rest = verses[0], verses[1:]
    c, out["v"] = english(book, chapter, a)
    if z != a:
        c2, ve = english(book, chapter, z)
        out["ve"] = ve
        if c2 != c:
            out["ec"] = c2
    also = [english(book, chapter, n)[1] for first, last in rest for n in range(first, last + 1)]
    if also:
        out["also"] = also
    return c, out


def add(book_data, chapter, entry):
    if chapter is None:
        book_data["front"].append(entry)
    else:
        book_data["c"].setdefault(str(chapter), []).append(entry)


def entry_of(ident, ref, where, extra):
    out = {"id": ident, "ref": ref, **where, **{k: v for k, v in extra.items() if v not in ("", None, [])}}
    return out  # "ref" is kept even when the source left it empty (one row of Leviticus)


def uw_notes(folder):
    """unfoldingWord Translation Notes: {book: {"front", "c"}} from tn_<BOOK>.tsv."""
    books = {}
    for path in sorted(folder.glob("tn_*.tsv")):
        book = USFM_TO_OSIS[path.stem[3:]]
        data = books[book] = {"front": [], "c": {}}
        for ref, ident, tags, support, quote, occurrence, note in rows(path):
            ref = ref.strip()
            chapter, where = places(book, ref)
            add(data, chapter, entry_of(ident, ref, where, {
                "q": quote, "o": int(occurrence) if occurrence.strip() else None, "sr": support, "tags": tags, "t": note_text(note)}))
    return books


# ---- Tyndale: text from the unmodified table, verse ranges and links from the publisher's XML ----------------------
def squeeze(s):
    return re.sub(r"\s", "", s)


def insertions(log):
    """The strings the Open English Translation project inserted into its copy of the XML (adaptation_log.tsv)."""
    out = set()
    for line in log.read_text(encoding="utf-8").split("\n")[1:]:
        change = line.split("\t")[1] if "\t" in line else ""
        if "\u2192" not in change:  # blank lines and the list of corrected source errors
            continue
        old, new = (x.strip() for x in change.split("→"))
        if new.startswith(old + "/"):
            tail = squeeze(new[len(old):])
            out |= {tail, tail + "’s", tail + "’"}
        else:
            new = new.split(" (added")[0]
            out |= {f"({squeeze(new)})", f"({squeeze(new)}’s)"}
    out |= {"(RestDay)", "(Yahweh)"}
    return sorted(out, key=len, reverse=True)


def same_text(adapted, original, inserted):
    """True when `adapted` is `original` with only listed strings inserted (white space ignored)."""
    a, b = squeeze(adapted), squeeze(original)
    seen, todo = set(), [(0, 0)]
    while todo:
        i, j = todo.pop()
        while i < len(a) and j < len(b) and a[i] == b[j] and a[i] not in "/(":
            i, j = i + 1, j + 1
        if i == len(a) and j == len(b):
            return True
        if i >= len(a) or (i, j) in seen:
            continue
        seen.add((i, j))
        if j < len(b) and a[i] == b[j]:
            todo.append((i + 1, j + 1))
        todo.extend((i + len(s), j) for s in inserted if a.startswith(s, i))
    return False


def osis_ref(code):
    """"Gen.1.1-2.3" -> (book, chapter, verse, end chapter, end verse)."""
    m = re.fullmatch(r"(\w+)\.(\d+)\.(\d+)(?:-(\d+)(?:\.(\d+))?)?", code)
    if not m:
        raise ValueError(f"unreadable reference {code!r}")
    book = TYNDALE_BOOKS.get(m[1], m[1])
    c, v = int(m[2]), int(m[3])
    ec, ev = (c, v) if not m[4] else (int(m[4]), int(m[5])) if m[5] else (c, int(m[4]))
    return book, c, v, ec, ev


def link_of(label, href):
    """[label, "Book.c.v[-c.v]"] for a reference in a note, or None when it is not a verse the site has."""
    m = re.match(r"\?bref=(\w+)\.(\d+)\.(\d+)", href or "")
    if not m or not label.strip():
        return None
    book, c, v = TYNDALE_BOOKS.get(m[1], m[1]), int(m[2]), int(m[3])
    _, c, v = KJV_MOVES.get((book, c, v), (book, c, v))
    counts = kjv_counts()
    if not 0 < v <= counts.get((book, c), 0):
        return None
    target = f"{book}.{c}.{v}"
    end = re.search(r"[-–](?:(\d+):)?(\d+)\s*$", label)  # the label says where the passage ends
    if end:
        ec, ev = int(end[1] or c), int(end[2])
        if (ec, ev) > (c, v) and ev <= counts.get((book, ec), 0):
            target += f"-{ec}.{ev}"
    return [label.strip(), target]


def xml_notes(path):
    """[(name, book, chapter, verse, end chapter, end verse, text, links)] in the publisher's order."""
    out = []
    for item in ET.parse(path).getroot().findall("item"):
        body = item.find("body")
        for node in body.iter():
            if node.get("class") == "sn-ref":  # the reference heading each note, which the table does not repeat
                node.text = ""
                for child in list(node):
                    node.remove(child)
        links = [x for x in (link_of("".join(a.itertext()), a.get("href")) for a in body.iter("a")) if x]
        out.append((item.get("name"), *osis_ref(item.findtext("refs").strip()), "".join(body.itertext()), links))
    return out


def plain(note):
    """The table's Markdown as running text, to compare with the XML."""
    return note.replace("\\n", " ").replace("*", "")


def tyndale_notes(tables, xml, log):
    """Tyndale Open Study Notes. Every row of the table must match exactly one XML item with the same book and first verse."""
    waiting = collections.defaultdict(list)
    for x in xml_notes(xml):
        waiting[x[1:4]].append(x)
    inserted = insertions(log)
    books = {}
    for path in sorted(tables.glob("*.tsv")):
        book = USFM_TO_OSIS[path.stem]
        data = books[book] = {"front": [], "c": {}}
        for ref, _, tags, support, quote, occurrence, note in rows(path):
            chapter, verse = (int(n) for n in ref.split(":"))
            candidates = waiting.get((book, chapter, verse), [])
            found = [i for i, x in enumerate(candidates) if same_text(x[6], plain(note), inserted)]
            if not found:
                raise ValueError(f"Tyndale {book} {ref}: no XML item has this text")
            name, _, _, _, ec, ev, _, links = candidates.pop(found[0])
            c, v = english(book, chapter, verse)
            last = english(book, ec, ev)
            where = {"v": v}
            if last != (c, v):
                where["ve"] = last[1]
                if last[0] != c:
                    where["ec"] = last[0]
            add(data, c, entry_of(name, ref, where, {"q": quote, "sr": support, "tags": tags, "t": note_text(note), "l": links}))
    left = [x[0] for v in waiting.values() for x in v]
    if left:
        raise ValueError(f"Tyndale: {len(left)} notes of the XML are not in the table, e.g. {left[:3]}")
    return books


# ---- unfoldingWord Translation Academy -----------------------------------------------------------------------------
def academy(folder):
    """{"translate/figs-metaphor": {"title", "question", "text"}} from <part>/<slug>/{title.md, sub-title.md, 01.md}."""
    out = {}
    for body in sorted(folder.glob("*/*/01.md")):
        d = body.parent
        read = lambda name: (d / name).read_text(encoding="utf-8").strip() if (d / name).exists() else ""  # noqa: E731
        out[f"{d.parent.name}/{d.name}"] = {"title": read("title.md") or d.name, "question": read("sub-title.md"),
                                           "text": body.read_text(encoding="utf-8").strip("\n")}
    return out


# ---- Biblica Study Notes, Book Introductions and Key Terms (OB-02, OB-03), from Bible Aquifer's JSON ---------------
BIBLICA_TERMS = "BiblicaStudyNotesKeyTerms"


def aquifer_items(key):
    """Every item of the English JSON files of one Aquifer repository, in the publisher's order."""
    return [x for f in sorted((RAW / key / "eng" / "json").glob("*.content.json")) for x in json.loads(f.read_text(encoding="utf-8"))]


def term_key(word):
    """The key scripts/build.py files a heading under when the dictionary keeps digits."""
    return re.sub(r"[^a-z0-9]", "", word.lower())


def passage(start, end):
    """"01002004", "01003024" -> ("Gen.2.4-3.24" style parts): (book, chapter, verse, end chapter, end verse)."""
    book, end_book = ORDER[int(start[:2]) - 1], ORDER[int(end[:2]) - 1]
    if book != end_book:
        raise ValueError(f"passage {start}-{end} is in two books")
    c, v = english(book, int(start[2:5]), int(start[5:]))
    ec, ev = english(book, int(end[2:5]), int(end[5:]))
    return book, c, v, ec, ev


class Markup(HTMLParser):
    """The HTML of an Aquifer item as plain paragraphs and list items. `link(attributes, label)` rewrites a <data> link."""

    def __init__(self, link):
        super().__init__(convert_charrefs=True)
        self.link, self.blocks, self.text, self.item, self.data = link, [], [], False, []

    def flush(self):
        line = "".join(self.text).strip()
        self.text = []
        if line:
            self.blocks.append(("li" if self.item else "p", line))

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "ul"):
            self.flush()
        elif tag == "li":
            self.flush()
            self.item = True
        elif tag == "strong":
            self.text.append("**")
        elif tag == "data":
            self.data.append((dict(attrs), len(self.text)))
        elif tag != "span":
            raise ValueError(f"unexpected tag <{tag}>")

    def handle_endtag(self, tag):
        if tag == "p":
            self.flush()
        elif tag == "li":
            self.flush()
            self.item = False
        elif tag == "strong":
            self.text.append("**")
        elif tag == "data":
            attrs, start = self.data.pop()
            label = "".join(self.text[start:])
            self.text[start:] = [self.link(attrs, label)]

    def handle_data(self, data):
        self.text.append(data)


def markup(html, link):
    """[("p" or "li", line)]"""
    parser = Markup(link)
    parser.feed(html)
    parser.close()
    parser.flush()
    return parser.blocks


def markdown(blocks_):
    """The site's note markup: paragraphs apart, list items on lines of their own."""
    out = ""
    for i, (kind, line) in enumerate(blocks_):
        if i:
            out += "\n" if kind == "li" and blocks_[i - 1][0] == "li" else "\n\n"
        out += f"* {line}" if kind == "li" else line
    return out


def verse_target(attrs):
    """"Book.c.v[-c.v]" for a bible-ref, the form scripts/build.py's readers of notes links use."""
    book, c, v, ec, ev = passage(attrs["data-start-ref"], attrs["data-end-ref"])
    return f"{book}.{c}.{v}" + (f"-{ec}.{ev}" if (ec, ev) != (c, v) else "")


def biblica_keys():
    """{content_id: (heading, key)} of the Key Terms."""
    out = {x["content_id"]: (x["title"], term_key(x["title"])) for x in aquifer_items("biblica-terms")}
    keys = [k for _, k in out.values()]
    if len(set(keys)) != len(keys) or "" in keys:
        raise ValueError("Biblica Key Terms: two headings would share a key")
    return out


def note_link(terms):
    def link(attrs, label):
        if attrs.get("class") == "bible-ref":
            return f"[{label}](bible:{verse_target(attrs)})"
        if attrs.get("data-resource-code") == BIBLICA_TERMS and attrs.get("data-content-id") in terms:
            return f"[{label}](dict:biblica-terms/{terms[attrs['data-content-id']][1]})"
        return label
    return link


def biblica_notes():
    """{book: {"front": [introduction], "c": {chapter: [note]}}}"""
    link = note_link(biblica_keys())
    books = {}
    for x in aquifer_items("biblica-intros"):
        book = ORDER[int(x["index_reference"][:2]) - 1]
        books[book] = {"front": [{"id": x["content_id"], "ref": x["title"], "t": markdown(markup(x["content"], link))}], "c": {}}
    for x in aquifer_items("biblica-notes"):
        start, _, end = x["index_reference"].partition("-")
        book, c, v, ec, ev = passage(start, end or start)
        where = {"v": v}
        if (ec, ev) != (c, v):
            where["ve"] = ev
            if ec != c:
                where["ec"] = ec
        add(books.setdefault(book, {"front": [], "c": {}}), c,
            entry_of(x["content_id"], x["title"], where, {"t": markdown(markup(x["content"], link))}))
    return books


def biblica_terms():
    """[{"word", "definition"}] for build.py's dictionaries. A passage is {Book.c.v[-v]|label}; a term it names stays as words."""
    def link(attrs, label):
        if attrs.get("class") != "bible-ref":
            return label
        book, c, v, ec, ev = passage(attrs["data-start-ref"], attrs["data-end-ref"])
        return "{%s.%d.%d%s|%s}" % (book, c, v, f"-{ev}" if ec == c and ev != v else "", label)
    return [{"word": x["title"], "definition": "\n".join(line for _, line in markup(x["content"], link))}
            for x in aquifer_items("biblica-terms")]


BIBLICA_CREDIT = ("© 2023 Biblica, Inc., CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Published by Biblica "
                  "(https://www.biblica.com/) and listed on open.bible; files from Bible Aquifer. Reformatted for this site; "
                  "wording unchanged.")


def biblica_meta(key, **own):
    repo = json.loads(PINS.read_text(encoding="utf-8"))["repos"][key]
    return {"license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/", "share_alike": True,
            "lang": "en", **own, "via": "open.bible", "via_url": "https://open.bible/resources",
            "source_url": f"{repo['url']}/tree/{repo['ref']}", "commit": repo["ref"]}


def biblica_metas():
    return {
        ("notes", "biblica-notes"): biblica_meta(
            "biblica-notes", id="biblica-notes", type="notes", kind="verses", name="Biblica Study Notes", short="Biblica notes",
            order=3, description="Short notes on passages, with an introduction to each book, from Biblica.",
            attribution="Biblica Study Notes and Book Introductions, " + BIBLICA_CREDIT,
            caveat="One publisher’s notes, written for the Berean Standard Bible.",
            source="BibleAquifer/BiblicaStudyNotes and BiblicaStudyNotesBookIntros, version 1.1.2"),
        ("lexicon", "biblica-terms"): biblica_meta(
            "biblica-terms", id="biblica-terms", type="lexicon", kind="dictionary", name="Biblica Bible Dictionary",
            short="Biblica terms", order=9, index=True, digits=True, managed="studynotes",
            description="Short explanations of 551 key terms of the Bible, from Biblica.",
            attribution="Biblica Bible Dictionary (Study Notes Key Terms), " + BIBLICA_CREDIT,
            source="BibleAquifer/BiblicaStudyNotesKeyTerms, version 1.1.2"),
    }


def converted():
    """{item id: {file name: object}} from the files in sources/."""
    by_book = lambda books: {f"{b}.json.gz": books[b] for b in ORDER if b in books}  # noqa: E731
    return {
        "uw-notes": by_book(uw_notes(RAW / "unfoldingword-tn")),
        "tyndale-notes": by_book(tyndale_notes(RAW / "tyndale-notes" / "ingredients",
                                               RAW / "tyndale-notes-xml" / "Tyndale Open Study Notes" / "StudyNotes.xml",
                                               RAW / "tyndale-notes-xml" / "adaptation_log.tsv")),
        "uw-academy": {"articles.json.gz": academy(RAW / "unfoldingword-ta")},
        "biblica-notes": by_book(biblica_notes()),
    }


def build():
    for item_id, files in converted().items():
        folder = OUT / item_id
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.json.gz"):
            old.unlink()
        for name, obj in files.items():
            data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            (folder / name).write_bytes(gzip.compress(data, 9, mtime=0))
        count = sum(len(x["front"]) + sum(map(len, x["c"].values())) if "front" in x else len(x) for x in files.values())
        print(f"  {item_id}: {len(files)} files, {count:,} entries")
    terms = biblica_terms()
    folder = ROOT / "content" / "lexicon" / "biblica-terms"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "dictionary.json").write_text(json.dumps(terms, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  biblica-terms: {len(terms)} headwords")
    for (kind, item_id), meta in biblica_metas().items():
        (ROOT / "content" / kind / item_id / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
