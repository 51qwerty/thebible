#!/usr/bin/env python3
"""Shared tooling for works from the Christian Classics Ethereal Library (CCEL, https://ccel.org). Standard library only.

    python3 scripts/ccel.py fetch easton/ebd2 [--accept]   # download the ThML, 10 s apart, pinned by SHA-256
    python3 scripts/ccel.py import easton/ebd2             # convert into content/ (Easton's Bible Dictionary so far)
    python3 scripts/ccel.py verify easton/ebd2             # compare the content with the raw file, entry by entry
    python3 scripts/ccel.py status                         # the works listed in config/ccel/

CCEL approved republishing its public-domain works if each is credited and links back to ccel.org (the owner holds the
approval; it is not stored here and not shown on the site). The site shows the credit and the link, nothing else.

Pieces, each usable on its own:
  * Fetcher: one request every 10 seconds (CCEL's robots.txt crawl delay), across processes, one fetcher at a time, a
    generic user agent, robots.txt read first, and a body that must start with `<ThML` (CCEL answers some `.xml`
    addresses with an HTML page and status 200).
  * Pins: config/ccel/<author>--<work>.json holds the work page, the file address, the SHA-256 of the file as
    downloaded, the file's own rights text and the date fetched. The raw file is kept gzipped in sources/ccel/.
  * Tier: read from the file's DC.Rights. "Public Domain" is tier A. An empty field is tier B and is refused unless the
    caller passes `--tier-b-confirmed <note>` naming CCEL's written confirmation (task CCEL-00).
  * ThML parser: headings, notes, and scripRef with osisRef; drops CCEL's own description, cover art and
    acknowledgements.
  * Credit: `credit_fields(pin)` gives `attribution`, `via`, `via_url`, `source`, `source_url` for meta.json
    (site/js/core/credit.js prints them), and `notice_lines()` the CCEL section of NOTICE.md.
"""
import argparse
import collections
import datetime
import fcntl
import gzip
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "ccel"
PINS = ROOT / "config" / "ccel"
CONTENT = ROOT / "content"
HOST = "https://ccel.org"
AGENT = "bible-study-catalogue-script"
DELAY = 10.0  # seconds between requests: CCEL's robots.txt `Crawl-delay: 10`
LOCK = Path(tempfile.gettempdir()) / "ccel-fetch.lock"  # holds the time of the last request; one fetcher at a time
VIA = "Christian Classics Ethereal Library"


class CcelError(Exception):
    pass


# ---- fetcher -------------------------------------------------------------------------------------------------
class Fetcher:
    """One request per `delay` seconds, shared by every process on this machine through a lock file.

    `clock`, `sleep` and `opener` are parameters so that tests run offline and instantly."""

    def __init__(self, delay=DELAY, lock=LOCK, clock=time.time, sleep=time.sleep, opener=None):
        if delay < DELAY:
            raise CcelError(f"CCEL asks for one request every {DELAY:g} seconds; {delay:g} is faster")
        self.delay, self.lock, self.clock, self.sleep = delay, Path(lock), clock, sleep
        self.opener = opener or self._open
        self.fh = None
        self.robots_checked = False

    @staticmethod
    def _open(url, timeout=120):
        req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()

    def __enter__(self):
        self.fh = open(self.lock, "a+")
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.fh.close()
            self.fh = None
            raise CcelError(f"another CCEL fetcher is running ({self.lock}); only one may run at a time")
        return self

    def __exit__(self, *exc):
        if self.fh:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
            self.fh.close()
            self.fh = None

    def _last(self):
        self.fh.seek(0)
        try:
            return float(self.fh.read().strip() or 0)
        except ValueError:
            return 0.0

    def _stamp(self):
        self.fh.seek(0)
        self.fh.truncate()
        self.fh.write(repr(self.clock()))
        self.fh.flush()

    def request(self, url):
        """The body of `url`, after waiting until `delay` seconds have passed since the last request of any process."""
        if self.fh is None:
            raise CcelError("use the fetcher in a `with` block: it holds the one-fetcher lock")
        if not url.startswith(HOST + "/"):
            raise CcelError(f"only {HOST} may be fetched: {url}")
        wait = self._last() + self.delay - self.clock()
        if wait > 0:
            self.sleep(wait)
        try:
            status, body = self.opener(url)
        finally:
            self._stamp()
        if status != 200:
            raise CcelError(f"{url}: HTTP {status}")
        return body

    def robots(self):
        """Read robots.txt once; stop if it forbids the path or asks for a longer delay than ours."""
        if self.robots_checked:
            return
        text = self.request(HOST + "/robots.txt").decode("utf-8", "replace")
        agent, rules = None, {"*": {"delay": None, "disallow": []}}
        for line in text.splitlines():
            line = line.split("#")[0].strip()
            if ":" not in line:
                continue
            k, v = (x.strip() for x in line.split(":", 1))
            if k.lower() == "user-agent":
                agent = v
                rules.setdefault(agent, {"delay": None, "disallow": []})
            elif agent and k.lower() == "crawl-delay":
                rules[agent]["delay"] = float(v)
            elif agent and k.lower() == "disallow" and v:
                rules[agent]["disallow"].append(v)
        star = rules["*"]
        if star["delay"] and star["delay"] > self.delay:
            raise CcelError(f"robots.txt now asks for a crawl delay of {star['delay']:g} s; raise DELAY in scripts/ccel.py")
        if any(p == "/" or "/ccel/".startswith(p) for p in star["disallow"]):
            raise CcelError("robots.txt disallows /ccel/")
        self.robots_checked = True

    def thml(self, url):
        """The ThML at `url`. An HTML page answering an `.xml` address is refused: the body must start with <ThML."""
        self.robots()
        body = self.request(url)
        check_thml(body, url)
        return body


def check_thml(body, url="the address"):
    head = body.lstrip(b"\xef\xbb\xbf").lstrip()
    if head.startswith(b"<?xml"):
        head = head.split(b"?>", 1)[-1].lstrip()
    while head.startswith(b"<!--"):  # a comment may come before the root, but the root must be ThML
        head = head.split(b"-->", 1)[-1].lstrip()
    head = re.sub(rb"^<!DOCTYPE[^>]*>\s*", b"", head, flags=re.S)
    while head.startswith((b"<!--", b"<?")):  # comments and processing instructions (xml-stylesheet) may come before the root
        head = head.split(b"-->" if head.startswith(b"<!--") else b"?>", 1)[-1].lstrip()
    if not head.startswith(b"<ThML"):
        raise CcelError(f"{url}: not ThML (the body starts {head[:40]!r}); CCEL answers a work with no ThML with an HTML page")


# ---- pins ----------------------------------------------------------------------------------------------------
def slug(work):
    return work.replace("/", "--")


def work_url(work):
    return f"{HOST}/ccel/{work}"


def file_url(work):
    return f"{HOST}/ccel/{work}.xml"


def pin_path(work):
    return PINS / f"{slug(work)}.json"


def raw_path(work):
    return RAW / f"{slug(work)}.xml.gz"


def load_pin(work):
    p = pin_path(work)
    if not p.exists():
        raise CcelError(f"{work} is not pinned: run `python3 scripts/ccel.py fetch {work} --accept` and review it")
    return json.loads(p.read_text(encoding="utf-8"))


def raw(work):
    """The file as downloaded, refused if it is not the pinned bytes."""
    pin = load_pin(work)
    data = gzip.decompress(raw_path(work).read_bytes())
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise CcelError(f"{raw_path(work)} differs from the SHA-256 in {pin_path(work).relative_to(ROOT)}")
    return data


def rights_of(data):
    """The file's DC.Rights text ('' when the field is empty or missing)."""
    root = ET.fromstring(data)
    for e in root.iter("DC.Rights"):
        return " ".join("".join(e.itertext()).split())
    return ""


def tier_of(rights):
    r = rights.lower()
    if "public domain" in r:
        return "A"
    return "B" if not r.strip() else "X"


def fetch(work, accept=False, tier_b_note=None, fetcher=None, today=None):
    """Download one work, keep it gzipped under sources/ccel/ and pin it in config/ccel/. Returns the pin."""
    pin_file = pin_path(work)
    if raw_path(work).exists() and pin_file.exists():
        raw(work)  # checks the SHA-256
        print(f"{work}: already here")
        return load_pin(work)
    with (fetcher or Fetcher()) as f:
        data = f.thml(file_url(work))
    rights = rights_of(data)
    tier = tier_of(rights)
    if tier == "X":
        raise CcelError(f"{work}: the file says {rights!r}, which is not public domain; do not import")
    if tier == "B" and not tier_b_note:
        raise CcelError(f"{work}: the rights field is empty (tier B). Import only with --tier-b-confirmed <note> naming CCEL's written "
                        "confirmation that it covers blank-rights works (CCEL-00)")
    if pin_file.exists():
        want = json.loads(pin_file.read_text(encoding="utf-8"))["sha256"]
        if hashlib.sha256(data).hexdigest() != want:
            raise CcelError(f"{work}: the download differs from the pinned SHA-256 (CCEL replaces files in place; review before re-pinning)")
    elif not accept:
        raise CcelError(f"{work}: nothing pinned yet. Review the file, then run again with --accept")
    pin = {"work": work, "work_url": work_url(work), "file_url": file_url(work), "sha256": hashlib.sha256(data).hexdigest(),
           "bytes": len(data), "rights": rights, "tier": tier, "date_fetched": today or datetime.date.today().isoformat()}
    if tier_b_note:
        pin["tier_b_confirmation"] = tier_b_note
    RAW.mkdir(parents=True, exist_ok=True)
    PINS.mkdir(parents=True, exist_ok=True)
    raw_path(work).write_bytes(gzip.compress(data, 9, mtime=0))
    pin_file.write_text(json.dumps(pin, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{work}: {len(data) / 1e6:.1f} MB, rights {rights!r}, tier {tier}")
    return pin


# ---- credit --------------------------------------------------------------------------------------------------
def credit_fields(pin, author, title, year, license_text="Public domain, as stated by CCEL"):
    """The meta.json fields that carry the credit and the link back to CCEL (`via` and `via_url`, INFRA-01)."""
    return {
        "license": license_text,
        "attribution": f"{author}, {title} ({year}). Text from the {VIA}, ccel.org/ccel/{pin['work']}. Public domain.",
        "via": VIA, "via_url": pin["work_url"],
        "source": VIA, "source_url": pin["work_url"],
    }


def notice_lines():
    """The CCEL section of NOTICE.md (generated by `sources.py notices`): every pinned work, with its file and SHA-256."""
    pins = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(PINS.glob("*.json"))] if PINS.is_dir() else []
    if not pins:
        return []
    out = ["", "## Christian Classics Ethereal Library", "",
           "These works come from the Christian Classics Ethereal Library (https://ccel.org), which approved their republication. "
           "Each is public domain; CCEL's own introductions, cover art and descriptions are not included. Each file is kept "
           "gzipped in `sources/ccel/` and pinned by SHA-256 in `config/ccel/` (`scripts/ccel.py`).", "",
           "| Work | Page at CCEL | File (SHA-256) | Rights text in the file | Fetched |", "|---|---|---|---|---|"]
    for p in pins:
        out.append(f"| `{p['work']}` | [{p['work_url']}]({p['work_url']}) | [{p['file_url']}]({p['file_url']}) `{p['sha256']}` | "
                   f"{p['rights'] or '(empty)'} | {p['date_fetched']} |")
    return out


# ---- ThML parser ---------------------------------------------------------------------------------------------
# Elements whose content is not the work's text: CCEL's own anchors, indexes, pictures and additions.
SKIP = {"scripCom", "insertIndex", "pb", "added", "img", "scripContext"}
# Whole divisions that are CCEL's own: cover art credit, its description, the generated indexes
CCEL_OWN = re.compile(r"^(acknowledge?ments?|indexes?|index of .*|title page|cover|about this book)$", re.I)
# <added> is what CCEL put into its file. Most of it is remarks of CCEL's editors and is left out. Some of it gives back what
# the printed book has and CCEL's scan lost, and is kept: a quotation mark, a verse number, and in Calvin's commentaries the
# words of Romans 2:1 and a passage marked reason="MissinginAgesdocument".
RESTORED_MARK = re.compile(r"[\u201c\u201d]|\d+\.?")
RESTORED_TEXT = {"Therefore inexcusable art thou, O man."}


def restored(el):
    text = " ".join("".join(el.itertext()).split())
    return bool(RESTORED_MARK.fullmatch(text)) or text in RESTORED_TEXT or el.get("reason") == "MissinginAgesdocument"


def is_block(el):
    """A block element, or a restored <added> that holds blocks (Calvin on Deuteronomy 10:6,7: a table CCEL put back)."""
    return el.tag in BLOCKS or (el.tag == "added" and restored(el) and any(c.tag in BLOCKS for c in el))


def parse(data):
    """The ThML as an element tree. CCEL's DOCTYPE points at a DTD that is not fetched; entities it would define are not used."""
    return ET.fromstring(re.sub(rb"<!DOCTYPE[^>]*>", b"", data, count=1, flags=re.S))


def head(root):
    """What the work says about itself: title, author, year printed, rights. (Its description is CCEL's own text and is not kept.)"""
    one = lambda tag: next((" ".join("".join(e.itertext()).split()) for e in root.iter(tag)), "")  # noqa: E731
    return {"title": one("DC.Title"), "author": one("DC.Creator"), "published": one("published"), "rights": one("DC.Rights"),
            "source": one("DC.Source"), "language": one("DC.Language")}


class Ctx:
    """Where inline text goes: footnotes found, references counted, and how a reference becomes a link."""

    def __init__(self, link=None):
        self.link, self.notes, self.refs, self.depth = link, [], 0, 0
        # For a book whose pictures and raised letters carry meaning (Swete): {picture address: data: URI}. Then inline()
        # writes {img|uri}, {^|raised} and {_|lowered}, which the reader's bookText() draws.
        self.pictures = None


def emphasis(el, ctx):
    """*text* for an italic element. The white space at its edges stays outside the marks ("<i>are </i>the" must not
    become "arethe"), and italics inside italics add no marks of their own."""
    ctx.depth += 1
    try:
        raw = inline(el, ctx, strip=False)
    finally:
        ctx.depth -= 1
    core = raw.strip()
    if not core:
        return raw
    lead, tail = raw[:len(raw) - len(raw.lstrip())], raw[len(raw.rstrip()):]
    return lead + (core if ctx.depth else f"*{core}*") + tail


def inline(el, ctx, strip=True):
    """The text of an element as the site writes it: *emphasis*, {Book.ch.v|label} for a scripRef the link function accepts,
    footnotes collected in ctx.notes, white space collapsed. Returns one string."""
    out = []
    text = lambda t: re.sub(r"\s+", " ", (t or "").replace("*", "\u2217"))  # noqa: E731  (a line break in the source is a space)

    def walk(e):
        out.append(text(e.text))
        for c in e:
            marked = ctx.pictures is not None and any(x.tag in ("img", "sup", "sub") for x in c.iter())
            if c.tag == "scripRef" and not marked:  # a link's words are plain text: one with a raised letter is not linked
                raw = text("".join(c.itertext()))
                label = raw.strip()
                ctx.refs += 1
                linked = ctx.link(c.attrib.get("osisRef", ""), label) if ctx.link else None
                # the space at either edge of the reference stays outside the link ("; </scripRef><scripRef" is two words)
                out.append((" " if raw[:1] == " " else "") + (linked or label) + (" " if raw[-1:] == " " else ""))
            elif c.tag in ("i", "em"):
                out.append(emphasis(c, ctx))
            elif c.tag == "note":
                at = len(ctx.notes)
                ctx.notes.append("")  # its place first, so that a note inside this one comes after it, as the marks do
                ctx.notes[at] = inline(c, ctx)
            elif c.tag == "br":
                out.append("\n")
            elif c.tag == "img" and ctx.pictures is not None:
                out.append("{img|%s}" % ctx.pictures[c.get("src", "")])  # a picture the book lacks stops the import
            elif c.tag in ("sup", "sub") and ctx.pictures is not None:
                raw = inline(c, ctx, strip=False)
                mark = "^" if c.tag == "sup" else "_"
                lead, tail = raw[:len(raw) - len(raw.lstrip())], raw[len(raw.rstrip()):]
                out.append(lead + "{%s|%s}" % (mark, raw.strip()) + tail if raw.strip() else raw)
            elif c.tag in SKIP and not (c.tag == "added" and restored(c)):
                pass
            else:
                walk(c)
            out.append(text(c.tail))

    walk(el)
    if not strip:
        return "".join(out)
    return "\n".join(" ".join(x.split()) for x in "".join(out).split("\n")).strip()


def glossary(root, ctx):
    """[(term, [paragraph, ...])] for every <term>/<def> pair of the work's glossaries, outside CCEL's own divisions."""
    out = []
    own = {id(e) for d in root.iter() if d.tag in ("div1", "div2", "div3") and CCEL_OWN.match(d.attrib.get("title", "")) for e in d.iter()}
    for g in root.iter("glossary"):
        if id(g) in own:
            continue
        term = None
        for c in g:
            if c.tag == "term":
                term = " ".join("".join(c.itertext()).split())
            elif c.tag == "def" and term is not None:
                paras = [inline(p, ctx) for p in c if p.tag == "p"] or [inline(c, ctx)]
                out.append((term, [x for x in paras if x]))
                term = None
    return out


def headings(root):
    """[(level, title, id)] of the divisions, in order."""
    return [(int(d.tag[3]), d.attrib.get("title", ""), d.attrib.get("id", "")) for d in root.iter() if re.fullmatch(r"div[1-6]", d.tag)]


# ---- scripture links -------------------------------------------------------------------------------------------
def linker(counts, tally):
    """A function (osisRef, label) -> '{Book.ch.v|label}' (or a chapter, or a verse range inside one chapter), or None
    when the reference names a verse the site's verse table lacks. A list of references links the first one."""
    def link(osis, label):
        first = re.sub(r"^Bible(?:\.\w+)?:", "", osis.strip()).split()[0] if osis.strip() else ""  # "Bible:Gen.1.1" or "Bible.asv:Gen.1.1"
        parts = first.split("-")
        a = parts[0].split(".")
        ok = len(a) in (2, 3) and all(x.isdigit() for x in a[1:]) and (a[0], int(a[1])) in counts
        verse = int(a[2]) if ok and len(a) == 3 else 0
        if not ok or verse > counts[(a[0], int(a[1]))]:
            tally["left as text"] += 1
            return None
        end = ""
        if verse and len(parts) == 2:
            b = parts[1].split(".")
            if len(b) == 3 and b[0] == a[0] and b[1] == a[1] and b[2].isdigit() and verse < int(b[2]) <= counts[(a[0], int(a[1]))]:
                end = f"-{b[2]}"
        tally["linked"] += 1
        return "{%s.%s%s%s|%s}" % (a[0], a[1], f".{verse}" if verse else "", end, label.replace("|", "/"))
    return link


ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
ONE_CHAPTER = ("Obad", "Phlm", "2John", "3John", "Jude")


def label_numbers(label):
    """The numbers a printed reference shows, in order: arabic, or whole words that are roman numerals."""
    out = []
    for word in re.findall(r"[^\W\d_]+|\d+", label.lower()):
        if word.isdigit():
            out.append(int(word))
        elif set(word) <= set(ROMAN):
            n = last = 0
            for ch in reversed(word):
                n, last = (n - ROMAN[ch], last) if ROMAN[ch] < last else (n + ROMAN[ch], ROMAN[ch])
            out.append(n)
    return out


# words that stand beside a bare verse number and name no chapter or book
VERSE_WORDS = re.compile(r"(?i)\b(?:ib|ibid|ver|vers|verses?|vv?|and|ff?)\b\.?")


def agrees(ref, label):
    """Whether the words printed name the same place as CCEL's markup. CCEL's parser misread some of them
    ("Ps. cxlviii. 8" marked as Psalm 48:8), and a reader must not be sent somewhere the book does not say."""
    a = ref.split("-")[0].split(".")
    chapter, verse = int(a[1]), int(a[2]) if len(a) == 3 else 0
    label = re.sub(r"\[[^\]]*\]", " ", label)  # "Ps. xxx. [xxix.] 2": the other numbering, in brackets
    nums = label_numbers(label)
    if (chapter, verse) in zip(nums, nums[1:]):
        return True
    if nums == [chapter]:  # "Gen. xxiv.": the chapter alone
        return True
    if not verse:
        return chapter in nums
    if a[0] in ONE_CHAPTER and verse in nums:  # "Jude 9"
        return True
    # "ver. 5", "Ib. 20-23", "8": the verse alone, after a reference that named the chapter
    rest = VERSE_WORDS.sub(" ", label)
    return not re.search(r"[^\W\d_]", rest) and label_numbers(rest)[:1] == [verse]


def quoting_linker(counts, tally):
    """linker() for the books and the Fathers, whose words are only quoted: a reference is linked only where the words
    agree with the markup, and a reference in Vulgate numbering goes to the verse's English number. Returns a function
    (osisRef, label) -> "Book.ch.v" or None."""
    import versify
    link, vul = linker(counts, collections.Counter()), versify.table("vul")

    def ref(osis, label):
        found = link(osis, label) if osis.strip() else None
        if not found:
            tally["left as text: no such verse in the verse table"] += 1
            return None
        target = found[1:].split("|")[0]
        if not agrees(target, label):
            tally["left as text: the words and the markup disagree"] += 1
            return None
        first = osis.strip().split()[0]
        scheme = first.split(":")[0]
        a = target.split("-")[0].split(".")
        if scheme.endswith(".lxx") and a[0] in ("Ps", "Jer"):
            tally["left as text: Septuagint numbering"] += 1
            return None
        if scheme.endswith(".vul") and len(a) == 2 and a[0] == "Ps":  # a whole psalm: where its second verse is now
            to = vul.get((a[0], int(a[1]), 2))
            target = f"Ps.{to[1]}" if to else target
        elif scheme.endswith(".vul") and len(a) == 3:
            key = (a[0], int(a[1]), int(a[2]))
            to = vul.get(key, key)
            if to != key:  # a range is cut to its first verse
                if to[2] > counts.get(to[:2], 0):
                    tally["left as text: no such verse in the verse table"] += 1
                    return None
                target = f"{to[0]}.{to[1]}" + (f".{to[2]}" if to[2] else "")
        tally["linked"] += 1
        return target
    return ref


# ---- works ---------------------------------------------------------------------------------------------------
# One entry per imported work: how it is shown. Easton is the first (CCEL-01's proof). The text is the file's own;
# `description` is the one short summary the site writes.
WORKS = {
    "easton/ebd2": {
        "id": "easton", "type": "lexicon", "kind": "dictionary", "lang": "en", "order": 5, "index": True, "parser": "glossary",
        "name": "Easton's Bible Dictionary", "short": "Easton", "author": "M. G. Easton", "title": "Easton's Bible Dictionary", "year": 1897,
        "description": "M. G. Easton's dictionary of Bible people, places and things (third edition, 1897), without its pictures.",
        "note": "Public domain: published in 1897, and the file at CCEL says Public Domain. CCEL's description, cover art, title page and "
                "indexes are not included.",
    },
    "hitchcock/bible_names": {
        "id": "hitchcock", "type": "lexicon", "kind": "dictionary", "lang": "en", "order": 6, "index": True, "parser": "glossary",
        "name": "Hitchcock's Bible Names Dictionary", "short": "Hitchcock", "author": "Roswell D. Hitchcock",
        "title": "Hitchcock's Bible Names Dictionary", "year": 1869,
        "description": "Roswell D. Hitchcock's list of Bible proper names, each with the meaning of the name (from his New and Complete Analysis of the Holy Bible, 1869).",
        "note": "Public domain: first published in 1869 (this printing 1874), and the file at CCEL says Public Domain. CCEL's title page is not included.",
    },
    "schaff/dictionarybible": {
        "id": "schaff", "type": "lexicon", "kind": "dictionary", "lang": "en", "order": 7, "index": True, "parser": "schaff", "appendix": "APPENDIX",
        "name": "Schaff's Dictionary of the Bible", "short": "Schaff", "author": "Philip Schaff", "title": "A Dictionary of the Bible", "year": 1880,
        "description": "Philip Schaff's one-volume Dictionary of the Bible (American Sunday-School Union, about 1880), without its pictures and maps.",
        "note": "Public domain: the print source is the American Sunday-School Union edition, c1880 by the file's own statement (its preface to the "
                "third edition is dated 1885; Schaff died in 1893), and the file at CCEL says Public Domain. Entries are the alphabetical articles; the preface, list of maps, list of works, appendix and indexes are not "
                "included. Headwords are shown with the capitals reduced; the stress marks in them are the print edition's. Footnotes follow their paragraph as [n].",
    },
    "nave/bible": {
        "id": "nave", "type": "lexicon", "kind": "dictionary", "lang": "en", "order": 8, "index": True, "parser": "glossary",
        "name": "Nave's Topical Bible", "short": "Nave", "author": "Orville J. Nave", "title": "Nave's Topical Bible", "year": 1896,
        "description": "Orville J. Nave's topical index to the Bible: topics, each with the passages that speak of it.",
        "note": "Public domain: published in 1896. CCEL's rights field is empty; CCEL has given permission, asking for a link back. "
                "CCEL's title page is not included.",
    },
}


def entries_glossary(work, data, ctx):
    entries = [{"word": term, "definition": "\n".join(paras)} for term, paras in glossary(parse(data), ctx)]
    if ctx.notes:
        raise CcelError(f"{work}: footnotes found in a dictionary; the importer has no place for them")
    return entries


# Schaff's Dictionary has no <term>/<def>: an entry is a top-level paragraph that opens with a bold headword; what follows
# (paragraphs, numbered lists, quotations, captions, sub-headings) belongs to it until the next such paragraph.
LETTER_DIV = re.compile(r"^[A-Z]\.?$")
SUBHEAD = re.compile(r"^[IVX]+\.?$")  # a bold Roman numeral opens a section of an article, not an entry
BLOCKS = {"p", "ol", "ul", "li", "div", "blockquote", "verse", "table", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "pre"}


def schaff_head(p):
    """The bold headword that opens paragraph `p`, or None."""
    if len(p) and p[0].tag == "strong" and not (p.text or "").strip():
        word = " ".join("".join(p[0].itertext()).split())
        return None if SUBHEAD.match(word) else word
    return None


def blocks(e, ctx):
    """The text of element `e` as a list of paragraphs: lists become lines starting with a bullet, a table row one line (cells apart by an em space),
    footnotes are put after the paragraph that holds them as `[n] text`."""
    if e.tag in ("ol", "ul"):
        out = []
        for li in e:
            sub = blocks(li, ctx)
            if sub:
                out.append("\u2022 " + sub[0])
                out.extend(sub[1:])
        return out
    if e.tag == "table":
        rows = ["\u2003".join(inline(c, ctx) for c in tr if inline(c, ctx)) for tr in e.iter("tr")]
        return [r for r in rows if r]
    if not any(is_block(c) for c in e):
        before = len(ctx.notes)
        text = inline(e, ctx)
        out = [text] if text else []
        marks = [n.attrib.get("n", "") for n in e.iter("note")]
        for n, note in zip(marks, ctx.notes[before:]):
            out.append(f"[{n}] {note}")
        return out
    out = []
    first = ET.Element("x")
    first.text = e.text  # (Element(text=...) would set an attribute, and the words before a first block would be lost)
    lead = inline(first, ctx)
    if lead:
        out.append(lead)
    for c in e:
        if is_block(c):
            out.extend(blocks(c, ctx))
        else:
            if ctx.pictures is not None and c.tag in ("img", "sup", "sub"):  # inline() reads inside an element, not the element
                holder = ET.Element("x")
                holder.append(c)
                rest, holder[0].tail = c.tail, None
                text = inline(holder, ctx)
                c.tail = rest
            else:
                text = inline(c, ctx)
            if text:
                out.append(text)
        tail = (c.tail or "").strip()
        if tail:
            out.append(" ".join(tail.split()))
    return out


def _split_list(lst):
    """The pieces of a list in which an entry starts inside an item: a list of the items before and the item's text up to the
    headword (as a one-item list), then the headword paragraph and what follows it in the item as separate elements."""
    out, run = [], []

    def flush():
        if run:
            out.append(ET.Element(lst.tag))
            out[-1].extend(run)
            run.clear()
    for li in lst:
        if not any(schaff_head(p) for p in li if p.tag == "p"):
            run.append(li)
            continue
        before = []
        for k in list(li):
            if k.tag == "p" and schaff_head(k):
                if before:
                    item = ET.Element("li")
                    item.extend(before)
                    run.append(item)
                    before = []
                flush()
                out.append(k)
            elif out and not run and not before and out[-1].tag == "p" and schaff_head(out[-1]):
                out.append(k)  # what follows the headword in the same item belongs to that entry
            else:
                before.append(k)
        if before:
            item = ET.Element("li")
            item.extend(before)
            run.append(item)
    flush()
    return out


# What CCEL's file holds where a page of the appendix is only a picture.
SCAN_MARK = re.compile(r"\[image [-\d, ]+\]$")


def entries_schaff(work, data, ctx):
    import sword
    out, orphans = [], 0
    for div in parse(data).iter("div1"):
        title = div.attrib.get("title", "")
        if title == WORKS.get(work, {}).get("appendix"):  # the chronological and other tables printed after Z: one entry under its printed heading
            text = [p for c in list(div)[1:] for p in blocks(c, ctx) if not SCAN_MARK.match(p)]
            out.append({"word": "Appendix", "definition": text})
            continue
        if not LETTER_DIV.match(title):
            continue
        current = None
        for i, c in enumerate(div):
            if c.tag == "h1" and i == 0:
                continue  # the letter heading
            # A fault in the source: a few entries were typed inside the last item of the list above them (<li><p>..</p><p>HEAD..).
            # Such an item is cut at its headword; the text is unchanged.
            nested = c.tag in ("ol", "ul") and any(schaff_head(p) for li in c for p in li if p.tag == "p")
            for part in (_split_list(c) if nested else [c]):
                head = schaff_head(part) if part.tag == "p" else None
                if head:
                    current = {"word": sword.title_case(re.sub(r"[\s,.;:]+$", "", head)), "definition": []}
                    out.append(current)
                if current is None:
                    orphans += 1
                    continue
                current["definition"].extend(blocks(part, ctx))
    for e in out:
        e["definition"] = "\n".join(e["definition"])
    if orphans:
        raise CcelError(f"{work}: {orphans} elements before the first entry of a letter")
    return out


PARSERS = {"glossary": entries_glossary, "schaff": entries_schaff}


def convert(work, data):
    """[{'word', 'definition'}] and the reference tally."""
    import sword
    tally = {"linked": 0, "left as text": 0}
    ctx = Ctx(linker(sword.kjv_counts(), tally))
    entries = PARSERS[WORKS[work]["parser"]](work, data, ctx)
    return sword.distinct(entries), {**tally, "refs": ctx.refs}


def import_work(work):
    import ccel_commentary
    if work in ccel_commentary.WORKS:  # CCEL-03 to CCEL-05: verse-keyed commentaries, named by the site's id
        ccel_commentary.import_commentary(work)
        return
    import ccel_guides
    if work in ccel_guides.WORKS:  # CCEL-06: creeds and catechisms
        ccel_guides.import_guide(work)
        return
    import ccel_background
    if work in ccel_background.SERIES:  # CCEL-07: the Fathers
        ccel_background.import_series(work)
        return
    import ccel_daily
    if work in ccel_daily.WORKS:  # daily devotional readings
        ccel_daily.import_daily(work)
        return
    import ccel_sermons
    if work in ccel_sermons.WORKS:  # sermon collections
        ccel_sermons.import_sermons(work)
        return
    import ccel_books
    if work in ccel_books.BOOKS:
        ccel_books.import_book(work)
        return
    if work in ccel_books.SERMONS:
        ccel_books.import_sermons(work)
        return
    spec = WORKS.get(work)
    if not spec:
        raise CcelError(f"{work}: no importer yet (scripts/ccel.py WORKS)")
    pin = load_pin(work)
    if tier_of(pin["rights"]) != "A" and not pin.get("tier_b_confirmation"):
        raise CcelError(f"{work}: tier {tier_of(pin['rights'])} without a recorded confirmation from CCEL (CCEL-00)")
    entries, tally = convert(work, raw(work))
    d = CONTENT / spec["type"] / spec["id"]
    d.mkdir(parents=True, exist_ok=True)
    meta = {k: spec[k] for k in ("id", "type", "kind", "name", "short", "lang", "order", "description", "note", "index")}
    meta.update(credit_fields(pin, spec["author"], spec["title"], spec["year"]))
    meta.update(managed="ccel", file="dictionary.json")
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
    dump("meta.json", meta)
    dump("dictionary.json", entries)
    print(f"  {spec['id']}: {len(entries)} entries, references {tally['refs']}: {tally['linked']} linked, {tally['left as text']} left as text")


def status():
    for p in sorted(PINS.glob("*.json")):
        pin = json.loads(p.read_text(encoding="utf-8"))
        print(f"{pin['work']:24} tier {pin['tier']}  {pin['bytes']:>9} bytes  {pin['sha256'][:12]}  fetched {pin['date_fetched']}  importer: {'yes' if pin['work'] in WORKS else 'no'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("works", nargs="+")
    p.add_argument("--accept", action="store_true", help="pin the SHA-256 of a work seen for the first time, after you reviewed it")
    p.add_argument("--tier-b-confirmed", metavar="NOTE", help="for a work whose rights field is empty: where CCEL's written confirmation is recorded")
    for name in ("import", "verify"):
        sub.add_parser(name).add_argument("works", nargs="*")
    sub.add_parser("status")
    a = ap.parse_args()
    try:
        if a.cmd == "fetch":
            for w in a.works:
                fetch(w, a.accept, a.tier_b_confirmed)
        elif a.cmd == "import":
            for w in a.works or WORKS:
                import_work(w)
        elif a.cmd == "verify":
            import verify.ccel as v
            sys.exit(v.main(a.works))
        else:
            status()
    except CcelError as e:
        sys.exit(f"ccel: {e}")


if __name__ == "__main__":
    sys.modules["ccel"] = sys.modules[__name__]
    main()
