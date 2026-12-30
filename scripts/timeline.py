#!/usr/bin/env python3
"""The timeline: Bible events beside world and church history, all dated by published works.

    python3 scripts/timeline.py fetch    # download the pinned files into sources/timeline/ (config/timeline.json)
    python3 scripts/timeline.py import   # convert into content/timeline/history/ (no network)

Tracks, and where every date and word comes from:
    bible    Theographic Bible Metadata's events (CC BY-SA 4.0; the map's copy in sources/places/theographic/): title, start,
             length and verses. Only those whose year can be counted from the Bible's own numbers (config/timeline-counted.json).
    jones    the rest of those events: their years rest on Floyd Nolen Jones's and Theographic's chronology.
    ussher   James Ussher's Annals of the World, the 1658 printing (scripts/timeline_ussher.py).
    hales    the five years of Hales's chronology in Easton's Bible Dictionary.
    creation the other creation dates Easton lists, and the longest and shortest in the Encyclopaedia Britannica of 1911.
    empire   the great empires, with the years Hurlbut's Bible Atlas gives them (in the Library).
    world    John Rudd's Chronology of Universal History, at the end of each volume of The Great Events by Famous Historians
             (1905), volumes 1 to 10: 5867 BC to AD 1608. Every entry, in the book's words.
    manuscript, translation, edition
             when manuscripts, translations and printed Hebrew and Greek texts were made, and what from
             (scripts/timeline_texts.py, config/timeline-texts.json).
    church   the chapters and sections of church histories in the Library whose headings give a date (Schaff, Robertson).
We add nothing to the wording. config/timeline.json holds what is ours: which entries are shown first when there is little
room, and which pages of the Library an entry leads to. Each such line names the entry by its year and some of its words, and
the import stops if they no longer match. Check the result with python3 scripts/verify/timeline.py.

content/timeline/history/events.json.gz
    [event, ...] in order of time. An event: i id, k track, y first year, e last year (left out when it is one year), t text,
    d the date as the source prints it (world), m the same where the year had to be worked out from it (chronologies), w the year of the
    world beside it when m is a misprint, c how a
    Bible year is counted ({f: event it is counted from, v: verses, x: 1 when it has no number of its own}; {} where the
    counting starts), u 1 when the source marks it uncertain, n the source's footnote,
    v verses (runs), p rank (0 shown first, then 1, 2), s [volume, title of the article] of the Great Events,
    l links into the Library: {item, page} for a book, {item, w, b, c} for a background work (c: words of the division).
    Manuscripts, translations and printed texts also have: a [[source, its words, first year, last year], ...], each dating (the
    first is y and e), f [[source, its words], ...] what it was made from, r the ids of the
    entries it was made from, b the manuscripts and Bibles of the site that show it, h the address of its page in a catalogue.
    The sources are in meta.json, by the same keys.
    Years are numbered as ISO 8601 does: 0 is 1 BC.
"""
import gzip
import hashlib
import json
import re
import sys
import time
import unicodedata
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import ORDER  # noqa: E402
from places_routes import runs, theo  # noqa: E402
import timeline_texts  # noqa: E402
import timeline_ussher  # noqa: E402
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "timeline"
CONFIG = ROOT / "config" / "timeline.json"
COUNTED = ROOT / "config" / "timeline-counted.json"
OUT = ROOT / "content" / "timeline" / "history"


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


# The lines of the timeline from top to bottom, and which are shown until the reader chooses.
TRACKS = [("bible", "Bible", 1), ("jones", "Jones (Theographic)", 1), ("ussher", "Ussher", 1), ("hales", "Hales", 0),
          ("creation", "Other creation dates", 0), ("empire", "Empires", 1), ("world", "World history", 1), ("church", "Church history", 1),
          ("manuscript", "Manuscripts", 1), ("translation", "Translations", 1), ("edition", "Printed Hebrew and Greek texts", 0)]


def pinned(v):
    f = RAW / v["file"]
    if not f.exists():
        sys.exit(f"sources/timeline/{v['file']} is missing: run python3 scripts/timeline.py fetch")
    data = f.read_bytes()
    data = gzip.decompress(data) if f.suffix == ".gz" else data
    if hashlib.sha256(data).hexdigest() != v["sha256"]:
        sys.exit(f"sources/timeline/{v['file']} differs from the SHA-256 in config/timeline.json")
    return data


def raw(v):
    """A volume of the Great Events, checked against its pin, as text."""
    data = pinned(v)
    return data.decode(re.search(rb"charset=[\"']?([\w-]+)", data)[1].decode())


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    cfg = config()
    for v in [*cfg["volumes"], cfg["ussher"], cfg["britannica"], json.loads(timeline_texts.CONFIG.read_text(encoding="utf-8"))["schaff_herzog"]]:
        f = RAW / v["file"]
        if not f.exists():
            request = urllib.request.Request(v["url"], headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != v["sha256"]:
                sys.exit(f"{v['url']}: differs from the SHA-256 in config/timeline.json")
            f.write_bytes(gzip.compress(data, 9, mtime=0) if f.suffix == ".gz" else data)
            print("  fetched", v["file"])
            time.sleep(5)
        pinned(v)


# ---- the Great Events' chronologies ----------------------------------------------------------------------------------
BLOCK = {"p", "center", "h1", "h2", "h3", "h4", "h5", "div", "td", "pre", "hr", "blockquote"}
VOID = {"br", "hr", "img", "meta", "link", "input"}
MARK = "\x01"  # stands before and after a footnote's number


class Paragraphs(HTMLParser):
    """The text of each paragraph; page numbers are left out and footnote numbers marked."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.open = [""], []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK:
            self.out.append("")
        if tag in VOID:
            self.out[-1] += " "
            return
        a = dict(attrs)
        note = tag == "a" and re.match(r"#(footnote|note-?\d)", a.get("href") or "", re.I)
        kind = "page" if a.get("class") in ("pagenum", "newpage") else "note" if note else ""
        self.open.append((tag, kind))
        if note:
            self.out[-1] += MARK

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i][0] == tag:
                if any(kind == "note" for _, kind in self.open[i:]):
                    self.out[-1] += MARK
                del self.open[i:]
                break
        if tag in BLOCK:
            self.out.append("")

    def handle_data(self, data):
        if not any(kind == "page" for _, kind in self.open):
            self.out[-1] += data


def paragraphs(html):
    starts = [m.start() for m in re.finditer(r"CHRONOLOGY\s+OF\s+UNIVERSAL", html) if "JOHN RUDD" in html[m.start():m.start() + 900]]
    p = Paragraphs()
    p.feed(html[starts[-1]:])
    return [t for t in (re.sub(r"\s+", " ", x).strip() for x in p.out) if t]


NOTE = re.compile(rf"\[?{MARK}\W*(\w+)\W*{MARK}\]?|\[(\d+|[A-Z])\]")
END = re.compile(r"END OF VOLUME|FOOTNOTES?:?$|\*\*\* ?END|End of (the )?Project Gutenberg", re.I)
# the year or years, then what the book sets beside them: (before), (1055; 1080 common chronology), *, [Est]
DATE = re.compile(r"(\d{1,4})(?:-(\d{1,4}))?((?:\s*(?:\([^)]*\)|\*|\[Est\]))*)\s*\.?\s*((?:\*|\[Est\]|\(\d{3,4}\)\.?)*)\s*")


def footnotes(text, after):
    """{number: text} of the footnotes: bracketed within the text ("[A] Date uncertain."), or listed after it."""
    found = {}
    for t in text + after:
        m = re.match(r"\[Footnote:? ?(\d+):? (.*)\]$|\[(\d+|[A-Z])\] (.*)$", t)
        if m:
            found[m[1] or m[3]] = m[2] or m[4]
    for t in after:
        m = re.match(r"(\d+) (?:\(return\) )?(.+)$", t)
        if m:
            found[m[1]] = m[2]  # where numbers start again for each article, the chronology's are the last
    return found


def world(cfg):
    out = []
    for v in cfg["volumes"]:
        lines = paragraphs(raw(v))
        first = next(i for i, t in enumerate(lines) if t in ("B.C.", "A.D."))
        last = next(i for i, t in enumerate(lines) if i > first and END.match(t))
        notes = footnotes(lines[first:last], lines[last:])
        era, year, end, date, n = "", None, None, "", 0
        for t in lines[first:last]:
            if t in ("B.C.", "A.D."):
                era = t
                continue
            if re.match(r"\[(Footnote|[A-Z]\] Date)", t):
                continue
            marks = [a or b for a, b in NOTE.findall(t)]
            t = re.sub(r"\s+([,.;])", r"\1", re.sub(r" {2,}", " ", NOTE.sub("", t))).strip()
            m = DATE.match(t)
            if m and m[1]:
                a, b = int(m[1]), m[2]
                if b:  # 325-4 is 325 to 324
                    b = int(m[1][:-len(b)] + b) if len(b) < len(m[1]) else int(b)
                year, end = (1 - a, 1 - b if b else None) if era == "B.C." else (a, b)
                date = " ".join((m[1] + (f"-{m[2]}" if m[2] else "") + " " + m[3] + m[4]).split())
                t = t[m.end():]
                if not t:
                    continue
            n += 1
            text = [notes[x] for x in marks if x in notes]
            if [x for x in marks if x not in notes]:
                sys.exit(f"volume {v['volume']}: footnote {marks} not found: {t[:60]}")
            see = re.search(r"([\"“]?)([A-Z][^\"”]{3,}?)[,.]?[\"”]?[,.]?\s*(?:See\s+)?\b[ivxI]+, ?[\dI]+\.?$", t)
            e = {"i": f"w{v['volume']}.{n}", "k": "world", "y": year, "e": end, "t": t, "d": f"{date} {era}" if era == "B.C." else f"{era} {date}",
                 "u": 1 if re.search(r"\*|\[Est\]", date + t) or any("uncertain" in x for x in text) else None,
                 "n": " ".join(x for x in text if x.strip(". ") != "Date uncertain") or None,
                 "p": 1 if see else 2, "s": v["volume"] if see else None}
            out.append(e)
    return out


# ---- the Bible -------------------------------------------------------------------------------------------------------
def years(duration):
    m = re.fullmatch(r"(?:([\d.]+)Y)?(?:\d+M)?(?:\d+W)?(?:\d+D)?", duration)
    if not m:
        sys.exit(f"length not understood: {duration}")
    return int(float(m[1] or 0))


def bible():
    counts = kjv_counts()
    refs = {}
    for v in theo("verses"):
        b, c, n = v["fields"]["osisRef"].split(".")
        if not 0 < int(n) <= counts.get((b, int(c)), 0):
            sys.exit(f"{v['fields']['osisRef']} is not a verse in the KJV numbering used here")
        refs[v["id"]] = (v["fields"]["osisRef"], int(v["fields"]["verseID"]))
    out = []
    for r in theo("events"):
        f = r["fields"]
        y = int(re.match(r"-?\d+", f["startDate"])[0])
        length = years(f["duration"])
        verses = sorted({refs[x] for x in f["verses"]}, key=lambda o: o[1])
        out.append({"i": f"b{f['eventID']}", "k": "bible", "y": y, "e": y + length if length > 1 else None, "t": f["title"],
                    "v": runs(verses), "p": 1 if len(verses) >= 20 else 2, "o": f["sortKey"], "z": len(verses)})
    return out


def kjv():
    books = json.loads((ROOT / "content" / "bible" / "kjv" / "text.json").read_text(encoding="utf-8"))["books"]
    return {v["osisID"]: v["text"] for b in books for c in b["chapters"] for v in c["content"] if v["type"] == "verse"}


def count(events):
    """Which Bible events can be dated by counting (config/timeline-counted.json), with the verses; the rest go to Jones."""
    cfg = json.loads(COUNTED.read_text(encoding="utf-8"))
    by, text = {e["i"]: e for e in events}, kjv()
    letters = lambda s: re.sub(r"\W+", " ", s).lower()  # noqa: E731

    for row in cfg["steps"]:
        e = by[f"b{row[0]}"]
        if len(row) == 1:
            e["c"] = {}
            continue
        _, start, number, ref, words = row
        if letters(words) not in letters(text[ref]):
            PROBLEMS.append(f"timeline-counted.json: {ref} does not say {words!r}")
        apart = abs(e["y"] - by[f"b{start}"]["y"])
        if abs(apart - number) > 1:
            PROBLEMS.append(f"timeline-counted.json: {e['t']} is {apart} years from {by[f'b{start}']['t']}, not {number}")
        e["c"] = {"f": f"b{start}", "v": [ref]}
    for some, start, refs in cfg["around"]:
        if not all(ref in text for ref in refs):
            PROBLEMS.append(f"timeline-counted.json: no such verse in {refs}")
        for x in some:
            a, _, z = str(x).partition("-")
            for n in range(int(a), int(z or a) + 1):
                e = by.get(f"b{n}")
                if e:
                    if "c" in e:
                        PROBLEMS.append(f"timeline-counted.json: {n} is there twice")
                    e["c"] = {"f": f"b{start}", "v": refs, "x": 1}
    for e in events:
        at, steps = e, 0
        while at.get("c"):
            at, steps = by[at["c"]["f"]], steps + 1
            if steps > 60 or "c" not in at:
                PROBLEMS.append(f"timeline-counted.json: {e['t']} does not lead back to a start")
                break
        if "c" not in e:
            e["k"] = "jones"


# ---- chronologies ------------------------------------------------------------------------------------------------------
BOOKS = {"Gen": "Gen", "Exod": "Exod", "Levit": "Lev", "Num": "Num", "Numb": "Num", "Deut": "Deut", "Iosh": "Josh", "Josh": "Josh", "Iudg": "Judg",
         "Judg": "Judg", "Ruth": "Ruth", "1 Sam": "1Sam", "2 Sam": "2Sam", "1 King": "1Kgs", "2 King": "2Kgs", "1 Kings": "1Kgs", "2 Kings": "2Kgs",
         "1 Chron": "1Chr", "2 Chron": "2Chr", "Ezra": "Ezra", "Nehem": "Neh", "Esth": "Esth", "Esther": "Esth", "Iob": "Job", "Job": "Job",
         "Psal": "Ps", "Esay": "Isa", "Isa": "Isa", "Ier": "Jer", "Jer": "Jer", "Ezek": "Ezek", "Ezech": "Ezek", "Dan": "Dan", "Hos": "Hos", "Amos": "Amos",
         "Hag": "Hag", "Zach": "Zech", "Mal": "Mal", "Mat": "Matt", "Math": "Matt", "Matth": "Matt", "Mark": "Mark", "Luk": "Luke", "Luke": "Luke",
         "Ioh": "John", "Joh": "John", "John": "John", "Act": "Acts", "Acts": "Acts", "Rom": "Rom", "1 Cor": "1Cor", "2 Cor": "2Cor", "Gal": "Gal",
         "Heb": "Heb", "Hebr": "Heb"}
CITED = re.compile(r"(?<![\w.])((?:[12] )?(?:" + "|".join(sorted({b.split()[-1] for b in BOOKS}, key=len, reverse=True)) + r"))\.? (\d{1,3})\. ?(?:v|ver|vers|verse)?\.? ?(\d{1,3})(?!\d)")


def ussher(cfg):
    """The verses are those the paragraph itself cites, "[Gen. 5. v. 3.]"."""
    rows, problems = timeline_ussher.paragraphs(pinned(cfg["ussher"]), cfg["ussher"])
    PROBLEMS.extend(problems)
    counts, out = kjv_counts(), []
    for n, y, printed, beside, text, notes in rows:
        refs = []
        for m in CITED.finditer(text):
            b = BOOKS.get(m[1])
            if b and 0 < int(m[3]) <= counts.get((b, int(m[2])), 0):
                refs.append(f"{b}.{m[2]}.{m[3]}")
        out.append({"i": f"u{n}", "k": "ussher", "y": y, "t": timeline_ussher.cut(text), "n": notes or None, "v": list(dict.fromkeys(refs))[:12] or None,
                    "m": printed if beside or "World" in printed else None, "w": beside, "p": 1 if y < 1 and refs else 2})
    return out


def creations(cfg):
    """Hales's dates and the other creation dates in Easton's article Chronology, and the extremes the Britannica names."""
    entries = json.loads((ROOT / "content" / "lexicon" / "easton" / "dictionary.json").read_text(encoding="utf-8"))
    entries = entries if isinstance(entries, list) else next(v for v in entries.values() if isinstance(v, list))
    article = next(e["definition"] for e in entries if e["word"] == "Chronology")
    out = []
    for n, (title, row) in enumerate(cfg["hales"], 1):
        if f"| {row}" not in article:
            PROBLEMS.append(f"Easton's table has no row {row!r}")
        out.append({"i": f"h{n}", "k": "hales", "y": 1 - int(row.split()[-1]), "t": title, "p": 0, "q": "easton"})
    listed = article[article.index("From Creation to 1894."):]
    for n, name in enumerate(cfg["creations"], 1):
        found = re.search(re.escape(name) + r", (\d),(\d{3})[;.]", listed)
        if not found:
            PROBLEMS.append(f"Easton's list has no {name!r}")
            continue
        years = int(found[1] + found[2])
        out.append({"i": f"o{n}", "k": "creation", "y": 1894 - years + 1, "t": f"Creation: {name}", "p": 0, "q": "easton",
                    "m": f"From Creation to 1894 … {found[0][:-1]}"})
    page = pinned(cfg["britannica"]).decode()
    quote = re.search(r"Des Vignoles, in the preface to his ''Chronology of Sacred History'', asserts that he collected upwards of two hundred "
                      r"different calculations, the shortest of which reckons only (3483) years between the creation of the world and the "
                      r"commencement of the vulgar era and the longest (6984)\.", page)
    for n, which in ((1, "the shortest"), (2, "the longest")):
        out.append({"i": f"o{90 + n}", "k": "creation", "y": 1 - int(quote[n]), "t": f"Creation: {which} of two hundred calculations (Des Vignoles)",
                    "p": 0, "q": "britannica", "m": quote[0].replace("''", "")})
    return out


# ---- church histories in the Library ---------------------------------------------------------------------------------
YEAR = re.compile(r"(?<!\d)(?:1[0-6]\d\d|[1-9]\d\d)(?!\d)|(?<=A\.D\. )\d\d(?!\d)|(?<=AD )\d\d(?!\d)|(?<=a\.d\. )\d\d(?!\d)")


def plain(x):
    return x if isinstance(x, str) else "".join(map(plain, x[-1])) if isinstance(x[-1], list) else ""


def headings(nodes):
    """The sections of a background work: (heading, the division it can be opened at or None). Where the page prints its own
    heading ("§ 120. The Council of Nicaea, 325.") that is taken, else the division's name."""
    def walk(nodes):
        for x in nodes:
            if isinstance(x, list):
                if x[0] == "t":
                    yield "t", x[1]
                elif x[0] in ("p", "h") and re.match(r"§ ?\d+\.", plain(x).strip()) and len(plain(x)) < 170:
                    yield "h", re.sub(r"^§ ?\d+\.\s*", "", re.sub(r"\s+", " ", plain(x)).strip())
                elif isinstance(x[-1], list) and x[0] != "note":
                    yield from walk(x[-1])
    waiting = None
    for kind, text in walk(nodes):
        if kind == "t":
            if waiting:
                yield waiting, waiting
            waiting = text
        else:
            yield text, waiting
            waiting = None
    if waiting:
        yield waiting, waiting


def church(cfg):
    out = []
    for w in cfg["church"]:
        folder = ROOT / "content" / "background" / w["item"]
        data = json.loads(gzip.decompress((folder / f"{w['work']}.en.json.gz").read_bytes()))
        seen = set()
        for b, book in enumerate(data["books"]):
            found = [(book["label"], None)] if w.get("chapters") else list(headings(book["nodes"]))
            for title, jump in found:
                name = re.sub(r"^Part \w+: Chapter \d+\. ", "", title) if w.get("chapters") else title
                key = re.sub(r"\W", "", name).lower()
                numbers = [int(m[0]) for m in YEAR.finditer(name)]
                if not numbers or key in seen or any(x in name for x in w.get("leave_out", {})):
                    continue
                seen.add(key)
                a, b2 = numbers[0], numbers[-1]
                if not w["from"] <= a <= b2 <= w["to"]:
                    sys.exit(f"{w['item']} {w['work']}: years {numbers} outside {w['from']}-{w['to']}: {title}")
                out.append({"i": f"c-{w['work']}-{b}-{len(seen)}", "k": "church", "y": a, "e": b2 if b2 > a else None, "t": name, "p": 1,
                            "l": [{k: v for k, v in {"item": w["item"], "w": w["work"], "b": b, "c": jump}.items() if v is not None}]})
    return out


# ---- what is ours: what is shown first, and links into the Library ---------------------------------------------------
PROBLEMS = []  # lines of config/timeline.json that no longer match the sources


def year_of(text):
    """"539 BC" -> -538, "AD 70" -> 70."""
    return 1 - int(text[:-3]) if text.endswith(" BC") else int(text[3:])


def find(events, year, words, track=None):
    got = [e for e in events if e["y"] == year_of(year) and words in e["t"] and (not track or e["k"] == track)]
    if len(got) != 1:
        PROBLEMS.append(f"{len(got)} events in {year} have the words {words!r}")
    return got[0] if len(got) == 1 else {}


def book_page(item, page):
    pages = json.loads((ROOT / "content" / "guide" / item / "guide.json").read_text(encoding="utf-8"))["pages"]
    found = next((p for p in pages if p["id"] == page), None)
    return found and found["title"] + "".join(json.dumps(b[1], ensure_ascii=False) for b in found["blocks"])


def background_book(item, work, b):
    folder = ROOT / "content" / "background" / item
    f = folder / f"{work}.en.json"
    data = json.loads(f.read_bytes() if f.exists() else gzip.decompress((folder / f"{work}.en.json.gz").read_bytes()))
    book = data["books"][b]
    return book["label"] + "".join(map(plain, book["nodes"]))


def resolve(link, events):
    """A link of the config as the page uses it. What it opens must be there and hold the words given as "has"."""
    if "church" in link:  # the same page as an entry of the church track
        got = [e for e in events if e["k"] == "church" and link["church"] in e["t"]]
        if len(got) != 1:
            PROBLEMS.append(f"{len(got)} church entries have the words {link['church']!r}")
            return None
        return got[0]["l"][0]
    text = book_page(link["item"], link["page"]) if "page" in link else background_book(link["item"], link["w"], link["b"])
    if not text or link["has"] not in text:
        PROBLEMS.append(f"{link} does not hold those words")
    return {k: v for k, v in link.items() if k != "has"}


def curate(events, cfg):
    for year, words in cfg["first"]:
        find(events, year, words)["p"] = 0
    for row in cfg["links"]:
        e = find(events, row["year"], row["event"], "world")
        e["p"] = 0
        e["l"] = [link for link in (resolve(x, events) for x in row["to"]) if link]


# "DAWN OF CIVILIZATION," i, 1: a chronology entry ends with an article's title, its volume in Roman figures and a page
PLACE = re.compile(r"\b([ivx]+), ?[\dIl]+\.?\s*$")


def heading(text):
    text = unicodedata.normalize("NFKD", text.lower().replace("\u00e6", "ae").replace("\u0153", "oe"))
    return re.sub(r"^the(?=[a-z])", "", re.sub(r"[^a-z]", "", text))  # "Foundation of Rome" is "The Foundation of Rome"


def named(text):
    """(volume, the letters of the title) that the end of an entry names, or (None, "")."""
    m = PLACE.search(text)
    if not m:
        return None, ""
    before = re.sub(r"(?:[\s,.\"'\u201d]|\b[Ss]ee\b)+$", "", text[:m.start()])
    words = re.split(r"\b[Ss]ee\b|[\"\u201c]", before)[-1]
    roman = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
    return roman.get(m[1]), heading(words)


def article_links(events):
    """A world entry that names an article of the Great Events also opens that article in the Library (book-great-events,
    scripts/books.py), when exactly one of the articles of that volume has a heading that starts with the words named."""
    pages = json.loads((ROOT / "content" / "guide" / "book-great-events" / "guide.json").read_text(encoding="utf-8"))["pages"]
    start, seen = {}, set()
    for p in pages:
        m = re.match(r"Volume (\d+): (.*)", p["title"])
        title = re.sub(r" \(\d+\)$", "", m[2])
        if (m[1], title) not in seen:  # the first page of an article
            seen.add((m[1], title))
            heads = [v for k, v in p["blocks"][:8] if k == "h"]
            start[p["id"]] = (int(m[1]), [heading(x) for x in [title, *heads]])
    missed = []
    for e in events:
        if e["k"] != "world" or not e.get("s"):
            continue
        volume, words = named(e["t"])
        found = [i for i, (v, heads) in start.items() if v == volume and len(words) > 5 and any(h.startswith(words) for h in heads)]
        if len(found) == 1:
            e.setdefault("l", []).append({"item": "book-great-events", "page": found[0]})
        else:
            missed.append(e["t"][-90:])
    return missed


def empires(cfg):
    """The great empires as Hurlbut's Bible Atlas dates them. The words that give each date are checked."""
    out = []
    for n, b in enumerate(cfg["empires"], 1):
        for page, words in b["words"]:
            if words not in (book_page("book-hurlbut-bible-atlas", page) or ""):
                PROBLEMS.append(f"the Bible Atlas, page {page}, does not say {words!r}")
        out.append({"i": f"e{n}", "k": "empire", "y": year_of(b["from"]), "e": year_of(b["to"]), "t": b["name"], "p": 0,
                    "l": [{"item": "book-hurlbut-bible-atlas", "page": page} for page in dict(b["words"])]})
    return out


def build():
    cfg = config()
    events = bible()
    count(events)
    events += empires(cfg) + world(cfg) + church(cfg) + creations(cfg) + ussher(cfg)
    curate(events, cfg)
    texts, sources = timeline_texts.build(pinned)
    events += texts
    PROBLEMS.extend(f"timeline-texts.json: {x}" for x in timeline_texts.PROBLEMS)
    missed = article_links(events)
    print(f"  timeline: {len(missed)} entries name an article that was not matched")
    if PROBLEMS:
        sys.exit("config/timeline.json:\n  " + "\n  ".join(PROBLEMS))
    order = {k: n for n, k in enumerate(t[0] for t in TRACKS)}
    events = [e for _, e in sorted(enumerate(events), key=lambda x: (order[x[1]["k"]], x[1].get("o", x[1]["y"]), x[0]))]
    events = [{k: v for k, v in e.items() if v is not None and k not in ("o", "z")} for e in events]
    OUT.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(events, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    (OUT / "events.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))
    number = {k: sum(e["k"] == k for e in events) for k in order}
    meta = {"id": "history", "type": "timeline", "name": "Timeline of the Bible and World History", "short": "Timeline", "order": 1,
            "count": len(events), "tracks": [{"id": k, "name": name, "on": on} for k, name, on in TRACKS], "volumes": {str(v["volume"]): f"https://www.gutenberg.org/ebooks/{v['ebook']}" for v in cfg["volumes"]},
            "sources": sources, **cfg["meta"]}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  timeline: {number}, {sum(len(e.get('v', [])) for e in events)} verse runs, {sum(len(e.get('l', [])) for e in events)} links, {len(data)} bytes")
    return events


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
