"""CCEL-07: the Ante-Nicene and Nicene and Post-Nicene Fathers (Schaff), ThML -> content/background/. Standard library only.

    python3 scripts/ccel.py import ccel-anf ccel-npnf1 ccel-npnf2

One entry per series; its works are the volumes; a "book" is a division of the volume, cut into its own divisions when it
is long. The nodes are the background reader's (scripts/import_background.py), with three more: ["t", title] marks a
place for the chapter list and prints nothing, and ["table", ...], ["tr", ...], ["td", ...] keep the file's tables.
The words and paragraphs are the file's, with its headings and footnotes. Left out: CCEL's own title pages and generated
indexes, the file headers it keeps inside the body, and printed page numbers. A volume's own indexes are kept.
"""
import collections
import gzip
import json
import re

import ccel
import sword
from ccel_commentary import DIV, own_division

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


# CCEL-12: church history and one missing Father. One entry per work (Schaff's two volumes are one). "url" is the CCEL
# page the credit links to, where it is not the work's own.
def single(work, order, name, short, author, title, years, description):
    return {"works": [work], "order": order, "name": name, "short": short, "author": author, "title": title, "years": years,
            "description": description}


SERIES.update({
    "ccel-demonstration": single("irenaeus/demonstr", 6, "Irenaeus: Demonstration of the Apostolic Preaching", "Demonstration",
                                 "Irenaeus, translated by J. Armitage Robinson", "The Demonstration of the Apostolic Preaching", "1920",
                                 "Irenaeus's short summary of the apostles' teaching (second century), in J. Armitage Robinson's translation. Not part of the Bible."),
    "ccel-schaff-history": {
        "works": [f"schaff/hcc{n}" for n in range(1, 9)], "order": 7, "name": "Schaff: History of the Christian Church", "short": "Schaff History",
        "author": "Philip Schaff", "title": "History of the Christian Church, volumes 1 to 8", "years": "first published 1858-1892, revised editions",
        "url": f"{ccel.HOST}/ccel/schaff",
        "description": "Philip Schaff's history of the Christian church, from the apostles to the Reformation. Not part of the Bible.",
    },
    "ccel-robertson": single("robertson/history", 8, "Robertson: Sketches of Church History", "Robertson", "J. C. Robertson",
                             "Sketches of Church History, from AD 33 to the Reformation", "1904",
                             "A short history of the church from the apostles to the Reformation, by J. C. Robertson. Not part of the Bible."),
    "ccel-bede": single("bede/history", 9, "Bede: Ecclesiastical History of England", "Bede", "Bede, revised translation by A. M. Sellar",
                        "Ecclesiastical History of England", "1907",
                        "Bede's history of the church in England, finished in 731, in A. M. Sellar's revised translation. Not part of the Bible."),
    "ccel-miller": single("miller/history", 10, "Miller: Short Papers on Church History", "Miller", "Andrew Miller",
                          "Short Papers on Church History", "1874", "Andrew Miller's church history in short chapters. Not part of the Bible."),
    "ccel-bacon": single("bacon_lw/history", 11, "Bacon: A History of American Christianity", "Bacon", "Leonard Woolsey Bacon",
                         "A History of American Christianity", "1897",
                         "Leonard Woolsey Bacon's history of Christianity in America to the 1890s. Not part of the Bible."),
    "ccel-baird": single("baird/huguenots", 12, "Baird: History of the Rise of the Huguenots", "Huguenots", "Henry M. Baird",
                         "History of the Rise of the Huguenots", "1880",
                         "Henry M. Baird's history of the French Protestants from 1515 to 1574. Not part of the Bible."),
    "ccel-wace": single("wace/biodict", 13, "Wace: Dictionary of Christian Biography", "Christian Biography", "Henry Wace and William C. Piercy, editors",
                        "A Dictionary of Christian Biography and Literature to the End of the Sixth Century A.D.", "1911",
                        "People, writings and sects of the first six centuries, edited by Henry Wace and William Piercy. Not part of the Bible."),
})


SERIES["ccel-edersheim"] = single(
    "edersheim/lifetimes", 14, "Edersheim: The Life and Times of Jesus the Messiah", "Edersheim", "Alfred Edersheim",
    "The Life and Times of Jesus the Messiah", "1883",
    "Alfred Edersheim's life of Jesus, with the Jewish world and writings of his day. Not part of the Bible.")


def squeeze(s):
    """Runs of white space become one space. An em space stays: Wace sets off the parts of a list with it."""
    return re.sub(r"[^\S\u2003]+", " ", s or "")


def nodes(e, out, ref=None):
    """Append the nodes of element `e` (not its tail) to `out`."""
    if e.tag in SKIP:
        return
    if DIV.fullmatch(e.tag) and own_division(e):
        return
    kids = []
    if e.text:
        kids.append(squeeze(e.text))
    for c in e:
        nodes(c, kids, ref)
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
    elif e.tag == "term":  # a dictionary's headword: it can be jumped to and prints as a heading
        out.append(["t", " ".join("".join(e.itertext()).split())])
        out.append(["h", merged])
    elif e.tag == "note":
        out.append(["note", "footnote", merged])
    elif e.tag in KIND:
        out.append([KIND[e.tag], merged])
    elif DIV.fullmatch(e.tag):
        title = " ".join(e.attrib.get("title", "").split())
        if title:
            out.append(["t", title])
        out.extend(merged)
    elif e.tag == "scripRef" and ref and kids:
        to = ref(e.attrib.get("osisRef", ""), "".join(e.itertext()))
        out.extend([["r", to, merged]] if to else merged)
    else:  # an element that only classifies or styles words
        out.extend(merged)


def unlinked(ns):
    """The nodes as they were before references were marked: each ["r", ...] replaced by its words."""
    out = []
    for n in ns:
        if isinstance(n, str):
            if out and isinstance(out[-1], str):
                out[-1] = squeeze(out[-1] + n)
            else:
                out.append(n)
        elif n[0] == "r":
            for k in unlinked(n[2]):
                if out and isinstance(out[-1], str) and isinstance(k, str):
                    out[-1] = squeeze(out[-1] + k)
                else:
                    out.append(k)
        else:
            out.append([unlinked(x) if isinstance(x, list) else x for x in n] if n[0] != "t" else n)
    return out


def size(e):
    return sum(map(len, e.itertext()))


def title_of(div):
    t = " ".join(div.attrib.get("title", "").split())
    if not t:
        head = next((c for c in div.iter() if re.fullmatch(r"h[1-6]", c.tag)), None)
        t = " ".join("".join(head.itertext()).split()) if head is not None else ""
    return t


def cut(div, above, ref=None):
    """[(label, [node])] for a division: whole, or its own divisions when it is long. Text before the first of those
    is a part of its own, under the division's name."""
    title = title_of(div)
    if title.lower() == "title page" and size(div) > BOOK_SIZE:  # a wrapper round a whole book: its parts go by their own names
        title = ""
    label = ": ".join(x for x in (above, title) if x)
    subs = [c for c in div if DIV.fullmatch(c.tag)]
    if size(div) <= BOOK_SIZE or not subs:
        out = []
        nodes(div, out, ref)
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
            if not own_division(c):
                books.extend(cut(c, label, ref))
            if (c.tail or "").strip():
                books[-1][1].append(squeeze(c.tail))
            continue
        target = books[-1][1] if started else lead
        nodes(c, target, ref)
        if (c.tail or "").strip():
            target.append(squeeze(c.tail))
    if any(not isinstance(n, str) or n.strip() for n in lead):
        if books and len(json.dumps(unlinked(lead), ensure_ascii=False)) < 300:  # a heading or two: they open the first part
            books[0] = (books[0][0], lead + books[0][1])
        else:
            books.insert(0, (label or "Title Page", lead))
    return books


def convert(data, ref=None):
    """([(label, [node])], head) of one volume."""
    root = ccel.parse(data)
    body = root.find("ThML.body")
    books = []
    for c in body:
        if DIV.fullmatch(c.tag) and not own_division(c):
            books.extend(cut(c, "", ref))
    return books, ccel.head(root)


def series_url(spec):
    """The CCEL page an entry's credit links to."""
    if "url" in spec:
        return spec["url"]
    return ccel.work_url(spec["works"][0]) if len(spec["works"]) == 1 else f"{ccel.HOST}/ccel/schaff"


def import_series(spec_id):
    spec = SERIES[spec_id]
    pins = [ccel.load_pin(w) for w in spec["works"]]
    for pin in pins:
        if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
            raise ccel.CcelError(f"{pin['work']}: tier {pin['tier']} without a recorded confirmation from CCEL (CCEL-00)")
    d = ccel.CONTENT / "background" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    works, total, tally = [], 0, collections.Counter()
    for n, (work, pin) in enumerate(zip(spec["works"], pins), 1):
        books, head = convert(ccel.raw(work), ccel.quoting_linker(sword.kjv_counts(), tally))
        wid = work.split("/")[1]
        doc = {"work": wid, "lang": "en", "edition": head["title"], "source_url": pin["work_url"], "front": [],
               "books": [{"n": str(i), "label": label, "nodes": ns} for i, (label, ns) in enumerate(books, 1)]}
        body = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (d / f"{wid}.en.json.gz").write_bytes(gzip.compress(body, 9, mtime=0))
        title = head["title"].split(".", 1)[-1].strip() if head["title"].startswith(("ANF", "NPNF")) else head["title"]
        title = re.sub(r"^History of the Christian Church, Volume [IVX]+: ", "", title)
        works.append({"id": wid, "title": f"Volume {n}: {title}" if len(spec["works"]) > 1 else spec["title"], "langs": ["en"], "ext": "json.gz"})
        total += len(books)
    url = series_url(spec)
    meta = {"id": spec_id, "type": "background", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description")},
            "caveat": NOT_SCRIPTURE, "license": "Public domain, as stated by CCEL",
            "attribution": f"{spec['author']}, {spec['title']} ({spec['years']}). Text from the {ccel.VIA}, {url.removeprefix('https://')}. Public domain.",
            "via": ccel.VIA, "via_url": url, "source": ccel.VIA, "source_url": url, "managed": "ccel", "works": works}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {spec_id}: {len(works)} volumes, {total} books; references: {dict(sorted(tally.items()))}")
