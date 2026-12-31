#!/usr/bin/env python3
"""Calvin's commentaries in the English translations of his own century, from Text Creation Partnership (TCP) XML.

    python3 scripts/calvin.py fetch    # download what is missing into sources/tcp-calvin/
    python3 scripts/calvin.py import   # write content/commentary/calvin/ from it

The TCP releases these transcriptions under CC0 (stated in each file's header). config/tcp-calvin.json pins each by git
commit and SHA-256. The spelling is the printers'; the only changes are long s written as s, words divided at a line
end joined, and the layout. Letters the transcribers could not read stay as they mark them (• for a letter,
〈◊〉 for a word). Each comment is filed under the verses it prints or numbers; the translators' and
printers' margin notes follow the comment they stood beside. Standard library only.
"""
import collections
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "tcp-calvin"
PINS = ROOT / "config" / "tcp-calvin.json"
KJV = ROOT / "content" / "bible" / "kjv-ob" / "text.generated.json"
TEI = "{http://www.tei-c.org/ns/1.0}"

# TCP id: (book or None for the Gospel volume, the title page's year)
VOLUMES = {"A17638": ("Josh", 1578), "A17640": ("Isa", 1609), "A17728": ("Jer", 1620), "A17641": ("Dan", 1570),
           "A17683": ("Jonah", 1578), "A16078": (None, 1584), "A17642": ("Acts", 1585), "A17643": ("Rom", 1583),
           "A17646": ("Gal", 1581), "A17647": ("Phil", 1584), "A17648": ("Col", 1581), "A17649": ("1John", 1580)}
# Left out: A17650 (Hebrews, 1605), whose images lack about 85 pages of the book.
# Front matter of a volume that is Calvin's own, by the type TCP gives it: kept as an introduction to the book.
FRONT = {"argument": "Argument", "preface": "Preface", "authors_letter": "Calvin's letter", "dedication": "Dedication",
         "translators_dedication": "The translator's dedication", "to_the_reader": "To the reader",
         "translator_to_the_reader": "The translator to the reader"}


def fetch(accept=False):
    RAW.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for tcp in VOLUMES:
        f, pin = RAW / f"{tcp}.xml", pins.get(tcp)
        if not pin and not accept:
            sys.exit(f"{tcp}: not pinned in config/tcp-calvin.json. Run fetch --accept and review the file.")
        commit = pin["commit"] if pin else None
        if not commit:
            import subprocess
            commit = subprocess.run(["git", "ls-remote", f"https://github.com/textcreationpartnership/{tcp}", "HEAD"],
                                    check=True, capture_output=True, text=True).stdout.split()[0]
        if not f.exists():
            url = f"https://raw.githubusercontent.com/textcreationpartnership/{tcp}/{commit}/{tcp}.xml"
            request = urllib.request.Request(url, headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                f.write_bytes(r.read())
            print("  fetched", tcp)
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if pins.setdefault(tcp, {"commit": commit, "sha256": digest})["sha256"] != digest:
            sys.exit(f"{f.name} differs from the SHA-256 in config/tcp-calvin.json")
    PINS.write_text(json.dumps(pins, indent=1) + "\n", encoding="utf-8")


def load(tcp):
    raw = (RAW / f"{tcp}.xml").read_bytes()
    if hashlib.sha256(raw).hexdigest() != json.loads(PINS.read_text(encoding="utf-8"))[tcp]["sha256"]:
        sys.exit(f"tcp-calvin/{tcp}.xml differs from the SHA-256 in config/tcp-calvin.json")
    if b"publicdomain/zero/1.0" not in raw or b"<!DOCTYPE" in raw:
        sys.exit(f"tcp-calvin/{tcp}.xml: no CC0 statement, or a document type declaration")
    return ET.fromstring(raw)


def tag(e):
    return e.tag.rsplit("}", 1)[-1]


# ---- text ----------------------------------------------------------------------------------------------------------
BREAKS = {"p", "item", "row", "l", "head", "q", "epigraph", "list", "table", "lg", "closer", "signed", "trailer",
          "salute", "opener", "byline", "dateline", "label_block", "div", "argument"}


def wrap(s):
    """A line end in the XML is only a space: blank lines here are ours, made at paragraph breaks."""
    return (s or "").replace("\n", " ")


def inline(e, notes, emphasis=True):
    """Text of an element; "\n\n" at paragraph breaks, \x01 \x02 around italics, margin notes set aside in `notes`."""
    name = tag(e)
    if name == "gap":
        d = e.find(TEI + "desc")
        return wrap(d.text) if d is not None else "〈◊〉"
    if name == "g":
        return "" if e.get("ref") == "char:EOLhyphen" else wrap(e.text)
    if name in ("pb", "figure", "am"):
        return ""
    if name == "note":
        note = clean(wrap(e.text), e, [], False)
        if note:
            notes.append(note)
        return ""
    hi = emphasis and name == "hi"
    out = [wrap(e.text)]
    for x in e:
        out.append(inline(x, notes, emphasis and not hi))
        out.append(wrap(x.tail))
    s = "".join(out)
    if hi and re.search(r"\w", s) and "\n\n" not in s:
        s = f"\x01{s}\x02"
    if name in BREAKS:
        s = f"\n\n{s}\n\n"
    elif name == "cell":
        s = f" {s} "
    elif name == "bibl":
        s = f"{s} "
    return s


def tidy(s):
    s = s.replace("ſ", "s").replace("*", "∗").replace("{", "(").replace("}", ")")
    paragraphs = []
    for p in s.split("\n\n"):
        p = " ".join(p.split())
        p = " ".join(p.replace("\x01 ", " \x01").replace(" \x02", "\x02 ").split()).replace("\x01\x02", "")
        p = p.replace("\x01", "*").replace("\x02", "*")
        if p:
            paragraphs.append(p)
    return "\n\n".join(paragraphs)


def clean(head, e, notes, emphasis):
    out = [head]
    for x in e:
        out.append(inline(x, notes, emphasis))
        out.append(wrap(x.tail))
    return tidy("".join(out))


def block(e):
    """(text, margin notes) of one element."""
    notes = []
    return tidy(inline(e, notes)), notes


def with_notes(text, notes):
    return "\n\n".join([text, *(f"In the margin: {n}" for n in notes)]) if notes else text


def bare(e):
    return " ".join(tidy(inline(e, [])).replace("*", "").split())


# ---- verse numbers -------------------------------------------------------------------------------------------------
LEAD = re.compile(r"^(?:The [Tt]ext\. )?(?:[^\w\s]\s*)*(?:(?:[VUƲ]er[sſ]?e?)\.? *)?(\d{1,3})(?!\d)")


def lead(text):
    m = LEAD.match(text.replace("*", ""))
    return int(m.group(1)) if m else None


def quoted_numbers(e):
    """The verse numbers printed in a quotation of the Bible text. The first verse of a chapter often has none."""
    out = []
    parts = list(e.iter(TEI + "p"))
    unnumbered = len(parts) > 1 and not parts[0].get("n") and not lead(bare(parts[0])) and "2" in (parts[1].get("n"), str(lead(bare(parts[1]))))
    if unnumbered:
        out.append(1)
    for x in [e, *e.iter(TEI + "p"), *e.iter(TEI + "l")]:
        n = lead(bare(x)) if x is not e or not list(e.iter(TEI + "p")) else None
        if x.get("n", "").isdigit():
            n = int(x.get("n"))
        if n:
            out.append(n)
    for x in e.iter(TEI + "bibl"):
        n = lead(bare(x))
        if n:
            out.append(n)
    return sorted(set(out))


def printed_title(first, last):
    if last > first:
        return f"Verses {first}-{last} as this volume prints them"
    return f"Verse {first} as this volume prints it"


# ---- one book ------------------------------------------------------------------------------------------------------
class Book:
    """Collects entries of one book, in order, following the chapter and verse as the volume goes along."""

    def __init__(self, book, faults):
        self.book, self.faults, self.chapters = book, faults, collections.defaultdict(list)
        self.counts = kjv_counts()
        self.c, self.v, self.ve, self.entry = 0, 0, 0, None
        self.pending = []  # headings waiting for the entry they head
        self.quoting = None  # the quotation just added, which a following one joins
        self.headed = set()  # chapters the volume gives a heading of their own, known before the walk

    def last(self):
        return max(c for b, c in self.counts if b == self.book)

    def chapter(self, c):
        if c != self.c:
            self.c, self.v, self.ve, self.entry, self.quoting = c, 0, 0, None, None

    def restart(self, n, quoted=False, after=None):
        """A verse number far below the last one, where the volume prints no chapter heading, is the next chapter."""
        if not self.v:
            return
        last = after or self.v
        at = self.c or 1
        if (n < last - 5 and (last >= self.counts[(self.book, at)] - 4 or (quoted and n <= 5)) and at < self.last()
                and at + 1 not in self.headed):
            self.faults.append(f"{self.book} {at}:{self.v}: numbering restarts at {n}, taken as chapter {at + 1}")
            self.c, self.v, self.ve, self.entry, self.quoting = at + 1, 0, 0, None, None

    def add(self, text, **keys):
        if not text:
            return
        if self.pending:
            text, self.pending = "\n\n".join([*self.pending, text]), []
        self.entry, self.quoting = {**keys, "text": text}, None
        self.chapters[self.c or 1].append(self.entry)

    def append(self, text):
        if not text:
            return
        self.quoting = None
        if self.entry is None:
            self.add(text, **({"vs": self.v, "ve": max(self.v, self.ve)} if self.v else {"kind": "intro", "title": "Introduction"}))
        else:
            self.entry["text"] = "\n\n".join([self.entry["text"], *self.pending, text])
            self.pending = []

    def quote(self, numbers, text):
        """A passage of the Bible as the volume prints it: the start of a section."""
        count = self.counts.get((self.book, self.c or 1), 0)
        if numbers:
            self.restart(numbers[0], quoted=True, after=self.ve)
            count = self.counts[(self.book, self.c or 1)]
        good = [n for n in numbers if n <= count]
        if good and len(good) > 1 and good[-1] - good[0] > 40:
            good = good[:1]
        first = good[0] if good else (1 if not self.v else self.v + 1)
        first = min(first, count or first)
        self.v, self.ve = first, max(good[-1] if good else first, first)
        q = self.quoting
        if q is None:
            self.add(text, vs=self.v, ve=self.ve, kind="notes", title="")
            q = self.entry
        else:  # several verses quoted one by one make one section
            q["text"] = "\n\n".join([q["text"], text])
            q["vs"], q["ve"] = min(q["vs"], self.v), max(q["ve"], self.ve)
            self.v, self.ve = q["vs"], q["ve"]
        q["title"] = printed_title(q["vs"], q["ve"])
        self.quoting, self.entry = q, None

    def comment(self, n, text):
        """A paragraph of comment; n is the verse number it begins with, if any."""
        if n:
            self.restart(n, quoted=self.book == "Josh")
        count = self.counts.get((self.book, self.c or 1), 0)
        inside = n and self.v <= n <= self.ve
        onward = n and self.v <= n <= min(count, max(self.ve, self.v) + 6)
        first = n and self.entry is None and n <= count  # the first comment after a passage whose start is lost
        if n and (inside or onward or first) and not (self.entry and self.entry.get("vs") == n):
            end = max(self.ve, n)
            self.v, self.ve = n, end
            self.entry = None
            self.add(text, vs=n, ve=n)
        else:
            self.append(text)

    def finish(self, intro):
        if self.pending:
            self.append(self.pending.pop())
        for entries in self.chapters.values():
            # a comment covers the verses up to the next one numbered, within its quoted section
            section, last = 0, None
            for e in entries:
                if e.get("kind") == "notes":
                    section, last = e["ve"], None
                elif "vs" in e:
                    if last and e["vs"] > last["vs"]:
                        last["ve"] = e["vs"] - 1
                    last = e
                    e["_end"] = section
            for i, e in enumerate(entries):
                end = e.pop("_end", 0)
                if end > e.get("ve", 0) and not any("vs" in x and x.get("kind") != "notes" for x in entries[i + 1:]
                                                     if x.get("vs", 0) <= end):
                    e["ve"] = end
        if intro:
            self.chapters[min(self.chapters)][:0] = intro
        return {str(c): self.chapters[c] for c in sorted(self.chapters)}


def headings(e):
    """The chapters that have a heading of their own under an element."""
    return {int(re.sub(r"\D", "", d.get("n"))) for d in e.iter(TEI + "div")
            if d.get("type") == "chapter" and re.sub(r"\D", "", d.get("n", ""))}


def walk(e, book):
    """Feed the elements of a commentary division to the Book in document order."""
    name, kind = tag(e), e.get("type", "")
    if name == "div" and kind == "chapter":
        n = re.sub(r"\D", "", e.get("n", ""))
        if n:
            book.chapter(int(n))
    if name == "div" and kind == "verse" and e.get("n", "").isdigit():
        book.restart(int(e.get("n")))
    if name in ("div", "body", "argument") or (name == "p" and e.find(TEI + "table") is not None):
        for x in e:
            walk(x, book)
        return
    if name in ("pb", "milestone"):
        return
    if name == "head":
        text, notes = block(e)
        if text:
            book.pending.append(with_notes(text, notes))
        return
    text, notes = block(e)
    text = with_notes(text, notes)
    if name in ("q", "epigraph"):
        book.quote(quoted_numbers(e), text)
    elif name == "p":
        n = int(e.get("n")) if e.get("n", "").isdigit() else lead(bare(e))
        if book.book == "Josh" and not n and book.entry is None and not book.v and not is_lemma(e):
            n = 1  # a chapter's first verse is printed without its number
        if book.book == "Josh" and n and not is_lemma(e):
            # Joshua prints the Bible text as plain numbered paragraphs
            if book.quoting and n > book.ve - 5:  # else the numbering began again
                q = book.quoting
                q["text"] += "\n\n" + text
                q["ve"] = book.ve = max(book.ve, n)
                q["title"] = printed_title(q["vs"], book.ve)
            else:
                book.quote([n], text)
        else:
            book.comment(n, text)
    else:
        book.append(text)


def is_lemma(p):
    """A comment of the Joshua volume begins with the words it explains in italics."""
    hi = p.find(TEI + "hi")
    if hi is None or len("".join((p.text or "").split())) > 4:
        return False
    return ")" in "".join(hi.itertext()) + (hi.tail or "")[:2]


# ---- the Gospels ---------------------------------------------------------------------------------------------------
GOSPELS = ("Matt", "Mark", "Luke")


def folded(s):
    s = re.sub(r"[^a-z ]", "", s.lower().replace("ſ", "s").replace("v", "u").replace("j", "i").replace("y", "i"))
    return {re.sub(r"(.)\1+", r"\1", w).rstrip("e") for w in s.split() if len(w) > 2}


def kjv_words():
    books = {b["osisID"]: b["chapters"] for b in json.loads(KJV.read_text(encoding="utf-8"))["books"]}
    out = {}
    for b in (*GOSPELS, "John"):
        for chapter in books[b]:
            for verse in chapter["verses"]:
                text = verse.get("t") or " ".join(t[0] for t in verse.get("tokens", []))
                out[(b, chapter["n"], verse["n"])] = folded(text)
    return out


def cell_verses(cell):
    """([(verse number, its printed text)], header chapter or None) of one cell of a harmony table."""
    verses = []
    for p in cell.iter(TEI + "p"):
        text = bare(p)
        n = int(p.get("n")) if p.get("n", "").isdigit() else lead(text)
        if n:
            verses.append((n, text))
    m = re.match(r"^(?:Mat|Mar|Luk|Luc)\w*\.? *(\d+)", bare(cell))
    return verses, int(m.group(1)) if m else None


def runs(book, verses, faults):
    """The passages in a cell: runs of numbers in small steps (a cell may go on into the next chapter). A lone number
    out of order is a misprint and starts no passage of its own."""
    out = [[verses[0]]]
    for n, text in verses[1:]:
        if 0 < n - out[-1][-1][0] <= 3:
            out[-1].append((n, text))
        else:
            out.append([(n, text)])
    good = [r for r in out if len(r) > 1] or [max(out, key=len)]
    if len(out) > 1:
        faults.append(f"harmony {book}: verse numbers {[n for n, _ in verses]} read as "
                      + ", ".join(f"{r[0][0]}-{r[-1][0]}" for r in good))
    return good


def place(column, run, header, current, words, counts, faults):
    """(gospel, chapter, first, last) of a run. The verse text printed is compared with the KJV in every chapter that
    has those verses. The column, its heading and the chapter before break near ties: a row that lacks a cell shifts
    the others into the wrong column, so the column alone is not trusted."""
    first, last = run[0][0], run[-1][0]
    have = folded(" ".join(text for _, text in run))

    def score(at):
        b, c = at
        kjv = set().union(*(words.get((b, c, v), set()) for v in range(first, last + 1)))
        return (len(have & kjv) / max(len(have), 1) + (0.08 if b == column else 0)
                + (0.08 if b == column and c == header else 0) + (0.04 if c == current[b] else 0))

    best = max(((b, c) for b, c in counts if b in GOSPELS and last <= counts[(b, c)]), key=score)
    if best[0] != column or (header and best[1] != header):
        faults.append(f"harmony: column {column}{f' chapter {header}' if header else ''}, but the text of verses {first}-{last} "
                      f"is {best[0]} {best[1]} ({score(best):.2f})")
    return (*best, first, last)


# Cells whose printed numbers are wrong or unreadable, told by how they begin; each was set by reading the KJV.
MISPRINTS = {
    "25. VVhen yee therefore shall see the abhomination": [("Matt", 24, 15, 27)],  # printed 25-30, then 21 on
    "1\u2022. VVhosoeuer putteth away his wife": [("Luke", 16, 18, 18)],
    "\u20222 And when Iesus had heard that Iohn": [("Matt", 4, 12, 17)],
    "19. But when Herode the Tetrarch was rebuked": [("Luke", 3, 19, 20), ("Luke", 4, 14, 15)],  # "10." is verse 20
}


def harmony(div, books, faults):
    counts, words = kjv_counts(), kjv_words()
    current = dict.fromkeys(GOSPELS, 1)
    sections, tables, body, front = [], [], [], []

    def close():
        if tables:
            sections.append((list(tables), list(body)))
            tables.clear()
            body.clear()

    for e in div:
        name = tag(e)
        if name in ("pb", "milestone"):
            continue
        if name == "p" and e.find(TEI + "table") is not None:
            if body:
                close()
            notes = []
            loose = tidy("".join([wrap(e.text), *((inline(x, notes) if tag(x) != "table" else "") + wrap(x.tail) for x in e)]))
            tables.extend(e.findall(TEI + "table"))
            if loose:
                body.append(with_notes(loose, notes))
            continue
        text, notes = block(e)
        (body if tables else front).append(with_notes(text, notes))
    close()
    if front:
        books["Matt"].c = 1
        books["Matt"].add("\n\n".join(x for x in front if x), kind="intro", title="The title of the Harmony")
    for tables_, body_ in sections:
        passages, heads = {}, []
        for table in tables_:
            header = [None] * 3
            for row in table.findall(TEI + "row"):
                for at, cell in enumerate(row.findall(TEI + "cell")):
                    i = at % 3  # one row carries headings and text as six cells
                    verses, chapter = cell_verses(cell)
                    header[i] = chapter or header[i]
                    printed, notes = block(cell)
                    if not verses and not any(bare(cell).startswith(k) for k in MISPRINTS):
                        if printed:
                            heads.append(with_notes(printed, notes))
                        continue
                    b = GOSPELS[i]
                    fixed = next((v for k, v in MISPRINTS.items() if bare(cell).startswith(k)), None)
                    found = fixed or [place(b, run, header[i] if not n else None, current, words, counts, faults)
                                      for n, run in enumerate(runs(b, verses, faults))]
                    for n, (gospel, c, first, last) in enumerate(found):
                        current[gospel] = c
                        p = passages.setdefault((gospel, c), [first, last, []])
                        p[0], p[1] = min(p[0], first), max(p[1], last)
                        if not n:  # the cell is kept whole, under its first passage
                            p[2].append(with_notes(printed, notes))
        if not passages:
            faults.append("harmony: a table without verses")
            continue
        title = "; ".join(f"{b} {c}:{a}{f'-{z}' if z > a else ''}" for (b, c), (a, z, _) in passages.items())
        parallel = [f"*{b} {c}:{a}-{z}*\n\n" + "\n\n".join(t) for (b, c), (a, z, t) in passages.items()]
        for (b, c), (a, z, _) in passages.items():
            book = books[b]
            book.c = c
            book.add("\n\n".join([*heads, *parallel]), vs=a, ve=z, kind="notes", title=f"The harmony's text: {title}")
            book.add("\n\n".join(x for x in body_ if x), vs=a, ve=z, title=f"Harmony of {title}")
    for b in GOSPELS:  # in verse order
        for entries in books[b].chapters.values():
            entries.sort(key=lambda e: (e.get("kind") not in ("intro", "preface"), e.get("vs", 0), e.get("ve", 0)))


# ---- the printed subject tables ------------------------------------------------------------------------------------
# The volumes whose table of matters points to chapter and verse (in A16078 it is the last, for the Gospel of John).
# The Harmony's table and Jeremiah's contents point to pages, which the site does not have.
TABLES = {"A17638", "A17640", "A16078", "A17642", "A17643"}
CHAPTER = r"cha(?:p(?:ter)?)?\b[.,]?\s*"
VERSE = r"(?:vers?e?\b[.,]?\s*)?"
# A reference as printed: "7. 3", "60. 6, 7, 10", "8. 37. & 39", "chap. 4. ver. 1. 16". A leaf number ("fol. 33")
# is not in the pattern, so it ends the run and stays unlinked.
RUN = re.compile(rf"(?<![\w.])(?:{CHAPTER})?\d{{1,3}}(?:(?:\s*[.,]\s*|\s+)(?:(?:&|and\b)\s*)?(?:{CHAPTER})?{VERSE}\d{{1,3}})+(?!\d)")
TOKEN = re.compile(rf"(?P<joint>&|and\b|,)|(?P<chapter>{CHAPTER})?{VERSE}(?P<n>\d{{1,3}})")


def link_run(run, book, counts):
    """The run with each reference made a link: the printed characters stay. A number the book has no verse for is
    left as text."""
    found = list(TOKEN.finditer(run))
    spans, chapter, named, i, comma = [], None, False, 0, False
    while i < len(found):
        m = found[i]
        if m["joint"]:
            comma = m["joint"] == ","
            i += 1
            continue
        after = found[i + 1] if i + 1 < len(found) else None
        start = m.start("n")
        if m["chapter"]:  # "cha. 4." names the chapter; what follows are its verses
            chapter, named = int(m["n"]), True
            if not after or after["joint"]:
                i += 1
                continue
            m, i = after, i + 1
        elif not named and not comma and after and not after["joint"]:  # chapter and verse
            chapter, m, i = int(m["n"]), after, i + 1
        v = int(m["n"])
        if chapter and v <= counts.get((book, chapter), 0):
            spans.append((start, m.end("n"), f"{book}.{chapter}.{v}"))
        i, comma = i + 1, False
    for a, z, ref in reversed(spans):
        run = f"{run[:a]}{{{ref}|{run[a:z]}}}{run[z:]}"
    return run


def table(div, book):
    """The printed table as one entry: its headings and its lines, each a paragraph."""
    counts, out = kjv_counts(), []

    def walk_table(e):
        name = tag(e)
        if name in ("pb", "milestone"):
            return
        if name in ("div", "list"):
            for x in e:
                walk_table(x)
            return
        text, notes = block(e)
        if name == "item":
            text = RUN.sub(lambda m: link_run(m.group(0), book, counts), text)
        if text:
            out.append(with_notes(text, notes))

    walk_table(div)
    return {"kind": "intro", "title": "After the commentary: Table of matters", "text": "\n\n".join(out)}


# ---- volumes -------------------------------------------------------------------------------------------------------
def front_entries(text_element, title_prefix=""):
    front = text_element.find(TEI + "front")
    out = []
    for d in front.findall(TEI + "div") if front is not None else []:
        kind = d.get("type", "")
        if kind in FRONT:
            text, notes = block(d)
            if text:
                out.append({"kind": "intro", "title": f"Before the commentary: {title_prefix}{FRONT[kind]}",
                            "text": with_notes(text, notes)})
    return out


def volume(tcp, book, faults):
    """{book: {chapter: [entry]}} of one TCP file."""
    root = load(tcp).find(TEI + "text")
    index = [d for d in root.iter(TEI + "div") if d.get("type") == "index"][-1] if tcp in TABLES else None
    texts = list(root.iter(TEI + "text"))[1:] if root.find(TEI + "group") is not None else [root]
    out = {}
    if tcp == "A16078":
        books = {b: Book(b, faults) for b in (*GOSPELS, "John")}
        intros = collections.defaultdict(list)
        for t in texts:
            body = t.find(TEI + "body")
            for d in body.findall(TEI + "div"):
                if d.get("type") == "harmony_of_the_synoptic_Gospels":
                    intros["Matt"] += front_entries(t, "Harmony: ")
                    harmony(d, books, faults)
                elif d.get("type") == "commentary_on_gospel_of_John":
                    intros["John"] += front_entries(t)
                    books["John"].headed |= headings(d)
                    for x in d:
                        walk(x, books["John"])
                else:
                    sys.exit(f"{tcp}: unknown division {d.get('type')}")
        intros["John"].append(table(index, "John"))
        return {b: books[b].finish(intros[b]) for b in books}
    if tcp == "A17683":
        texts = texts[:1]  # the second text is Augustin Marlorat on 2 and 3 John, not Calvin
    b = Book(book, faults)
    intro = []
    for t in texts:
        intro += front_entries(t)
        body = t.find(TEI + "body")
        divs = body.findall(TEI + "div")
        b.headed |= headings(body)
        for d in divs:
            if tcp == "A17649" and d.get("type") == "argument":
                text, notes = block(d)
                intro.append({"kind": "intro", "title": "Calvin's argument", "text": with_notes(text, notes)})
                continue
            if tcp == "A17649":
                inner = d.findall(TEI + "div")
                jude = not any(x.get("type") == "chapter" for x in inner)
                j = Book("Jude", faults) if jude else b
                jude_intro = []
                if jude:
                    j.chapter(1)
                else:
                    j.headed |= headings(d)
                for x in d:
                    if x.get("type") == "argument":
                        text, notes = block(x)
                        (jude_intro if jude else intro).append({"kind": "intro", "title": "Calvin's argument",
                                                               "text": with_notes(text, notes)})
                    elif tag(x) in ("head", "trailer"):
                        j.append(block(x)[0])
                    else:
                        walk(x, j)
                if jude:
                    out["Jude"] = j.finish(jude_intro)
                continue
            if tcp == "A17648":
                b.chapter(1)
            for x in d:
                if tag(x) == "div" and x.get("type") == "part" and tcp == "A17648":
                    b.chapter(4)
                walk(x, b)
    if index is not None:
        intro.append(table(index, book))
    out[book] = b.finish(intro)
    return out


def convert():
    """({book: {chapter: [entry]}}, [what the parser had to decide])"""
    data, faults = {}, []
    for tcp, (book, year) in VOLUMES.items():
        for b, chapters in volume(tcp, book, faults).items():
            data[b] = chapters
    from canon import ORDER
    return {b: data[b] for b in ORDER if b in data}, faults


def build():
    data, faults = convert()
    d = ROOT / "content" / "commentary" / "calvin"
    d.mkdir(parents=True, exist_ok=True)
    meta = {
        "id": "calvin", "type": "commentary", "lang": "en", "license": "CC0 1.0 (transcription); the work is public domain",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "name": "John Calvin: Commentaries (early English translations)",
        "short": "Calvin", "order": 5,
        "description": "Calvin on Joshua, Isaiah, Jeremiah 1-5, Daniel 1-6, Jonah, the Gospels, Acts, Romans, Galatians, "
                       "Philippians, Colossians, 1 John and Jude, in English translations printed 1570-1620.",
        "caveat": "Old spelling, as printed. • and 〈◊〉 mark letters and words the transcribers could "
                  "not read; some pages are missing, most in Isaiah, and are marked where they fall. The Daniel volume is its translator's abridgement. The Gospels of Matthew, Mark and Luke "
                  "are explained together, so one comment appears under each.",
        "attribution": "John Calvin; translators as on each title page. Transcription: Text Creation Partnership (CC0). "
                       "Changes: long s written as s; margin notes moved after their comment; verse ranges assigned.",
        "source": "Text Creation Partnership (EEBO-TCP) " + ", ".join(VOLUMES),
        "source_url": "https://github.com/textcreationpartnership", "file": "commentary.generated.json"}
    for name, obj in (("meta.json", meta), (meta["file"], data)):
        (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  calvin: {len(data)} books, {sum(map(len, data.values()))} chapters, "
          f"{sum(len(e) for b in data.values() for e in b.values())} entries, {len(faults)} parser decisions")
    if "-v" in sys.argv:
        print("\n".join(faults))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": lambda: fetch("--accept" in sys.argv), "import": build}.get(command, lambda: sys.exit(__doc__))()
