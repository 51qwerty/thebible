#!/usr/bin/env python3
"""The timeline: Bible events beside world and church history, all dated by published works.

    python3 scripts/timeline.py fetch    # download the pinned files into sources/timeline/ (config/timeline.json)
    python3 scripts/timeline.py import   # convert into content/timeline/history/ (no network)

Tracks, and where every date and word comes from:
    bible    Theographic Bible Metadata's events (CC BY-SA 4.0; the map's copy in sources/places/theographic/): title, start,
             length and verses.
    empire   the great empires, with the years Hurlbut's Bible Atlas gives them (in the Library).
    world    John Rudd's Chronology of Universal History, at the end of each volume of The Great Events by Famous Historians
             (1905), volumes 1 to 10: 5867 BC to AD 1608. Every entry, in the book's words.
    church   the chapters and sections of church histories in the Library whose headings give a date (Schaff, Robertson).
We add nothing to the wording. config/timeline.json holds what is ours: which entries are shown first when there is little
room, and which pages of the Library an entry leads to. Each such line names the entry by its year and some of its words, and
the import stops if they no longer match. Check the result with python3 scripts/verify/timeline.py.

content/timeline/history/events.json.gz
    [event, ...] in order of time. An event: i id, k track, y first year, e last year (left out when it is one year), t text,
    d the date as the source prints it, u 1 when the source marks it uncertain, n the source's footnote,
    v verses (runs), p rank (0 shown first, then 1, 2), s [volume, title of the article] of the Great Events,
    l links into the Library: {item, page} for a book, {item, w, b, c} for a background work (c: words of the division).
    Years are numbered as ISO 8601 does: 0 is 1 BC.
"""
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import ORDER  # noqa: E402
from places_routes import runs, theo  # noqa: E402
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "timeline"
CONFIG = ROOT / "config" / "timeline.json"
OUT = ROOT / "content" / "timeline" / "history"


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def raw(v):
    """A volume of the Great Events, checked against its pin, as text."""
    f = RAW / v["file"]
    if not f.exists():
        sys.exit(f"sources/timeline/{v['file']} is missing: run python3 scripts/timeline.py fetch")
    data = gzip.decompress(f.read_bytes())
    if hashlib.sha256(data).hexdigest() != v["sha256"]:
        sys.exit(f"sources/timeline/{v['file']} differs from the SHA-256 in config/timeline.json")
    return data.decode(re.search(rb"charset=[\"']?([\w-]+)", data)[1].decode())


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for v in config()["volumes"]:
        f = RAW / v["file"]
        if not f.exists():
            request = urllib.request.Request(v["url"], headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != v["sha256"]:
                sys.exit(f"{v['url']}: differs from the SHA-256 in config/timeline.json")
            f.write_bytes(gzip.compress(data, 9, mtime=0))
            print("  fetched", v["file"])
            time.sleep(5)
        raw(v)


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
    events = bible() + empires(cfg) + world(cfg) + church(cfg)
    curate(events, cfg)
    if PROBLEMS:
        sys.exit("config/timeline.json:\n  " + "\n  ".join(PROBLEMS))
    order = {k: n for n, k in enumerate(("bible", "empire", "world", "church"))}
    events = [e for _, e in sorted(enumerate(events), key=lambda x: (order[x[1]["k"]], x[1].get("o", x[1]["y"]), x[0]))]
    events = [{k: v for k, v in e.items() if v is not None and k not in ("o", "z")} for e in events]
    OUT.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(events, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    (OUT / "events.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))
    count = {k: sum(e["k"] == k for e in events) for k in order}
    meta = {"id": "history", "type": "timeline", "name": "Timeline of the Bible and World History", "short": "Timeline", "order": 1,
            "count": len(events), "volumes": {str(v["volume"]): f"https://www.gutenberg.org/ebooks/{v['ebook']}" for v in cfg["volumes"]},
            **cfg["meta"]}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  timeline: {count}, {sum(len(e.get('v', [])) for e in events)} verse runs, {sum(len(e.get('l', [])) for e in events)} links, {len(data)} bytes")
    return events


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
