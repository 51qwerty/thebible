#!/usr/bin/env python3
"""Public domain facsimiles on the Internet Archive whose pages print the verses they show.

    python3 scripts/facsimiles.py fetch    read the caption strip of every page (needs Tesseract) into sources/facsimiles/
    python3 scripts/facsimiles.py import   write content/manuscript/*/ from sources/ and config/facsimiles.json (no network)

Only the printed captions are used. Where text recognition misses or misreads one, config/facsimiles.json gives it by
page number, read from the page image. Bezae's captions ("Act. Apost. I. 1-8") are all read that way.
"""
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from versify import kjv_counts  # noqa: E402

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
         "Zech": "Zechariah", "Mal": "Malachi", "Matt": "Matthew"}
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
    top = [counts[book, n] for n in range(1, sum(b == book for b, _ in counts) + 1)]
    return 1 <= c <= c2 <= len(top) and c2 - c <= 3 and 1 <= v <= top[c - 1] + 3 and 1 <= v2 <= top[c2 - 1] + 3 and (c, v) <= (c2, v2)


REF = re.compile(r"(?:([A-Z][a-z]+) )?(\d+)\.(\d+)(?:-(?:(\d+)\.)?(\d+))?")


def readings(lines, counts):
    """{page number: captions} from the captions read by eye: "Book page c.v-c.v; page-page c.v-v, c.v-v; ...".

    A book name holds until the next one. "23-24" gives both pages the same caption.
    """
    book, out = None, {}
    for entry in filter(None, (e.strip() for line in lines for e in line.split(";"))):
        m = re.fullmatch(r"(?:([A-Z][a-z]+) )?(\d+)(?:-(\d+))? (.+)", entry)
        if not m:
            raise SystemExit(f"config/facsimiles.json: cannot read: {entry}")
        book, found = m[1] or book, []
        for ref in m[4].split(", "):
            r = REF.fullmatch(ref)
            if not r:
                raise SystemExit(f"config/facsimiles.json: cannot read: {entry}")
            book, c, v = r[1] or book, int(r[2]), int(r[3])
            found.append((book, c, v, int(r[4] or c), int(r[5] or v)))
        if not all(check(c, counts) for c in found):
            raise SystemExit(f"config/facsimiles.json: no such verses: {entry}")
        for n in range(int(m[2]), int(m[3] or m[2]) + 1):
            if n in out:
                raise SystemExit(f"config/facsimiles.json: page {n} read twice")
            out[n] = found
    return out


def scans(item):
    """Every page of an item as (scan, page number, image address, captions). A caption read by eye replaces the recognised one."""
    counts = kjv_counts()
    for scan in item["scans"]:
        eye = readings(item.get("read", {}).get(scan, []), counts)
        for n, page in enumerate(json.loads((RAW / f"{scan}.json").read_text(encoding="utf-8"))):
            found = eye.get(n)
            if found is None:
                found = [c for c in captions(page["text"]) if check(c, counts)] if item.get("ocr", True) else []
            yield scan, n, page["image"], found


def span(cap):
    book, c, v, c2, v2 = cap
    end = "" if (c, v) == (c2, v2) else f"–{v2}" if c == c2 else f"–{c2}:{v2}"
    return f"{NAMES.get(book, book)} {c}:{v}{end}"


def entry(scan, n, image, found):
    """One line of images.json."""
    refs, labels = [], []
    for cap in found:
        book, c, _, c2, _ = cap
        chapters, label = range(c, c2 + 1), span(cap)
        if book == GREEK_ORDER[0] and set(chapters) & set(GREEK_ORDER[1]):
            chapters, label = sorted(set(chapters) | set(GREEK_ORDER[1])), label + " (Greek numbering)"
        refs += [f"{book}.{x}" for x in chapters]
        labels.append(label)
    return {"ref": list(dict.fromkeys(refs)), "label": "; ".join(labels), "url": f"{image}/full/!1400,1400/0/default.jpg",
            "thumb": f"{image}/full/!400,400/0/default.jpg", "page": f"https://archive.org/details/{scan}/page/n{n}/mode/1up"}


def convert():
    """Write content/manuscript/<id>/ for every item: the pages that have a caption, in the order of the book."""
    for item in json.loads(CONFIG.read_text(encoding="utf-8"))["items"]:
        rows = [entry(*row) for row in scans(item) if row[3]]
        out = OUT / item["id"]
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        meta = {"id": item["id"], "type": "manuscript", **item["meta"]}
        (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (out / "images.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{item['id']}: {len(rows)} pages, {len({r for row in rows for r in row['ref']})} chapters")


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
                strip = get(f"{image}/pct:0,80,100,20/1600,/0/default.jpg")
                text = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11"], input=strip, capture_output=True, check=True)
                done.append({"image": image, "text": " ".join(text.stdout.decode("utf-8", "replace").split())})
                out.write_text(json.dumps(done, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
                time.sleep(1)
            print(scan, len(done), flush=True)


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
