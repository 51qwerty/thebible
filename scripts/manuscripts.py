#!/usr/bin/env python3
"""Manuscript images: keep the holders' indexes in sources/manuscripts/ and build content/manuscript/ from them.

    python3 scripts/manuscripts.py fetch    # download the indexes and manifests (only what is missing)
    python3 scripts/manuscripts.py import   # write content/manuscript/*/{meta.json,images.json}

The images themselves stay on the holders' servers; the site links to them. Only items whose holder allows this
without asking are shown as images. Everything else is a link (LINKS below). See docs/MANUSCRIPTS.md.
Standard library only.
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
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "manuscripts"
OUT = ROOT / "content" / "manuscript"
CUDL = "https://cudl.lib.cam.ac.uk"
CBL = "https://viewer.cbl.ie/viewer"
NC = "https://creativecommons.org/licenses/by-nc/4.0/"
WASH = "facsimileofwashi02sand"

FILES = {
    "bezae.json": f"{CUDL}/iiif/MS-NN-00002-00041",
    "bezae-ntvmr.xml": "https://ntvmr.uni-muenster.de/community/vmr/api/metadata/liste/search/?docID=20005&detail=page",
    "nash.json": f"{CUDL}/iiif/MS-OR-00233",
    "washington.json": f"https://iiif.archive.org/iiif/{WASH}/manifest.json",
    "washington-ocr.xml": f"https://archive.org/download/{WASH}/{WASH}_djvu.xml",
}
CBL_QUERY = {"query": "PI:BP_* AND ISWORK:true", "count": 2000, "resultFields": ["PI", "LABEL"]}

# Held by institutions that require permission (or whose terms could not be read): a link, never a copy.
NT = ORDER[39:66]
OT = ORDER[:39]
LINKS = [
    ("Leningrad Codex (1008), the whole Hebrew Bible", "https://archive.org/details/Leningrad_Codex_Color_Images", OT,
     "The photographers ask for written permission before publication."),
    ("Leningrad Codex pages at Sefaria", "https://www.sefaria.org/texts/Tanakh", OT, "Open a passage and choose Manuscripts."),
    ("Aleppo Codex (10th century), about three fifths survives", "https://www.aleppocodex.org/", OT[4:], "Ben-Zvi Institute."),
    ("Great Isaiah Scroll", "https://dss.collections.imj.org.il/isaiah", ["Isa"], "Israel Museum."),
    ("Dead Sea Scrolls", "https://www.deadseascrolls.org.il/", OT, "Israel Antiquities Authority."),
    ("Cairo Geniza fragments", f"{CUDL}/collections/genizah/1", OT, "Cambridge University Library."),
    ("Codex Sinaiticus (4th century)", "https://codexsinaiticus.org/", ORDER[:66], "All the New Testament, much of the Old."),
    ("Codex Vaticanus (4th century)", "https://digi.vatlib.it/view/MSS_Vat.gr.1209", ORDER[:66],
     "Vatican Library. Most of both Testaments; the end of the New Testament is lost."),
    ("P52, the oldest fragment of John (John 18)", "https://www.digitalcollections.manchester.ac.uk/view/MS-GREEK-P-00457", ["John"],
     "University of Manchester Library."),
    ("P66 (John), Bodmer Library", "https://bodmerlab.unige.ch/", ["John"], "Bodmer Lab."),
    ("P75 (Luke and John)", "https://digi.vatlib.it/", ["Luke", "John"], "Vatican Library."),
]


def get(url, data=None):
    headers = {"User-Agent": "static-bible-site/1.0"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=300) as r:
                return r.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


def fetch():
    (RAW / "cbl").mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        if not (RAW / name).exists():
            (RAW / name).write_bytes(get(url))
            print("  fetched", name)
    index = RAW / "cbl-index.json"
    if not index.exists():
        index.write_bytes(get(f"{CBL}/api/v1/index/query/", json.dumps(CBL_QUERY).encode()))
    wanted = [d for d in json.loads(index.read_text())["docs"] if chapters(d.get("LABEL", ""))]
    for i, d in enumerate(wanted):
        pi = d["PI"]
        if not re.fullmatch(r"[A-Za-z0-9_\-]+", pi):
            continue
        f = RAW / "cbl" / f"{pi}.json"
        if not f.exists():
            f.write_bytes(get(f"{CBL}/api/v1/records/{pi}/manifest/"))
            time.sleep(0.2)
            if i % 50 == 0:
                print(f"  Chester Beatty records: {i} of {len(wanted)}")
    print(f"sources/manuscripts/ is complete ({len(wanted)} Chester Beatty records)")


# ---- verse references --------------------------------------------------------------------------------------------
def _key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


BOOKS = {}
for _b in ORDER + [b for b in NAMES if b not in ORDER]:
    _n = NAMES[_b] if isinstance(NAMES[_b], str) else NAMES[_b][0]
    BOOKS.setdefault(_key(_n), _b)
    BOOKS.setdefault(_key(_b), _b)
BOOKS.update({"ecclesiasticussirach": "Sir", "psalm": "Ps", "psalms": "Ps"})


def english_psalm(n):
    """Greek (Septuagint) psalm numbers to the site's English ones."""
    if n <= 8 or n >= 148:
        return [n]
    special = {9: [9, 10], 113: [114, 115], 114: [116], 115: [116], 146: [147], 147: [147]}
    return special.get(n, [n + 1])


def chapters(label, greek_psalms=True):
    """'Romans 8.37-9.9; 9.10-22' -> ['Rom.8', 'Rom.9']. Also reads NTVMR's 'Matt 1:20-25; Matt 2:1-4'."""
    out, book, counts = [], None, kjv_counts()
    for part in str(label).split(";"):
        m = re.match(r"\s*((?:[1-3] ?)?[A-Za-z][A-Za-z ()]*?)?\s*(\d+)[.:](\d+)(?:\s*-\s*(?:(\d+)[.:])?\d+)?", part)
        if not m:
            continue
        if m.group(1):
            book = BOOKS.get(_key(m.group(1)))
        if not book:
            continue
        first, last = int(m.group(2)), int(m.group(4) or m.group(2))
        for c in range(first, min(last, first + 5) + 1):
            for chapter in english_psalm(c) if book == "Ps" and greek_psalms else [c]:
                known = any(b == book for b, _ in counts)
                if not known or (book, chapter) in counts:
                    out.append(f"{book}.{chapter}")
    return list(dict.fromkeys(out))


def order_key(entry):
    b, c = entry["ref"][0].split(".")
    return (ORDER.index(b) if b in ORDER else len(ORDER), int(c))


# ---- one manuscript each -----------------------------------------------------------------------------------------
def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))


def beatty():
    out = []
    for d in load("cbl-index.json")["docs"]:
        refs = chapters(d.get("LABEL", ""))
        f = RAW / "cbl" / f"{d['PI']}.json"
        if not refs or not f.exists():
            continue
        m = json.loads(f.read_text(encoding="utf-8"))
        rights = {x.get("label"): x.get("value") for x in m.get("metadata", [])}.get("MD_USEANDREPRODUCTIONLICENSE")
        if rights != "Out of Copyright":  # anything the Library marks otherwise is left out
            continue
        for i, canvas in enumerate(m["sequences"][0]["canvases"], 1):
            service = canvas["images"][0]["resource"]["service"]["@id"]
            if not service.startswith(f"{CBL}/"):
                continue
            note = " (Greek psalm numbers)" if refs[0].startswith("Ps.") else ""
            out.append({"ref": refs, "label": f"{d['PI'].replace('_', ' ')}, side {i}: {d['LABEL']}{note}",
                        "url": f"{service}/full/!1400,1400/0/default.jpg", "thumb": f"{service}/full/!400,400/0/default.jpg",
                        "page": f"{CBL}/image/{d['PI']}/{i}/"})
    return out


def cudl_image(jp2, label, refs, page):
    base = f"https://images.lib.cam.ac.uk/iiif/{jp2}"
    return {"ref": refs, "label": label, "url": f"{base}/full/!1400,1400/0/default.jpg",
            "thumb": f"{base}/full/!400,400/0/default.jpg", "page": page}


def bezae():
    out = []
    for p in ET.parse(RAW / "bezae-ntvmr.xml").getroot().iter("page"):
        content, image = p.get("indexContent") or "", p.find(".//image")
        refs = chapters(content, greek_psalms=False)
        m = image is not None and re.search(r"\|(\d+)\|https://[^|]*/(MS-NN-00002-00041-[\d-]+\.jp2)$", image.get("webFriendlyURL", ""))
        if refs and m:
            out.append(cudl_image(m.group(2), f"Folio {p.get('folio')} (Greek): {content}", refs,
                                  f"{CUDL}/view/MS-NN-00002-00041/{int(m.group(1)) + 1}"))
    return out


def nash():
    canvases = load("nash.json")["sequences"][0]["canvases"]
    out = []
    for i, c in enumerate(canvases, 1):
        if c["label"] not in ("1r", "Infrared 1"):
            continue
        jp2 = c["images"][0]["resource"]["@id"].rsplit("/", 1)[-1]
        out.append(cudl_image(jp2, f"{'Infrared' if 'Infra' in c['label'] else 'Colour'}: the Ten Commandments and the Shema",
                              ["Exod.20", "Deut.5", "Deut.6"], f"{CUDL}/view/MS-OR-00233/{i}"))
    return out


ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50}


def roman(s):
    total = 0
    for i, ch in enumerate(s):
        n = ROMAN[ch]
        total += -n if i + 1 < len(s) and ROMAN[s[i + 1]] > n else n
    return total


def washington():
    """The facsimile prints "JOHN iv. 42-53." under each plate. A page is listed only if that caption reads cleanly
    and keeps the chapters in order."""
    # Text recognition mixes up i, l and 1 in the numerals. No Gospel has 50 chapters, so all three mean "i".
    caption = re.compile(r"\b((?i:MATTHEW|MARK|LUKE|JOHN))\s+([ivx1l]+)\s*\.\s*(\d+)\s*[-–—]+\s*(?:([ivx1l]+)\s*\.\s*)?(\d+)\s*\.?\s*$")
    counts = kjv_counts()
    canvases = load("washington.json")["items"]
    found, prev = [], None  # prev: (page, book, last chapter, last verse)
    for i, page in enumerate(ET.parse(RAW / "washington-ocr.xml").getroot().iter("OBJECT")):
        lines = [" ".join(w.text or "" for w in line.iter("WORD")) for line in page.iter("LINE")]
        m = caption.search(lines[-1]) if lines else None  # the caption is the last line on the page
        if not m or i >= len(canvases):
            continue
        book = BOOKS[_key(m.group(1))]
        numeral = lambda x: roman(x.replace("1", "i").replace("l", "i"))  # noqa: E731
        first, last = numeral(m.group(2)), numeral(m.group(4) or m.group(2))
        v1, v2 = int(m.group(3)), int(m.group(5))
        span = 1 if last > first or v2 < v1 else 0  # a range that runs backwards ends in the next chapter
        # Each plate starts on the verse where the one before it ends, which settles a misread chapter numeral.
        if prev and prev[:2] == (i - 1, book) and prev[3] == v1:
            first = prev[2]
        last = first + span
        if last - first not in (0, 1) or not (0 < v1 <= counts.get((book, first), 0) and 0 < v2 <= counts.get((book, last), 0)):
            continue
        prev = (i, book, last, v2)
        found.append((i, book, first, last, f"{book if book != 'Matt' else 'Matthew'} {first}:{v1}–{f'{last}:' if last != first else ''}{v2}", (first, v1), (last, v2)))
    out, reached = [], {}  # reached: book -> (chapter, verse) the last listed page ended on
    for i, book, first, last, label, start, end in found:
        if start < reached.get(book, (0, 0)):  # earlier than the page before it: a numeral was misread
            continue
        reached[book] = end
        body = canvases[i]["items"][0]["items"][0]["body"]["id"]
        if "/full/" not in body or not body.startswith("https://iiif.archive.org/"):
            continue
        base = body.split("/full/")[0]
        out.append({"ref": [f"{book}.{c}" for c in range(first, last + 1)], "label": label,
                    "url": f"{base}/full/!1400,1400/0/default.jpg", "thumb": f"{base}/full/!400,400/0/default.jpg",
                    "page": f"https://archive.org/details/{WASH}/page/n{i}/mode/1up"})
    return out


ITEMS = [
    ("chester-beatty", beatty, {
        "name": "Chester Beatty Biblical Papyri (2nd to 4th century)", "short": "Beatty", "lang": "grc", "order": 1,
        "description": "Some of the oldest surviving copies: Gospels, Acts, Paul and Revelation, and parts of the Greek Old Testament.",
        "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Images © The Trustees of the Chester Beatty Library, Dublin, CC BY 4.0.",
        "source_url": "https://chesterbeatty.ie/about/copyright-2/"}),
    ("codex-bezae", bezae, {
        "name": "Codex Bezae (5th century): Gospels and Acts", "short": "Bezae", "lang": "grc", "order": 2,
        "description": "A Greek and Latin codex. The Greek pages are shown; each has its Latin on the facing page.",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Cambridge University Library, MS Nn.2.41, CC BY-NC 4.0. Verse index: INTF New Testament Virtual Manuscript Room.",
        "source_url": f"{CUDL}/view/MS-NN-00002-00041/1"}),
    ("nash-papyrus", nash, {
        "name": "Nash Papyrus (about 2nd century BC)", "short": "Nash", "lang": "he", "order": 3,
        "description": "A Hebrew leaf with the Ten Commandments and the opening of the Shema.",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Cambridge University Library, MS Or.233, CC BY-NC 4.0.", "source_url": f"{CUDL}/view/MS-OR-00233/1"}),
    ("washington-gospels", washington, {
        "name": "Washington Codex of the Gospels (facsimile, 1912)", "short": "Washington", "lang": "grc", "order": 4,
        "description": "Photographs of a 4th or 5th century Greek codex, in its order: Matthew, John, Luke, Mark. Pages whose printed caption could not be read are not listed.",
        "license": "Public domain", "attribution": "Facsimile of the Washington manuscript of the four Gospels, Freer collection (1912). Scan: Internet Archive.",
        "source_url": f"https://archive.org/details/{WASH}"}),
]

ALEXANDRINUS = {
    "name": "Codex Alexandrinus, New Testament (facsimile, 1909)", "short": "Alexandrinus", "lang": "grc", "order": 5,
    "description": "A 5th century Greek Bible. The New Testament volume of the British Museum's photographic facsimile; pages are not yet matched to verses.",
    "license": "Public domain", "attribution": "British Museum facsimile (1909). Scan: Internet Archive.",
    "source_url": "https://archive.org/details/codexalexandrinu01unse",
    "links": [{"name": "Browse the facsimile", "url": "https://archive.org/details/codexalexandrinu01unse", "books": NT, "note": ""}]}


def write(item_id, meta, images=None):
    d = OUT / item_id
    d.mkdir(parents=True, exist_ok=True)
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
    dump("meta.json", {"id": item_id, "type": "manuscript", **meta})
    if images is not None:
        dump("images.json", images)


def build():
    for item_id, make, meta in ITEMS:
        images = sorted(make(), key=order_key)
        if not images:
            sys.exit(f"{item_id}: no images found; check sources/manuscripts/ (run `fetch`)")
        write(item_id, meta, images)
        print(f"  {item_id}: {len(images)} images, {len({r for i in images for r in i['ref']})} chapters")
    write("codex-alexandrinus", ALEXANDRINUS)
    write("manuscripts-elsewhere", {
        "name": "More manuscripts, on their holders' sites", "short": "Elsewhere", "order": 9,
        "description": "These holders require permission to republish, or their terms could not be read, so the site links to them.",
        "links": [{"name": n, "url": u, "books": b, "note": note} for n, u, b, note in LINKS]})


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
