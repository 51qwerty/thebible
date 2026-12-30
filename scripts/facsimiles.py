#!/usr/bin/env python3
"""Public domain facsimiles on the Internet Archive whose pages print the verses they show.

    python3 scripts/facsimiles.py fetch    read the caption strip of every page (needs Tesseract) into sources/facsimiles/
    python3 scripts/facsimiles.py import   write content/manuscript/*/ from sources/ and config/facsimiles.json (no network)

Printed captions and page headings, pencilled headings and a printed study of the pages are used, and for two Hebrew
codices reference pages read by eye (see anchored()). Where text recognition misses or misreads one, config/facsimiles.json gives it by
page number, read from the page image. Bezae's captions ("Act. Apost. I. 1-8") are all read that way.
"""
import bisect
import json
import re
import statistics
import shutil
import subprocess
import sys
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manuscripts import layout  # noqa: E402
from versify import TABLES, USFM_TO_OSIS, kjv_counts, org_to_english  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "facsimiles"
CONFIG = ROOT / "config" / "facsimiles.json"
IA = "https://iiif.archive.org/iiif"
OUT = ROOT / "content" / "manuscript"
BOOKS = {"Gen": r"Gen(?:esis)?", "Exod": r"Exod(?:us)?", "Lev": r"Lev(?:it)?", "Num": r"Num(?:b)?", "Deut": r"Deut", "Josh": r"Josh(?:ua)?",
         "Judg": r"Judg(?:es)?", "Ruth": r"Ruth", "Hos": r"Hos(?:ea)?", "Amos": r"Amos", "Mic": r"Mic(?:ah)?", "Joel": r"Joel", "Obad": r"Obad(?:iah)?",
         "Jonah": r"Jon(?:ah|as)", "Nah": r"Nah(?:um)?", "Hab": r"Hab(?:ak(?:kuk)?)?", "Zeph": r"Zeph(?:aniah)?", "Hag": r"Hag(?:gai)?",
         "Zech": r"Zech(?:ariah)?", "Mal": r"Mal(?:achi)?", "Matt": r"Matt", "Mark": r"(?:Marc|Mark)", "Luke": r"(?:Luc|Luke)", "John": r"(?:Ioh|Joh|John|Ioann|Joann)",
         "Acts": r"(?:Act|Acta|Acts)"}
NAMES = {"Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy", "Josh": "Joshua", "Judg": "Judges",
         "Hos": "Hosea", "Mic": "Micah", "Obad": "Obadiah", "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai",
         "Zech": "Zechariah", "Mal": "Malachi", "Matt": "Matthew", "Isa": "Isaiah", "Jer": "Jeremiah", "Ezek": "Ezekiel",
         "Lam": "Lamentations", "Josh": "Joshua", "1Sam": "1 Samuel", "2Sam": "2 Samuel", "1Kgs": "1 Kings", "2Kgs": "2 Kings",
         "1Chr": "1 Chronicles", "2Chr": "2 Chronicles", "Neh": "Nehemiah", "Esth": "Esther", "Ps": "Psalm", "Prov": "Proverbs",
         "Eccl": "Ecclesiastes", "Song": "Song of Songs", "Dan": "Daniel", "Phil": "Philippians", "Rom": "Romans",
         "1Cor": "1 Corinthians", "2Cor": "2 Corinthians", "Gal": "Galatians", "Eph": "Ephesians", "Col": "Colossians",
         "1Thess": "1 Thessalonians", "2Thess": "2 Thessalonians", "1Tim": "1 Timothy", "2Tim": "2 Timothy", "Phlm": "Philemon",
         "Heb": "Hebrews", "Jdt": "Judith", "Wis": "Wisdom", "Sir": "Sirach", "Bar": "Baruch", "EpJer": "Letter of Jeremiah",
         "Sus": "Susanna", "Bel": "Bel and the Dragon", "1Macc": "1 Maccabees", "2Macc": "2 Maccabees", "3Macc": "3 Maccabees",
         "4Macc": "4 Maccabees", "2Esd": "2 Esdras", "Jas": "James", "1Pet": "1 Peter", "2Pet": "2 Peter", "1John": "1 John",
         "2John": "2 John", "3John": "3 John", "Rev": "Revelation"}
# The Greek orders Exodus 36-39 differently and numbers it to match, so such a caption cannot be tied to one English chapter.
GREEK_ORDER = ("Exod", range(36, 40))
ROMAN = r"[IVXLivxl]+"
CAPTION = re.compile(r"\b(" + "|".join(f"(?P<b{k}>{v})" for k, v in BOOKS.items()) + r")\b\s?[.,]?\s*(" + ROMAN + r")\s?[.,]\s*(\d{1,2})"
                     r"(?:\s?[-—–]+\s?(?:(" + ROMAN + r")\s?[.,]\s*)?(\d{1,2}))?(?![\dA-Za-z])")


def roman(s):
    total, last = 0, 0
    for ch in reversed(s.lower()):
        v = {"i": 1, "v": 5, "x": 10, "l": 50}[ch]
        total, last = total - v if v < last else total + v, max(last, v)
    return total


def captions(text):
    """(book, chapter, verse, last chapter, last verse) for every caption in a piece of recognised text."""
    out = []
    for m in CAPTION.finditer(text):
        book = next(k for k in BOOKS if m.group("b" + k))
        rest = m.groups()[-4:]
        c, v = roman(rest[0]), int(rest[1])
        out.append((book, c, v, roman(rest[2]) if rest[2] else c, int(rest[3]) if rest[3] else v))
    return out


def check(cap, counts):
    """Whether a caption names verses that exist (a few verses over the English count are allowed for the Greek)."""
    book, c, v, c2, v2 = cap
    if not v:  # whole chapters
        return 1 <= c <= c2 <= c + 3 and (book, c) in counts and (book, c2) in counts
    top = [counts[book, n] for n in range(1, sum(b == book for b, _ in counts) + 1)]
    return 1 <= c <= c2 <= len(top) and c2 - c <= 3 and 1 <= v <= top[c - 1] + 3 and 1 <= v2 <= top[c2 - 1] + 3 and (c, v) <= (c2, v2)


# c.v, c.v-v or c.v-c.v; or a chapter or chapters alone (c or c-c) where the page names no verses.
REF = re.compile(r"(?:([1-4]?[A-Z][A-Za-z]+) )?(\d+)(?:\.(\d+)(?:-(?:(\d+)\.)?(\d+))?|-(\d+))?")


def readings(lines, counts):
    """{page number: captions} from the captions read by eye: "Book page c.v-c.v; page-page c.v-v, c.v-v; page c-c; ...".

    A book name holds until the next one. "23-24" gives both pages the same caption.
    """
    book, out = None, {}
    name = r"[1-4]?[A-Z][A-Za-z]+"
    for entry in filter(None, (e.strip() for line in lines for e in line.split(";"))):
        m = re.fullmatch(rf"(?:({name}) )?(\d+)(?:-(\d+))? (.+)", entry)
        if not m:
            raise SystemExit(f"config/facsimiles.json: cannot read: {entry}")
        book, found = m[1] or book, []
        for ref in m[4].split(", "):
            r = REF.fullmatch(ref)
            if not r:
                raise SystemExit(f"config/facsimiles.json: cannot read: {entry}")
            book, c, v = r[1] or book, int(r[2]), int(r[3] or 0)
            found.append((book, c, v, int(r[4] or r[6] or c), int(r[5] or v)))
        if not all(check(c, counts) for c in found):
            raise SystemExit(f"config/facsimiles.json: no such verses: {entry}")
        for n in range(int(m[2]), int(m[3] or m[2]) + 1):
            if n in out:
                raise SystemExit(f"config/facsimiles.json: page {n} read twice")
            out[n] = found
    return out


@lru_cache(maxsize=None)
def hebrew_counts():
    """{(book, chapter): number of verses} in Hebrew (BHS) numbering."""
    table = json.loads((TABLES / "org.json").read_text(encoding="utf-8"))["maxVerses"]
    return {(USFM_TO_OSIS[b], c): int(n) for b, chapters in table.items() if b in USFM_TO_OSIS for c, n in enumerate(chapters, 1)}


def english(cap):
    """A caption printed in Hebrew numbering, in English numbering."""
    book, c, v, c2, v2 = cap
    first, last = org_to_english(book, c, v), org_to_english(book, c2, v2)
    if not first or not last:
        raise SystemExit(f"config/facsimiles.json: no English verses for {cap}")
    return (book, first[0][1], first[0][2], last[-1][1], last[-1][2])


def headings(lines, also, counts):
    """{page number: captions} for a book whose page tops name only a book and a chapter: "page: Gen1 Gen4 _ Gen9".

    Each word is the next page ("_" is a page with no heading to use). A page runs from its own chapter to the chapter
    the next page starts with, so the captions are approximate and give no verses (verse 0). "also" adds chapters
    that no page heading names.
    """
    def ref(word):
        m = re.fullmatch(r"([1-4]?[A-Za-z]+?)(\d+)", word)
        if not m or (m[1], int(m[2])) not in counts:
            raise SystemExit(f"config/facsimiles.json: no such chapter: {word}")
        return m[1], int(m[2])

    top = {}
    for line in lines:
        start, words = line.split(":")
        for n, word in enumerate(words.split(), int(start)):
            if word != "_":
                if n in top:
                    raise SystemExit(f"config/facsimiles.json: page {n} read twice")
                top[n] = ref(word)
    out = {}
    for n, (book, c) in top.items():
        last = max(x for b, x in counts if b == book)
        after = top.get(n + 1)
        if after and after[0] == book:
            found = [(book, c, 0, max(after[1], c), 0)]
        elif after:
            found = [(book, c, 0, last, 0), (after[0], 1, 0, after[1], 0)]
        else:  # the last page before something that is not listed
            found = [(book, c, 0, last if last - c <= 2 else c, 0)]
        out[n] = found
    for n, words in also.items():
        for b, x in map(ref, words.split()):
            out.setdefault(int(n), []).append((b, x, 0, x, 0))
    return dict(sorted(out.items()))


def english_psalms(n):
    """The English psalms that hold a psalm of the Greek numbering."""
    if n == 9:
        return [9, 10]
    if n == 113:
        return [114, 115]
    if n in (114, 115):
        return [116]
    if n in (146, 147):
        return [147]
    return [n if n < 9 or n > 147 else n + 1]


def psalter(spec):
    """{picture number: captions} for a Psalter whose pages are placed by a printed study of its text.

    "starts" is "psalm:page" (Greek psalm, manuscript page) for the page each psalm begins on. A page holds the
    psalm running on to it and every psalm that begins on it, so the captions are approximate. Manuscript page p is
    picture "step" * p + "offset", except the pages that "plates" says share a picture.
    """
    starts = [tuple(map(int, w.split(":"))) for line in spec["starts"] for w in line.split()]
    if [n for n, _ in starts] != list(range(1, len(starts) + 1)) or any(a[1] > b[1] for a, b in zip(starts, starts[1:])):
        raise SystemExit("config/facsimiles.json: psalm starts must run in order")
    pictures = {p: int(n) for n, pages in spec.get("plates", {}).items() for p in pages}
    held = {}
    for p in range(1, spec["pages"] + 1):
        before = [n for n, at in starts if at < p]
        greek = before[-1:] + [n for n, at in starts if at == p]
        held.setdefault(pictures.get(p, spec["step"] * p + spec["offset"]), []).extend(greek or [1])
    out = {}
    for n, greek in held.items():
        runs = []
        for x in sorted({e for g in greek for e in english_psalms(g)}):
            if runs and x == runs[-1][1] + 1:
                runs[-1][1] = x
            else:
                runs.append([x, x])
        out[n] = [("Ps", a, 0, b, 0) for a, b in runs]
    return out


# Hebrew codices with no published page index. config/<name>-anchors.json records what was read at the top of the first
# column of about one page in eight; the pages between are placed by the length of the Hebrew text, as for Kennicott in
# scripts/manuscripts.py. MARGIN is how far out, in pages, an estimate is assumed to be.
MARGIN = 0.5


def anchored(spec):
    """{page number: (captions, estimated or not, neighbouring chapters)} for a Hebrew codex.

    "books" is the order of the books in the codex; "pages" its first and last picture; "skip" the pictures with no text;
    "short" gives, for a page that lost leaves follow or that is only a strip, how much of a full page it holds.
    """
    pages = [n for n in range(spec["pages"][0], spec["pages"][1] + 1) if n not in spec.get("skip", [])]
    verses, starts, total = layout(spec["books"].split(), pages, ROOT / spec["anchors"])
    offsets = [v[0] for v in verses]
    edge = [starts[n][0] for n in pages] + [total]
    full = statistics.median(b - a for a, b in zip(edge, edge[1:]))
    short = {int(n): part for n, part in spec.get("short", {}).items()}

    def between(a, b):
        """(book, chapter, verse) in English numbering for the Hebrew verses lying between two offsets."""
        lo, hi = bisect.bisect_right(offsets, a) - 1, bisect.bisect_left(offsets, b)
        return [found for v in verses[max(lo, 0):hi] for found in org_to_english(*v[1:])]

    def chapters(found):
        return list(dict.fromkeys(f"{b}.{c}" for b, c, _ in found))

    out = {}
    for i, n in enumerate(pages):
        end = min(edge[i + 1], edge[i] + short[n] * full) if n in short else edge[i + 1]
        here = between(edge[i], end)
        exact = n not in short and starts[n][1] and (i + 1 == len(pages) or starts[pages[i + 1]][1])
        caps = []
        for book in dict.fromkeys(b for b, _, _ in here):
            mine = [(c, v) for b, c, v in here if b == book]
            (c, v), (c2, v2) = min(mine), max(mine)
            caps.append((book, c, v, c2, v2) if exact else (book, c, 0, c2, 0))
        near = [] if exact else [r for r in chapters(between(edge[i] - MARGIN * full, end + MARGIN * full))
                                 if r not in chapters(here)]
        out[n] = (caps, not exact, near)
    return out


def scans(item):
    """Every page of an item as (scan, page number, image address, captions). A caption read by eye replaces the recognised one."""
    hebrew = item.get("numbering") == "hebrew"
    counts = hebrew_counts() if hebrew else kjv_counts()
    for scan in item["scans"]:
        eye = readings(item.get("read", {}).get(scan, []), counts)
        if hebrew:
            eye = {n: [english(c) for c in found] for n, found in eye.items()}
        if "headings" in item:
            eye = headings(item["headings"][scan], item.get("also", {}).get(scan, {}), counts)
        if "psalter" in item:
            eye = psalter(item["psalter"][scan])
        placed = anchored(item["anchored"][scan]) if "anchored" in item else {}
        for n, page in enumerate(json.loads((RAW / f"{scan}.json").read_text(encoding="utf-8"))):
            if n in placed:
                yield (scan, n, page["image"], *placed[n])
                continue
            found = eye.get(n)
            if found is None:
                found = [c for c in captions(page["text"]) if check(c, counts)] if item.get("ocr", True) else []
            yield scan, n, page["image"], found


def override(item, scan, n, row):
    """A line of images.json with what "labels" and "notes" in the configuration say about its page.

    "labels" replaces the caption of a page whose printed one does not run in order. "notes" adds to the captions of
    a run of pages ("first-last").
    """
    label = item.get("labels", {}).get(scan, {}).get(str(n))
    if label:
        row["label"] = label
    for pages, note in item.get("notes", {}).get(scan, {}).items():
        first, last = map(int, pages.split("-"))
        if first <= n <= last:
            row["label"] += note
    return row


def rows(item):
    """The lines of images.json for one item."""
    out = [override(item, row[0], row[1], entry(*row)) for row in scans(item) if row[3]]
    return out[::-1] if item.get("reverse") else out  # a book bound from right to left is scanned from its end


def span(cap):
    book, c, v, c2, v2 = cap
    if not v:  # whole chapters
        return f"{NAMES.get(book, book)} {c}" + (f"–{c2}" if c2 != c else "")
    end = "" if (c, v) == (c2, v2) else f"–{v2}" if c == c2 else f"–{c2}:{v2}"
    return f"{NAMES.get(book, book)} {c}:{v}{end}"


def entry(scan, n, image, found, about=False, near=None):
    """One line of images.json."""
    refs, labels = [], []
    for cap in found:
        book, c, v, c2, _ = cap
        chapters, label = range(c, c2 + 1), span(cap)
        if v and near is None and book == GREEK_ORDER[0] and set(chapters) & set(GREEK_ORDER[1]):
            chapters, label = sorted(set(chapters) | set(GREEK_ORDER[1])), label + " (Greek numbering)"
        refs += [f"{book}.{x}" for x in chapters]
        labels.append(label)
    out = {"ref": list(dict.fromkeys(refs)), "label": ("about " if about else "") + "; ".join(labels),
           "url": f"{image}/full/!1400,1400/0/default.jpg", "thumb": f"{image}/full/!400,400/0/default.jpg",
           "page": f"https://archive.org/details/{scan}/page/n{n}/mode/1up"}
    if near:
        out["near"] = near
    return out


def convert():
    """Write content/manuscript/<id>/ for every item: the pages that have a caption, in the order of the book."""
    for item in json.loads(CONFIG.read_text(encoding="utf-8"))["items"]:
        pages = rows(item)
        out = OUT / item["id"]
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        meta = {"id": item["id"], "type": "manuscript", **item["meta"]}
        (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (out / "images.json").write_text(json.dumps(pages, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{item['id']}: {len(pages)} pages, {len({r for row in pages for r in row['ref']})} chapters")


def get(url):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bible-study-catalogue-script"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for item in json.loads(CONFIG.read_text(encoding="utf-8"))["items"]:
        for scan in item["scans"]:
            out = RAW / f"{scan}.json"
            done = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
            pages = json.loads(get(f"{IA}/{scan}/manifest.json"))["items"]
            for n in range(len(done), len(pages)):
                image = pages[n]["items"][0]["items"][0]["body"]["service"][0]["id"]
                page = {"image": image, "text": ""}
                if item.get("ocr", True):
                    strip = get(f"{image}/pct:0,80,100,20/1600,/0/default.jpg")
                    text = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11"], input=strip, capture_output=True, check=True)
                    page["text"] = " ".join(text.stdout.decode("utf-8", "replace").split())
                    time.sleep(1)
                done.append(page)
                out.write_text(json.dumps(done, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
            print(scan, len(done), flush=True)


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
