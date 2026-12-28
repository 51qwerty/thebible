#!/usr/bin/env python3
"""Manuscript images: keep the holders' indexes in sources/manuscripts/ and build content/manuscript/ from them.

    python3 scripts/manuscripts.py fetch    # download the indexes and manifests (only what is missing)
    python3 scripts/manuscripts.py import   # write content/manuscript/*/{meta.json,images.json}

The images themselves stay on the holders' servers; the site links to them. Only items whose holder allows this
without asking are shown as images. Everything else is a link (LINKS below). See docs/MANUSCRIPTS.md.
Standard library only.
"""
import bisect
import hashlib
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import NAMES, ORDER  # noqa: E402
from versify import kjv_counts, table  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "manuscripts"
PINS = ROOT / "config" / "manuscripts.json"
OUT = ROOT / "content" / "manuscript"
CUDL = "https://cudl.lib.cam.ac.uk"
CBL = "https://viewer.cbl.ie/viewer"
NC = "https://creativecommons.org/licenses/by-nc/4.0/"
WASH = "facsimileofwashi02sand"
SINAI = "per_the-ancient-biblical-manuscripts_codex-sinaiticus-new-te_helen-and-kirsopp-lake"
BODLEIAN = "https://digital.bodleian.ox.ac.uk/objects/8c264b23-f6cc-4f18-98cf-9d75f7175b54"
ANCHORS = ROOT / "config" / "kennicott-anchors.json"
HEBREW = ROOT / "content" / "original" / "wlc" / "text.generated.json"

FILES = {
    "bezae.json": f"{CUDL}/iiif/MS-NN-00002-00041",
    "bezae-ntvmr.xml": "https://ntvmr.uni-muenster.de/community/vmr/api/metadata/liste/search/?docID=20005&detail=page",
    "nash.json": f"{CUDL}/iiif/MS-OR-00233",
    "washington.json": f"https://iiif.archive.org/iiif/{WASH}/manifest.json",
    "washington-ocr.xml": f"https://archive.org/download/{WASH}/{WASH}_djvu.xml",
    "kennicott.json": "https://iiif.bodleian.ox.ac.uk/iiif/manifest/8c264b23-f6cc-4f18-98cf-9d75f7175b54.json",
    "sinaiticus.json": f"https://iiif.archive.org/iiif/{SINAI}/manifest.json",
    "sinaiticus-ntvmr.xml": "https://ntvmr.uni-muenster.de/community/vmr/api/metadata/liste/search/?docID=20001&detail=page",
}
# OPenn (University of Pennsylvania) publishes each manuscript with a TEI description that states its licence.
OPENN = "https://openn.library.upenn.edu/Data"
# Cairo Genizah fragments whose catalogue title is a Bible passage (commentaries, midrash and liturgy are left out).
GENIZAH = {
    "0002": "h002 h004 h005 h006 h007 h008 h009 h010 h012a h012b h014 h015 h016 h017 h018 h019 h020 h021 h022 h023 h024 h026 "
            "h027 h028 h029 h030 h031 h032 h033 h034 h035 h036 h040 h041 h043 h044 h045 h046 h333 h444 82_313_25 85_126_13a 85_126_39",
    "0016": "e16514"}
# British Library Hebrew manuscripts. In the first list the catalogue's page for a book is where that book starts; in the
# second the manuscript is in pieces, so only entries that give their own verses are used.
BRITISH = ("or_4445 or_2363 or_2540 add_ms_4708 add_ms_15451 add_ms_9398 add_ms_26879 harley_ms_5506 arundel_or_2 add_ms_9400 "
           "add_ms_9403 harley_ms_5721 harley_ms_5520 add_ms_27031").split()
BRITISH_PARTS = "add_ms_16915 or_2542".split()
PENN_GOSPELS = ["kcajs_rar_ms189", "kcajs_rar_ms169"]
TEI_FILES = ([(r, i) for r, ids in GENIZAH.items() for i in ids.split()] + [("0047", i) for i in BRITISH + BRITISH_PARTS]
             + [("0002", i) for i in PENN_GOSPELS])
FILES.update({f"openn/{r}-{i}.xml": f"{OPENN}/{r}/{i}/data/{i}_TEI.xml" for r, i in TEI_FILES})

BODLEY = "https://digital.bodleian.ox.ac.uk/objects"
BODLEY_IDS = {"lambda": "87e778b1-66a4-4aec-8eb8-ab6faacef25f", "laud": "55b2e494-4845-403e-9ba6-d812bda79329",
              "oxon": "777ab50a-7451-45c3-a755-ada79753af55", "selden": "12e49e0a-4075-4fbe-ba26-d91dfa6d4f27"}
FILES.update({f"bodleian-{k}.json": f"https://iiif.bodleian.ox.ac.uk/iiif/manifest/{v}.json" for k, v in BODLEY_IDS.items()})
NTVMR = "https://ntvmr.uni-muenster.de/community/vmr/api/metadata/liste/search/?docID={}&detail=page"
FILES.update({"lambda-ntvmr.xml": NTVMR.format(20039), "laud-ntvmr.xml": NTVMR.format(20008),
              "buchanan.json": f"{CUDL}/iiif/MS-OO-00001-00001", "kk-1-24.json": f"{CUDL}/iiif/MS-KK-00001-00024"})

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
    ("Every Greek New Testament manuscript, catalogued", "https://ntvmr.uni-muenster.de/manuscript-workspace", NT,
     "INTF New Testament Virtual Manuscript Room. Its images may not be used elsewhere without the holder's permission."),
    ("P49 (Ephesians), Yale University Library", "https://collections.library.yale.edu/catalog/33171852", ["Eph"], ""),
    ("P50 (Acts), Yale University Library", "https://collections.library.yale.edu/catalog/33163769", ["Acts"], ""),
    ("P24 (Revelation), Yale Divinity Library", "https://digital.library.yale.edu/catalog/17147600", ["Rev"], ""),
    ("P9 (1 John), Houghton Library", "https://iiif.lib.harvard.edu/manifests/view/drs:10651370", ["1John"], ""),
    ("P10 (Romans), Houghton Library", "https://iiif.lib.harvard.edu/manifests/view/drs:7456384", ["Rom"], ""),
    ("P20 (James), Princeton University Library", "https://dpul.princeton.edu/papyri/catalog/sb397c77k", ["Jas"], ""),
    ("Genesis in Greek uncials, fragment (10th century)", f"{BODLEY}/403c2c20-5072-4ad2-831d-a43edbdfcf47/", ["Gen"],
     "Bodleian Libraries, MS. Auct. T. inf. 2. 1. Not matched to chapters."),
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


def check_pins(accept=False):
    """Every file in sources/manuscripts must be the one recorded in config/manuscripts.json."""
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for f in sorted(p for p in RAW.rglob("*") if p.is_file() and not p.name.startswith(".")):
        name, digest = f.relative_to(RAW).as_posix(), hashlib.sha256(f.read_bytes()).hexdigest()
        if name not in pins and not accept:
            sys.exit(f"sources/manuscripts/{name}: not pinned in config/manuscripts.json. Review it, then run fetch --accept.")
        if pins.setdefault(name, digest) != digest:
            sys.exit(f"sources/manuscripts/{name} differs from the SHA-256 in config/manuscripts.json")
    PINS.write_text(json.dumps(pins, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def fetch(accept=False):
    (RAW / "cbl").mkdir(parents=True, exist_ok=True)
    (RAW / "openn").mkdir(exist_ok=True)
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
    check_pins(accept)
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


# The Kennicott Bible has no published verse index. config/kennicott-anchors.json records what was read at the top of
# the first column of about one page in eight; the pages between are placed by the length of the Hebrew text.
KENNICOTT_ORDER = ("Gen Exod Lev Num Deut Josh Judg 1Sam 2Sam 1Kgs 2Kgs Isa Jer Ezek Hos Joel Amos Obad Jonah Mic Nah Hab "
                   "Zeph Hag Zech Mal 1Chr 2Chr Ps Prov Job Ruth Song Eccl Lam Esth Dan Ezra Neh").split()
FIRST_PAGE, LAST_PAGE = 21, 891  # canvas numbers of Genesis 1 and the end of Nehemiah
NOT_TEXT = set(range(244, 253)) | {449, 647, 648, 719}  # carpet pages and blanks
# How far out an estimate is assumed to be, in pages. In tests on unseen pages the error was at most 0.13 of a page,
# except one poetry page (Psalm 12) at 0.58.
MARGIN, POETRY_MARGIN = 0.25, 0.75


def layout(order, pages, anchors):
    """(verses, starts, total) for a Hebrew manuscript whose pages hold the books of `order`: verses is
    [(offset, book, chapter, verse)], in consonants from the first book's first letter; starts is {page: (offset of the
    page's first letter, read from the page or not)} from the reference pages in the file `anchors`, interpolated."""
    books = {b["osisID"]: b for b in json.loads(HEBREW.read_text(encoding="utf-8"))["books"]}
    verses, at, total = [], {}, 0
    for b in order:
        for c in books[b]["chapters"]:
            for v in c["verses"]:
                verses.append((total, b, c["n"], v["n"]))
                at[f"{b}.{c['n']}.{v['n']}"] = total
                total += sum("\u05d0" <= ch <= "\u05ea" for w in v["w"] for ch in w[0])
    known = {int(k): at[a["ref"]] + a["letter"] for k, a in json.loads(anchors.read_text(encoding="utf-8")).items()}
    marks = sorted((pages.index(i), offset) for i, offset in known.items()) + [(len(pages), total)]
    starts = {}
    for (a, x), (b, y) in zip(marks, marks[1:]):
        for n in range(a, b):
            starts[pages[n]] = (x + (y - x) * (n - a) / (b - a), n == a)
    if pages[0] not in starts or any(starts[p][0] >= starts[q][0] for p, q in zip(pages, pages[1:])):
        sys.exit(f"{anchors.name}: the reference pages are out of order")
    return verses, starts, total


def kennicott_layout():
    """(verses, pages, starts, total) for the Kennicott Bible; see layout()."""
    pages = [i for i in range(FIRST_PAGE, LAST_PAGE + 1) if i not in NOT_TEXT]
    verses, starts, total = layout(KENNICOTT_ORDER, pages, ANCHORS)
    return verses, pages, starts, total


def kennicott():
    verses, pages, starts, total = kennicott_layout()
    offsets = [v[0] for v in verses]
    english = table("wlc")
    canvases = load("kennicott.json")["sequences"][0]["canvases"]
    edge = [starts[p][0] for p in pages] + [total]

    def span(a, b):
        """English-numbered verses lying between two offsets."""
        lo, hi = bisect.bisect_right(offsets, a) - 1, bisect.bisect_left(offsets, b)
        return [english.get(v[1:], v[1:]) for v in verses[max(lo, 0):hi]]

    out = []
    for n, page in enumerate(pages):
        here = span(edge[n], edge[n + 1])
        exact = starts[page][1] and (n + 1 == len(pages) or starts[pages[n + 1]][1])
        refs = list(dict.fromkeys(f"{b}.{c}" for b, c, _ in here))
        slack = (POETRY_MARGIN if {b for b, _, _ in here} & {"Ps", "Prov", "Job"} else MARGIN) * total / len(pages)
        near = [] if exact else [r for r in dict.fromkeys(
            f"{b}.{c}" for b, c, _ in span(edge[n] - slack, edge[n + 1] + slack)) if r not in refs]
        (b1, c1, v1), (b2, c2, v2) = here[0], here[-1]
        name = lambda b: NAMES[b] if isinstance(NAMES[b], str) else NAMES[b][0]  # noqa: E731
        if exact:
            text = f"{name(b1)} {c1}:{v1} to {c2}:{v2}" if b1 == b2 else f"{name(b1)} {c1}:{v1} to {name(b2)} {c2}:{v2}"
        else:  # an estimate is only good to the chapter
            text = f"about {name(b1)} {c1}" + ("" if (b1, c1) == (b2, c2) else f" to {c2}" if b1 == b2 else f" to {name(b2)} {c2}")
        canvas = canvases[page]
        service = canvas["images"][0]["resource"]["service"]["@id"]
        surface = canvas["@id"].rsplit("/", 1)[-1].removesuffix(".json")
        entry = {"ref": refs, "label": f"{canvas['label']}: {text}",
                 "url": f"{service}/full/1400,/0/default.jpg", "thumb": f"{service}/full/400,/0/default.jpg",
                 "page": f"{BODLEIAN}/surfaces/{surface}/"}
        if near:
            entry["near"] = near
        out.append(entry)
    return out


def sinaiticus():
    """The 1911 facsimile photographs the New Testament leaves in order, so the page index of the manuscript applies:
    scan = index position + 34, and + 36 after two leaves that were photographed twice (scans 54 and 55)."""
    canvases = load("sinaiticus.json")["items"]
    out = []
    for k, p in enumerate(ET.parse(RAW / "sinaiticus-ntvmr.xml").getroot().iter("page")):
        content = p.get("indexContent") or ""
        refs = chapters(content, greek_psalms=False)
        n = k + (34 if k < 20 else 36)
        if not refs or n >= len(canvases):
            continue
        base = canvases[n]["items"][0]["items"][0]["body"]["id"].split("/full/")[0]
        if not base.startswith("https://iiif.archive.org/"):
            continue
        out.append({"ref": refs, "label": f"Folio {p.get('folio')}: {content}",
                    "url": f"{base}/full/!1400,1400/0/default.jpg", "thumb": f"{base}/full/!400,400/0/default.jpg",
                    "page": f"https://archive.org/details/{SINAI}/page/n{n}/mode/1up"})
    return out


# ---- more manuscripts --------------------------------------------------------------------------------------------
TEI = {"t": "http://www.tei-c.org/ns/1.0"}


def text_of(e):
    return " ".join("".join(e.itertext()).split()) if e is not None else ""


class Openn:
    """One OPenn manuscript: what its TEI description says, and the addresses of its images."""

    def __init__(self, repo, ident):
        root = ET.parse(RAW / "openn" / f"{repo}-{ident}.xml").getroot()
        licence = root.find(".//t:licence", TEI)  # the first one is for the images
        target = "" if licence is None else licence.get("target") or ""
        if not re.search(r"creativecommons\.org/(publicdomain/|licenses/by(-sa)?/)", target):
            sys.exit(f"openn/{repo}-{ident}.xml: the images carry no open licence")
        by = re.search(r"/licenses/(by(?:-sa)?)/([\d.]+)", target)
        self.licence = f"; image CC {by[1].upper()} {by[2]}" if by else ""
        self.base, self.page = f"{OPENN}/{repo}/{ident}/data/", f"{OPENN}/{repo}/html/{ident}.html"
        self.shelf = text_of(root.find(".//t:msIdentifier/t:idno[@type='call-number']", TEI))
        self.date = text_of(root.find(".//t:origDate", TEI))
        self.summary = text_of(root.find(".//t:msContents/t:summary", TEI))
        self.items = []  # (title, the folio it starts on or None)
        for item in root.iterfind(".//t:msItem", TEI):
            locus = item.find("t:locus", TEI)
            self.items.append((text_of(item.find("t:title", TEI)),
                               None if locus is None else (locus.get("from") or text_of(locus))))
        self.surfaces = {}
        for surface in root.iterfind(".//t:surface", TEI):
            urls = [g.get("url") for g in surface.iterfind("t:graphic", TEI)]
            web = next((u for u in urls if u.startswith("web/")), None)
            if web:
                thumb = next((u for u in urls if u.startswith("thumb/")), web)
                self.surfaces[surface.get("n")] = (self.base + web, self.base + thumb)

    def image(self, side, refs, label):
        url, thumb = self.surfaces[side]
        dated = f" (catalogue date: {self.date})" if self.date else ""
        return {"ref": refs, "label": f"{self.shelf}, {side}: {label}{dated}{self.licence}", "url": url, "thumb": thumb, "page": self.page}


PASSAGE = re.compile(r"(?:[12] )?(?:Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Samuel|Kings|Isaiah|Jeremiah|"
                     r"Ezekiel|Psalms|Job|Proverbs|Ruth|Song of Solomon|Lamentations|Ecclesiastes|Esther|Daniel) \d")


def passage_refs(title):
    """Chapters named by a catalogue title such as 'Targum Onkelos, Leviticus 4:10-8:' or '1st Kings 1:29-2:13'."""
    t = title.replace("1st ", "1 ").replace("2nd ", "2 ")
    m = PASSAGE.search(t)
    if not m:
        return []
    refs = []
    for part in t[m.start():].split(";"):
        found = chapters(part, greek_psalms=False)
        long = re.search(r"(\d+)[.:]\d+\s*-\s*(\d+)[.:]\d+", part)
        if found and long:  # chapters() stops after six; a fragment's title can span more
            book = found[0].split(".")[0]
            found = [f"{book}.{c}" for c in range(int(long[1]), int(long[2]) + 1)]
        refs += found
    return list(dict.fromkeys(refs))


def genizah():
    out = []
    for repo, ids in GENIZAH.items():
        for ident in ids.split():
            ms = Openn(repo, ident)
            title = ms.items[0][0]
            refs = passage_refs(title)
            if not refs:
                sys.exit(f"openn/{repo}-{ident}.xml: no passage in the title {title!r}")
            out += [ms.image(side, refs, title) for side in ms.surfaces]
    return out


PART_BOOKS = {"samuel": "1Sam", "kings": "1Kgs", "chronicles": "1Chr", "habakuk": "Hab", "ezranehemiah": "Ezra",
              "obadiahjonah": "Obad"}


def british():
    out = []
    for ident in BRITISH + BRITISH_PARTS:
        ms = Openn("0047", ident)
        work = re.sub(r"\s*\([^()]*[\u0590-\u05ff][^()]*\)", "", ms.items[0][0])  # drop the Hebrew repeat of the title
        for title, folio in ms.items[1:]:
            if folio not in ms.surfaces:
                continue
            plain_title = re.sub(r"\s*\(.*?\)", "", title).strip()
            book = PART_BOOKS.get(_key(plain_title)) or BOOKS.get(_key(plain_title))
            if book and ident in BRITISH:
                out.append(ms.image(folio, [f"{book}.1"], f"{work}; {title} begins"))
            elif re.match(r"[A-Z][a-z]+ \(?\d+:", title):  # the catalogue gives the verses
                refs = chapters(title.replace("(", "").replace(")", ""), greek_psalms=False)
                if refs:  # the folio is where the passage starts, so only its first chapter is claimed
                    out.append(ms.image(folio, refs[:1], f"{work}; {title} begins"))
    return out


def penn_gospels():
    """Two later copies of Mark. The first chapter pictured comes from the catalogue's summary."""
    out = []
    for ident, ref in zip(PENN_GOSPELS, ("Mark.1", "Mark.2")):
        ms = Openn("0002", ident)
        out.append(ms.image("1r", [ref], ms.summary.rstrip(".")))
    return out


def bodleian(key):
    """(canvas label -> {url, thumb, page}, manifest)"""
    m = load(f"bodleian-{key}.json")
    if "creativecommons.org/licenses/by-nc/4.0" not in str(m.get("attribution")):
        sys.exit(f"bodleian-{key}.json: the licence is no longer CC BY-NC 4.0")
    pages = {}
    for c in m["sequences"][0]["canvases"]:
        service = c["images"][0]["resource"]["service"]["@id"]
        surface = c["@id"].rsplit("/", 1)[-1].removesuffix(".json")
        pages[c["label"]] = {"url": f"{service}/full/1400,/0/default.jpg", "thumb": f"{service}/full/400,/0/default.jpg",
                             "page": f"{BODLEY}/{BODLEY_IDS[key]}/surfaces/{surface}/", "canvas": c["@id"]}
    return pages, m


def bodleian_image(page, refs, label):
    return {"ref": refs, "label": label, "url": page["url"], "thumb": page["thumb"], "page": page["page"]}


def uncials():
    out = []
    for key, name in (("lambda", "Codex Tischendorfianus III (039), MS. Auct. T. inf. 1. 1"),
                      ("laud", "Codex Laudianus (08), MS. Laud Gr. 35, Latin and Greek")):
        pages, _ = bodleian(key)
        for p in ET.parse(RAW / f"{key}-ntvmr.xml").getroot().iter("page"):
            content, folio = p.get("indexContent") or "", p.get("folio")
            refs = chapters(content, greek_psalms=False)
            if refs and f"fol. {folio}" in pages:
                out.append(bodleian_image(pages[f"fol. {folio}"], refs, f"{name}, fol. {folio}: {content}"))
    return out


def cudl_books(name, manuscript, shelf):
    """One picture per book: the page where the manifest says the book begins."""
    m = load(name)
    words = str(m.get("attribution"))
    if "CC BY-NC" not in words or "All rights reserved" in words:
        sys.exit(f"{name}: the images are no longer offered under CC BY-NC")
    canvases = m["sequences"][0]["canvases"]
    number = {c["@id"]: i for i, c in enumerate(canvases)}
    out = []
    for s in m.get("structures", []):
        title = s.get("label", "").removeprefix("Gospel of ")
        book = BOOKS.get(_key(title))
        if not book or not s.get("canvases"):
            continue
        i = number[s["canvases"][0]]
        jp2 = canvases[i]["images"][0]["resource"]["@id"].rsplit("/", 1)[-1]
        out.append(cudl_image(jp2, f"{shelf}, {canvases[i]['label']}: {title} begins", [f"{book}.1"],
                              f"{CUDL}/view/{manuscript}/{i + 1}"))
    return out


def syriac():
    return cudl_books("buchanan.json", "MS-OO-00001-00001", "Buchanan Bible, Oo.1.1,2")


def latin():
    out = cudl_books("kk-1-24.json", "MS-KK-00001-00024", "Gospel book, Kk.1.24")
    pages, m = bodleian("oxon")
    by_canvas = {p["canvas"]: (label, p) for label, p in pages.items()}
    for s in m["structures"]:
        book = BOOKS.get(_key(s.get("label", "")))
        if book and s.get("canvases"):
            label, page = by_canvas[s["canvases"][0]]
            out.append(bodleian_image(page, [f"{book}.1"], f"Codex Oxoniensis, MS. Auct. D. 2. 14, {label}: {s['label']} begins"))
    pages, m = bodleian("selden")
    if "pp. 1" not in str(m["metadata"]):
        sys.exit("bodleian-selden.json: the catalogue no longer says that Acts starts on p. 1")
    out.append(bodleian_image(pages["p. 1"], ["Acts.1"], "Acts (Vulgate), MS. Selden Supra 30, p. 1: Acts begins"))
    return out


def linked(name, url, books, note=""):
    return {"name": name, "url": url, "books": books, "note": note}


ITEMS = [
    ("kennicott-bible", kennicott, {
        "name": "Kennicott Bible (1476): the whole Hebrew Old Testament", "short": "Kennicott", "lang": "he", "order": 0,
        "description": "A Hebrew Bible written in Spain. The pages shown for a chapter are estimated: captions that begin "
                       "\"about\" are within a fraction of a page, and a neighbouring page is shown where that could matter.",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Photo: © Bodleian Libraries, University of Oxford. MS. Kennicott 1, CC BY-NC 4.0.",
        "source_url": f"{BODLEIAN}/"}),
    ("codex-sinaiticus", sinaiticus, {
        "name": "Codex Sinaiticus (4th century): the whole New Testament", "short": "Sinaiticus", "lang": "grc", "order": 0.5,
        "description": "The oldest complete New Testament, in photographs published in 1911.",
        "license": "Public domain", "attribution": "Codex Sinaiticus Petropolitanus, photographic facsimile by H. and K. Lake (1911). "
        "Scan: Internet Archive. Verse index: INTF New Testament Virtual Manuscript Room.",
        "source_url": f"https://archive.org/details/{SINAI}"}),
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
    ("genizah-penn", genizah, {
        "name": "Cairo Genizah Bible fragments (University of Pennsylvania)", "short": "Genizah", "lang": "he", "order": 6,
        "description": "Fragments of Bibles, Targums and Arabic translations in Hebrew letters. Passages are the catalogue's titles.",
        # Each file's own statement applies (sources/manuscripts/openn/*.xml, its availability element): most are in the
        # public domain under the Public Domain Mark 1.0; 0002-82_313_25, 0002-85_126_13a and 0002-85_126_39 are CC BY 4.0.
        "license": "Public Domain Mark 1.0 (most pages); CC BY 4.0 (three files, University of Pennsylvania, 2020)",
        "license_url": "https://openn.library.upenn.edu/ReadMe.html",
        "attribution": "Images and descriptions: University of Pennsylvania Libraries, OPenn. Most pages: free of known copyright restrictions "
                       "(Public Domain Mark 1.0). Three files, 0002-82_313_25, 0002-85_126_13a and 0002-85_126_39: CC BY 4.0.",
        "source_url": "https://openn.library.upenn.edu/html/genizah_contents.html"}),
    ("british-library-hebrew", british, {
        "name": "Hebrew Bibles and Targums (British Library)", "short": "BL Hebrew", "lang": "he", "order": 6.1,
        "description": "Only the page where the catalogue says a book or passage begins is shown. Follow \"at the holder\" "
                       "for the rest of the manuscript.",
        "license": "Public domain", "license_url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "attribution": "British Library images and descriptions (CC0), from OPenn, University of Pennsylvania Libraries.",
        "source_url": "https://openn.library.upenn.edu/html/0047.html",
        "links": [
            linked("Or 9879, the First Gaster Bible (fragments)", f"{OPENN}/0047/html/or_9879.html", OT),
            linked("Or 9882, Bible fragments", f"{OPENN}/0047/html/or_9882.html", OT),
            linked("Or 9881, three fragments of the Pentateuch", f"{OPENN}/0047/html/or_9881.html", OT[:5]),
            linked("Add MS 4707, Pentateuch scroll", f"{OPENN}/0047/html/add_ms_4707.html", OT[:5]),
            linked("Or 11016, fragment of Psalms", f"{OPENN}/0047/html/or_11016.html", ["Ps"])]}),
    ("bodleian-uncials", uncials, {
        "name": "Greek uncials at the Bodleian: Luke, John and Acts", "short": "Uncials", "lang": "grc", "order": 6.2,
        "description": "Codex Tischendorfianus III (Luke and John) and Codex Laudianus (Acts).",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Photo: © Bodleian Libraries, University of Oxford, CC BY-NC 4.0. Verse index: INTF New Testament Virtual "
                       "Manuscript Room.",
        "source_url": f"{BODLEY}/{BODLEY_IDS['laud']}/"}),
    ("syriac-buchanan", syriac, {
        "name": "Buchanan Bible (Syriac, about the 12th century)", "short": "Syriac", "lang": "syr", "order": 6.3,
        "description": "A Bible in Syriac. Only the first page of each book is shown, as listed by the Library.",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Cambridge University Library, MS Oo.1.1,2, CC BY-NC 4.0.",
        "source_url": f"{CUDL}/view/MS-OO-00001-00001/1"}),
    ("latin-gospels", latin, {
        "name": "Early Latin Gospels and Acts (6th to 8th century)", "short": "Latin", "lang": "la", "order": 6.4,
        "description": "Only the first page of each book is shown, as listed by the holder.",
        "license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": NC,
        "attribution": "Cambridge University Library (MS Kk.1.24) and © Bodleian Libraries, University of Oxford, CC BY-NC 4.0.",
        "source_url": f"{BODLEY}/{BODLEY_IDS['oxon']}/"}),
    ("penn-mark", penn_gospels, {
        "name": "Mark in Coptic and in Arabic (18th to 19th century)", "short": "Coptic", "order": 6.5,
        "description": "Two later copies. Only the first page is shown.",
        "license": "Public domain", "license_url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "attribution": "Images: University of Pennsylvania Libraries, OPenn. Descriptions © University of Pennsylvania Libraries, CC BY 4.0.",
        "source_url": f"{OPENN}/0002/html/kcajs_rar_ms189.html",
        "links": [
            linked("Selections from the New Testament and Psalms in Coptic (Columbia)", f"{OPENN}/0032/html/ms_or_397.html",
                   NT + ["Ps"]),
            linked("The four Gospels in Arabic, 1792", f"{OPENN}/0002/html/kcajs_rar_ms168.html", NT[:4])]}),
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
    check_pins()
    for item_id, make, meta in ITEMS:
        images = make()
        if make not in (kennicott, sinaiticus):  # those two are already in page order
            images.sort(key=order_key)
        if not images:
            sys.exit(f"{item_id}: no images found; check sources/manuscripts/ (run `fetch`)")
        write(item_id, meta, images)
        print(f"  {item_id}: {len(images)} images, {len({r for i in images for r in i['ref']})} chapters")
    write("codex-alexandrinus", ALEXANDRINUS)
    write("manuscripts-elsewhere", {
        "name": "More manuscripts, on their holders' sites", "short": "Elsewhere", "order": 9,
        "description": "These holders require permission to republish, or their terms could not be read, so the site links to them.",
        "links": [{"name": n, "url": u, "books": b, "note": note} for n, u, b, note in LINKS],
        "license": "Links only; nothing is republished here", "source": "Links to the holding libraries' own sites"})


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": lambda: fetch("--accept" in sys.argv), "import": build}.get(command, lambda: sys.exit(__doc__))()
