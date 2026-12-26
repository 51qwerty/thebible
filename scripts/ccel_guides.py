"""CCEL-06: creeds and catechisms in ThML as pages of a reading guide ("Creeds and Reading"). Standard library only.

    python3 scripts/ccel.py import ccel-heidelberg ccel-larger ccel-dort

A page is a division of the file (a confession, a part of a catechism, a head of doctrine). Blocks are the guide
reader's: ["h", text], ["p", text], ["table", [[cell, ...], ...]]. The words and paragraphs are the file's; only CCEL's
own divisions (title page, generated indexes) are left out, and footnotes follow their paragraph as `[n] text`.
"""
import json
import re
import xml.etree.ElementTree as ET

import ccel
from ccel_commentary import DIV, own_division

PART_SIZE = 150_000  # characters of blocks in one data file, as scripts/books.py
HEADING = re.compile(r"h[1-6]")
SHARP = ("These are historic statements, to be tested by Scripture. Christians disagree with them on several points, "
         "and they use the sharp language of their century about other churches.")

# Schaff's Creeds of Christendom is not here: CCEL's text mentions events of 1929, so it is the 1931 revision, which the
# United States releases on 2027-01-01. Add it after that date, or when the owner decides otherwise.
WORKS = {
    "ccel-heidelberg": {
        "work": "anonymous/heidelberg", "order": 4, "name": "Heidelberg Catechism", "short": "Heidelberg",
        "author": "Zacharias Ursinus and Caspar Olevianus", "title": "The Heidelberg Catechism", "year": 1563,
        "description": "The Heidelberg Catechism (1563), with its Scripture texts written out.",
    },
    "ccel-larger": {
        "work": "anonymous/westminster2", "order": 5, "name": "Westminster Larger Catechism", "short": "Larger Catechism",
        "author": "Westminster Assembly", "title": "The Westminster Larger Catechism", "year": 1647,
        "description": "The Westminster Larger Catechism (1647).",
    },
    "ccel-dort": {
        "work": "anonymous/canonsofdort", "order": 6, "name": "Canons of Dort", "short": "Dort",
        "author": "Synod of Dort", "title": "Canons of Dort", "year": 1619,
        "description": "The Canons of the Synod of Dort (1619), the Reformed answer to the five Arminian articles.",
    },
    "ccel-luther-small": {
        "work": "luther/smallcat", "order": 7, "name": "Luther's Small Catechism", "short": "Small Catechism",
        "author": "Martin Luther, translated by Robert E. Smith", "title": "The Small Catechism", "year": 1529,
        "description": "Martin Luther's Small Catechism (1529).",
    },
    "ccel-luther-large": {
        "work": "luther/largecatechism", "order": 8, "name": "Luther's Large Catechism", "short": "Large Catechism",
        "author": "Martin Luther", "title": "The Large Catechism", "year": 1529,
        "description": "Martin Luther's Large Catechism (1529).",
    },
    "ccel-spurgeon-catechism": {
        "work": "spurgeon/catechism", "order": 9, "name": "Spurgeon's Puritan Catechism", "short": "Puritan Catechism",
        "author": "C. H. Spurgeon", "title": "A Puritan Catechism", "year": 1855,
        "description": "The catechism C. H. Spurgeon compiled for his church (1855).",
    },
}


class Pages:
    depth = 2  # the deepest division that opens a page of its own

    def __init__(self, counts, tally):
        self.ctx = ccel.Ctx(ccel.linker(counts, tally))
        self.pages, self.page, self.group, self.dropped = [], None, "", []

    def open(self, title):
        self.page = {"title": title or "Introduction", "group": self.group or title or "Contents", "blocks": []}
        self.pages.append(self.page)

    def add(self, block):
        if self.page is None:
            self.open(self.group)
        self.page["blocks"].append(block)

    def paragraphs(self, e):
        return [p for text in ccel.blocks(e, self.ctx) for p in text.split("\n\n") if p]

    def table(self, e):
        rows, notes = [], []
        for tr in e.iter("tr"):
            row = []
            for td in tr:
                cell = []
                for p in self.paragraphs(td):
                    (notes if re.match(r"\[\w*\] ", p) else cell).append(p)
                row.append("\n\n".join(cell))
            if any(row):
                rows.append(row)
        if rows:
            self.add(["table", rows])
        for n in notes:
            self.add(["p", n])

    def loose(self, run):
        if "".join(run.itertext()).strip():
            for p in self.paragraphs(run):
                self.add(["p", p])

    def walk(self, e):
        if DIV.fullmatch(e.tag):
            title = " ".join(e.attrib.get("title", "").split())
            if own_division(e):
                self.dropped.append(title)
                return
            level = int(e.tag[3])
            if level == 1:
                self.group, self.page = title, None
            elif level <= self.depth:
                self.open(title)
        if e.tag in ccel.SKIP:
            return
        if e.tag == "table":
            self.table(e)
        elif HEADING.fullmatch(e.tag):
            paras = self.paragraphs(e)
            if paras:  # a heading is printed plain: the reader does not read link marks in it
                self.add(["h", re.sub(r"\{[\w.-]+\|([^{}]*)\}", r"\1", paras[0]).replace("*", "")])
            for p in paras[1:]:
                self.add(["p", p])
        elif DIV.fullmatch(e.tag) or e.tag == "ThML.body" or (e.tag not in ("ol", "ul") and any(c.tag in ccel.BLOCKS for c in e)):
            run = ET.Element("x")
            run.text = e.text
            for c in e:
                if c.tag in ccel.BLOCKS or DIV.fullmatch(c.tag):
                    self.loose(run)
                    self.walk(c)
                    run = ET.Element("x")
                    run.text = c.tail
                else:
                    run.append(c)
            self.loose(run)
        else:
            for p in self.paragraphs(e):
                self.add(["p", p])


def convert(spec_id, data):
    """({notice, pages}, tally)."""
    import collections
    import sword
    tally = collections.Counter()
    w = Pages(sword.kjv_counts(), tally)
    w.walk(ccel.parse(data).find("ThML.body"))
    pages = [p for p in w.pages if p["blocks"]]
    part, size, seen, out = 0, 0, collections.Counter(), []
    for n, p in enumerate(pages):
        length = len(json.dumps(p["blocks"], ensure_ascii=False))
        if size and size + length > PART_SIZE:
            part, size = part + 1, 0
        size += length
        seen[p["title"]] += 1
        title = p["title"] + (f" ({seen[p['title']]})" if seen[p["title"]] > 1 else "")
        out.append({"id": f"{n:03d}", "title": title, "group": p["group"], "part": f"p{part:02d}", "blocks": p["blocks"]})
    return {"pages": out}, {"references": w.ctx.refs, "linked": tally["linked"], "left as text": tally["left as text"],
                            "divisions left out": w.dropped}


def import_guide(spec_id):
    spec = WORKS[spec_id]
    pin = ccel.load_pin(spec["work"])
    if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
        raise ccel.CcelError(f"{pin['work']}: tier {pin['tier']} without a recorded confirmation from CCEL (CCEL-00)")
    guide, tally = convert(spec_id, ccel.raw(spec["work"]))
    d = ccel.CONTENT / "guide" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": spec_id, "type": "guide", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description")}, "caveat": SHARP}
    meta.update(ccel.credit_fields(pin, spec["author"], spec["title"], spec["year"]))
    meta.update(managed="ccel", file="guide.json")
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
    dump("meta.json", meta)
    dump("guide.json", guide)
    print(f"  {spec_id}: {len(guide['pages'])} pages, {sum(len(p['blocks']) for p in guide['pages'])} blocks; {tally}")
