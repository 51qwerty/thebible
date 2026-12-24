#!/usr/bin/env python3
"""The Walters Art Museum's Gospel books, New Testament and Acts-and-Epistles manuscripts, as published on OPenn.

    python3 scripts/walters.py fetch     keep the museum's TEI descriptions in sources/walters/
    python3 scripts/walters.py import    write content/manuscript/walters-gospels/ from sources/ (no network)

A page is listed only where the museum's description names the passage on it, with chapter and verse. The images stay
on OPenn's server.

Licence: the museum's current terms (https://www.thewalters.org/rights-reproductions.aspx) and its manuscript site say
CC0. The 2011 TEI files still say CC BY-NC-SA 3.0. The owner's rule is to use the more open one (chosen for these
manuscripts 2026-12-24); both are recorded here and in the item's note.
"""
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import NAMES, ORDER  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "walters"
OUT = ROOT / "content" / "manuscript" / "walters-gospels"
BASE = "https://openn.library.upenn.edu/Data/0020/Data/WaltersManuscripts"
N = "{http://www.tei-c.org/ns/1.0}"
# Every description on OPenn whose title says Gospel, New Testament or Acts and Epistles (read 2026-12-24).
IDS = ("W1 W3 W4 W5 W7 W8 W15 W18 W520 W522 W523 W524 W525 W526 W527 W528 W529 W530D-E W530F-G W531 W532 W533 W535 W537 W538 W539 W540 W541 W542 W543 W544 W546 W592 W751 W836 W850").split()
NT = {NAMES[b]: b for b in ORDER[39:66]}
PASSAGE = re.compile(r"(?<![\w])(" + "|".join(sorted(map(re.escape, NT), key=len, reverse=True)) + r")"
                     r"(?:\s*\([^)]*\))?,?\s+(\d+):(\d+)(?:\s*[-–]\s*(?:(\d+):)?(\d+))?")


OPENING = re.compile(r"Opening of (Matthew|Mark|Luke|John)'s Gospel")  # a book's first page: listed under chapter 1


def passages(text):
    """OSIS chapters named in a catalogue entry: 'Gospel of Luke (Lūqā), 1:1' -> ['Luke.1']."""
    out = [f"{NT[m[1]]}.1" for m in OPENING.finditer(text)]
    for m in PASSAGE.finditer(text):
        book, first, last = NT[m[1]], int(m[2]), int(m[4] or m[2])
        out += [r for c in range(first, max(first, last) + 1) if (r := f"{book}.{c}") not in out]
    return out


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bible-study-catalogue-script"}), timeout=60) as r:
                data = r.read()
            time.sleep(1)
            return data
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for short in IDS:
        f = RAW / f"{short}_tei.xml"
        if not f.exists():
            f.write_bytes(get(f"{BASE}/ManuscriptDescriptions/{f.name}"))


def page_images(tei, name):
    """(folio, entry title, catalogue passage, chapters, image files) for every catalogued page that names a passage."""
    surfaces = {s.get("n"): [g.get("url") for g in s.iter(N + "graphic")] for s in tei.iter(N + "surface")}
    for d in tei.iter(N + "decoNote"):
        for note in d.findall(N + "note"):
            if note.get("type") != "text-identifier":
                continue
            text = " ".join("".join(note.itertext()).split())
            refs = passages(text)
            if not refs:
                continue
            folio = d.get("n") or ""
            files = surfaces.get(folio) or surfaces.get(folio.removeprefix("fol. "))
            if files:
                yield folio, " ".join(d.findtext(N + "title", "").split()), text, refs, files
            else:
                print(f"  {name}: no image for {folio!r} ({text})")


def convert():
    images, used = [], []
    files = sorted(RAW.glob("*_tei.xml"), key=lambda f: int(re.search(r"\d+", f.name)[0]))
    for f in files:
        tei = ET.parse(f).getroot()
        short = f.name.removesuffix("_tei.xml")  # W522
        shelf = short.replace("W", "W.", 1)
        title = tei.findtext(f".//{N}titleStmt/{N}title", "").split(", ", 1)[-1].strip()
        date = " ".join(tei.findtext(f".//{N}origDate", "").split())
        lang = tei.find(f".//{N}textLang")
        language = {"grc": "Greek", "lat": "Latin", "arm": "Armenian", "ara": "Arabic", "gez": "Ethiopic", "rus": "Church Slavonic"}.get(lang.get("mainLang"), "")
        folder = f"{BASE}/{short}/data/{shelf}"
        before = len(images)
        for folio, entry, text, refs, names in page_images(tei, short):
            by_dir = {n.split("/")[0]: n for n in names}
            images.append({"ref": refs, "label": f"{shelf}, {title} ({', '.join(x for x in (language, date) if x)}), {folio}: {entry}, {text}",
                           "url": f"{folder}/{by_dir['sap']}", "thumb": f"{folder}/{by_dir['thumb']}"})
        if len(images) > before:
            used.append(shelf)
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {
        "id": "walters-gospels", "type": "manuscript", "name": "Gospel books and New Testaments at the Walters Art Museum",
        "short": "Walters", "order": 6.45,
        "description": f"Pages from {len(used)} manuscripts in Greek, Latin, Armenian, Arabic and Ethiopic. Only pages whose passage the museum's "
                       "catalogue gives are shown, mostly openings and pictures.",
        "license": "CC0 1.0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": "The Walters Art Museum, Baltimore. Images and descriptions published on OPenn.",
        "source_url": "https://openn.library.upenn.edu/html/0020.html",
        "note": "Licence: CC0 per https://www.thewalters.org/rights-reproductions.aspx and https://manuscripts.thewalters.org/?page=help; "
                "the 2011 TEI files say CC BY-NC-SA 3.0 (http://creativecommons.org/licenses/by-nc-sa/3.0/legalcode). The more open one is used.",
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "images.json").write_text(json.dumps(images, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(files)} descriptions, {len(used)} manuscripts shown, {len(images)} pages")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
