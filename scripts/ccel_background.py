"""CCEL-07: the Ante-Nicene and Nicene and Post-Nicene Fathers (Schaff), ThML -> content/background/. Standard library only.

    python3 scripts/ccel.py import ccel-anf ccel-npnf1 ccel-npnf2

One entry per series; its works are the volumes; a "book" is a division of the volume, cut into its own divisions when it
is long. The nodes are the background reader's (scripts/import_background.py), with three more: ["t", title] marks a
place for the chapter list and prints nothing, and ["table", ...], ["tr", ...], ["td", ...] keep the file's tables.
The words and paragraphs are the file's, with its headings and footnotes. Left out: CCEL's own title pages and generated
indexes, the file headers it keeps inside the body, and printed page numbers. A volume's own indexes are kept.
"""
import gzip
import json
import re

import ccel
from ccel_commentary import CCEL_OWN, DIV

BOOK_SIZE = 300_000  # characters of text above which a division is cut at its own divisions
NOT_SCRIPTURE = "Background text. Not part of the Bible."
SKIP = ccel.SKIP | {"index", "ThML.head", "style"}
KIND = {"p": "p", "h1": "h", "h2": "h", "h3": "h", "h4": "h", "h5": "h", "h6": "h", "i": "i", "em": "i", "ul": "list", "ol": "list",
        "li": "item", "l": "l", "blockquote": "block", "verse": "block", "table": "table", "tr": "tr", "td": "td", "th": "td", "br": "br"}

SERIES = {
    "ccel-anf": {
        "works": [f"schaff/anf{n:02d}" for n in range(1, 10)], "order": 3, "name": "Ante-Nicene Fathers", "short": "Ante-Nicene",
        "years": "1885-1896", "description": "Christian writers before the Council of Nicaea (325), in English, with the editors' notes. Not part of the Bible.",
        "title": "The Ante-Nicene Fathers", "author": "Alexander Roberts, James Donaldson and A. Cleveland Coxe, editors",
    },
    "ccel-npnf1": {
        "works": [f"schaff/npnf1{n:02d}" for n in range(1, 15)], "order": 4, "name": "Nicene and Post-Nicene Fathers, first series",
        "short": "NPNF 1", "years": "1886-1890", "description": "Augustine and Chrysostom in English, with the editors' notes. Not part of the Bible.",
        "title": "Nicene and Post-Nicene Fathers, first series", "author": "Philip Schaff, editor",
    },
    "ccel-npnf2": {
        "works": [f"schaff/npnf2{n:02d}" for n in range(1, 15)], "order": 5, "name": "Nicene and Post-Nicene Fathers, second series",
        "short": "NPNF 2", "years": "1890-1900",
        "description": "Eusebius, Athanasius, Jerome, the Councils and others in English, with the editors' notes. Not part of the Bible.",
        "title": "Nicene and Post-Nicene Fathers, second series", "author": "Philip Schaff and Henry Wace, editors",
    },
}


def squeeze(s):
    return re.sub(r"\s+", " ", s or "")


def nodes(e, out):
    """Append the nodes of element `e` (not its tail) to `out`."""
    if e.tag in SKIP:
        return
    if DIV.fullmatch(e.tag) and CCEL_OWN.match(" ".join(e.attrib.get("title", "").split())):
        return
    kids = []
    if e.text:
        kids.append(squeeze(e.text))
    for c in e:
        nodes(c, kids)
        if c.tail:
            kids.append(squeeze(c.tail))
    merged = []
    for k in kids:
        if isinstance(k, str) and merged and isinstance(merged[-1], str):
            merged[-1] = squeeze(merged[-1] + k)
        else:
            merged.append(k)
    if e.tag == "br":
        out.append(["br"])
    elif e.tag == "note":
        out.append(["note", "footnote", merged])
    elif e.tag in KIND:
        out.append([KIND[e.tag], merged])
    elif DIV.fullmatch(e.tag):
        title = " ".join(e.attrib.get("title", "").split())
        if title:
            out.append(["t", title])
        out.extend(merged)
    else:  # an element that only classifies or styles words
        out.extend(merged)


def size(e):
    return sum(map(len, e.itertext()))


def title_of(div):
    t = " ".join(div.attrib.get("title", "").split())
    if not t:
        head = next((c for c in div.iter() if re.fullmatch(r"h[1-6]", c.tag)), None)
        t = " ".join("".join(head.itertext()).split()) if head is not None else ""
    return t


def cut(div, above):
    """[(label, [node])] for a division: whole, or its own divisions when it is long. Text before the first of those
    is a part of its own, under the division's name."""
    label = ": ".join(x for x in (above, title_of(div)) if x)
    subs = [c for c in div if DIV.fullmatch(c.tag)]
    if size(div) <= BOOK_SIZE or not subs:
        out = []
        nodes(div, out)
        if out and out[0][0] == "t":
            out.pop(0)
        return [(label, out)]
    books, lead = [], []
    if (div.text or "").strip():
        lead.append(squeeze(div.text))
    started = False
    for c in div:
        if DIV.fullmatch(c.tag):
            started = True
            if not CCEL_OWN.match(title_of(c)):
                books.extend(cut(c, label))
            if (c.tail or "").strip():
                books[-1][1].append(squeeze(c.tail))
            continue
        target = books[-1][1] if started else lead
        nodes(c, target)
        if (c.tail or "").strip():
            target.append(squeeze(c.tail))
    if any(not isinstance(n, str) or n.strip() for n in lead):
        if books and len(json.dumps(lead, ensure_ascii=False)) < 300:  # a heading or two: they open the first part
            books[0] = (books[0][0], lead + books[0][1])
        else:
            books.insert(0, (label, lead))
    return books


def convert(data):
    """([(label, [node])], head) of one volume."""
    root = ccel.parse(data)
    body = root.find("ThML.body")
    books = []
    for c in body:
        if DIV.fullmatch(c.tag) and not CCEL_OWN.match(title_of(c)):
            books.extend(cut(c, ""))
    return books, ccel.head(root)


def import_series(spec_id):
    spec = SERIES[spec_id]
    pins = [ccel.load_pin(w) for w in spec["works"]]
    for pin in pins:
        if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
            raise ccel.CcelError(f"{pin['work']}: tier {pin['tier']} without a recorded confirmation from CCEL (CCEL-00)")
    d = ccel.CONTENT / "background" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    works, total = [], 0
    for n, (work, pin) in enumerate(zip(spec["works"], pins), 1):
        books, head = convert(ccel.raw(work))
        wid = work.split("/")[1]
        doc = {"work": wid, "lang": "en", "edition": head["title"], "source_url": pin["work_url"], "front": [],
               "books": [{"n": str(i), "label": label, "nodes": ns} for i, (label, ns) in enumerate(books, 1)]}
        body = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (d / f"{wid}.en.json.gz").write_bytes(gzip.compress(body, 9, mtime=0))
        title = head["title"].split(".", 1)[-1].strip() if head["title"].startswith(("ANF", "NPNF")) else head["title"]
        works.append({"id": wid, "title": f"Volume {n}: {title}", "langs": ["en"], "ext": "json.gz"})
        total += len(books)
    url = f"{ccel.HOST}/ccel/schaff"
    meta = {"id": spec_id, "type": "background", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description")},
            "caveat": NOT_SCRIPTURE, "license": "Public domain, as stated by CCEL",
            "attribution": f"{spec['author']}, {spec['title']} ({spec['years']}). Text from the {ccel.VIA}, ccel.org/ccel/schaff. Public domain.",
            "via": ccel.VIA, "via_url": url, "source": ccel.VIA, "source_url": url, "managed": "ccel", "works": works}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {spec_id}: {len(works)} volumes, {total} books")
