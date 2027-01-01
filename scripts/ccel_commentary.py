"""CCEL-03 to CCEL-05: commentaries in ThML as verse-keyed commentary entries. Standard library only.

    python3 scripts/ccel.py import jfb wesley barnes pnt calvin-cts

The text is the file's own, paragraph for paragraph, with its headings and footnotes. Only CCEL's own divisions (title
page, acknowledgements, its "about the electronic edition" page, the generated indexes) are left out; every one is printed
by the import. A footnote follows the paragraph that holds it as `[n] text`.

How a paragraph finds its verse:
  * The file marks it with <scripCom osisRef>. A mark at the start of a paragraph covers that paragraph; a mark at its end
    covers the next one (People's New Testament). Marks for several books with no text between them (Calvin's harmonies)
    each get the comment.
  * Wesley marks only chapters; a paragraph that opens with a verse number ("29. ") starts the comment on that verse.
  * Text in a division before its first mark (book introductions, prefaces) is kept as an introduction of that book, or
    of that chapter.
  * A heading such as "17-19." at the start of a comment widens it to those verses.
  * Two volumes have no marks. Bennett's Chronicles is placed by the references its chapter headings print; Maclaren's
    volume from 2 Corinthians to 1 Timothy by the reference printed after the text at the head of each sermon.
"""
import gzip
import json
import re
import xml.etree.ElementTree as ET

import ccel

CONTAINERS = ccel.BLOCKS | {"l", "td", "th"}
DIV = re.compile(r"div[1-6]")
CCEL_OWN = re.compile(r"^(acknowledge?ments?|indexes|index of (scripture|greek|hebrew|latin|french|german|pages|names)\b.*"
                      r"|(greek|hebrew|latin|french|german) words and phrases|title page|cover|about this book|about the electronic edition)$", re.I)
CAPTION = re.compile(r"\{(\w+)\.(\d+)\.(\d+)(?:-(\d+))?\|[^}]*\}")
RANGE = re.compile(r"^(?:Verses? |Ver\. )?(\d+)\s*(?:-|\u2013|\u2014|,)\s*(\d+)\b")

def own_division(div):
    """Whether a division is CCEL's own and left out. A "Title Page" that holds other divisions is not one: in two of the
    Fathers' volumes the file wraps the book's own text in it (all of Hilary of Poitiers in npnf209, the preface in anf01)."""
    title = " ".join(div.attrib.get("title", "").split())
    if not CCEL_OWN.match(title):
        return False
    return not (title.lower() == "title page" and any(DIV.fullmatch(c.tag) and not c.attrib.get("title", "").lower().startswith("title page")
                                                       for c in div))


WORKS = {
    "jfb": {
        "works": ["jamieson/jfb"], "order": 6, "name": "Jamieson, Fausset and Brown", "short": "JFB",
        "author": "Robert Jamieson, A. R. Fausset and David Brown", "title": "Commentary Critical and Explanatory on the Whole Bible", "year": 1871,
        "description": "Jamieson, Fausset and Brown's commentary on the whole Bible (1871), verse by verse.",
    },
    "wesley": {
        "works": ["wesley/notes"], "order": 7, "verse_numbers": True, "name": "John Wesley: Explanatory Notes", "short": "Wesley",
        "author": "John Wesley", "title": "Wesley's Notes on the Bible", "year": "1754-1765",
        "description": "John Wesley's short notes on the whole Bible (1754-1765).",
    },
    "barnes": {
        "works": ["barnes/ntnotes"], "order": 8, "name": "Albert Barnes: Notes on the New Testament", "short": "Barnes",
        "author": "Albert Barnes", "title": "Notes on the New Testament", "year": "1832-1851",
        "description": "Albert Barnes's notes on the New Testament (1832-1851). His Old Testament volumes are page pictures at CCEL and are not here.",
    },
    "pnt": {
        "works": ["johnson_bw/pnt"], "order": 9, "end_marks": True, "name": "The People's New Testament", "short": "PNT",
        "author": "B. W. Johnson", "title": "The People's New Testament", "year": 1891,
        "description": "B. W. Johnson's notes on the New Testament (1891).",
    },
    "calvin-cts": {
        "works": [f"calvin/calcom{n:02d}" for n in range(1, 46)], "order": 10, "parallels": True, "name": "John Calvin: Commentaries (Calvin Translation Society)",
        "short": "Calvin (CTS)", "author": "John Calvin", "title": "Commentaries (Calvin Translation Society edition, 45 volumes)", "year": "1843-1855",
        "description": "Calvin's commentaries in the Calvin Translation Society's English edition (1843-1855), with its prefaces and notes.",
    },
}


def one(order, work, name, short, author, title, year, description, **more):
    return {"works": [work], "order": order, "name": name, "short": short, "author": author, "title": title, "year": year,
            "description": description, **more}


# Added 2026-12-25, after CCEL's permission for works whose rights field is empty (config/ccel/*.json records it).
WORKS.update({
    "catena-aurea": {
        "works": ["aquinas/catena1", "aquinas/catena2"], "order": 11, "verse_numbers": True, "name": "Thomas Aquinas: Catena Aurea (Matthew, Mark)", "short": "Catena Aurea",
        "author": "Thomas Aquinas", "title": "Catena Aurea", "year": "1842",
        "description": "Thomas Aquinas's chain of comments from the church fathers on Matthew and Mark, in the Oxford English edition (1842).",
    },
    "matthew-henry-concise": one(12, "henry/mhcc", "Matthew Henry: Concise Commentary", "Henry Concise", "Matthew Henry",
                                 "Concise Commentary on the Whole Bible", "1706-1721", "The short form of Matthew Henry's commentary."),
    "mcgarvey-acts": one(14, "mcgarvey/acts", "J. W. McGarvey: Commentary on Acts", "McGarvey", "J. W. McGarvey",
                         "A Commentary on Acts of the Apostles", "1863", "J. W. McGarvey's commentary on Acts."),
    "mcgarvey-gospels": one(15, "mcgarvey/gospels", "J. W. McGarvey: The Four-Fold Gospel", "Four-Fold Gospel", "J. W. McGarvey and Philip Y. Pendleton",
                            "The Four-Fold Gospel", 1914, "A harmony of the four Gospels with comments (1914)."),
    "ryle-matthew": one(16, "ryle/matthew", "J. C. Ryle: Expository Thoughts on Matthew", "Ryle", "J. C. Ryle",
                        "Expository Thoughts on Matthew", "1856", "J. C. Ryle's thoughts on Matthew, passage by passage."),
    "lightfoot-talmud": one(17, "lightfoot/talmud", "John Lightfoot: From the Talmud and Hebraica", "Lightfoot", "John Lightfoot",
                            "From the Talmud and Hebraica", "1600s", "John Lightfoot's notes on the Gospels, Acts, Romans and 1 Corinthians from Jewish writings."),
    "hodge-ephesians": one(18, "hodge/ephesians", "Charles Hodge: Ephesians", "Hodge", "Charles Hodge",
                           "A Commentary on the Epistle to the Ephesians", "1856", "Charles Hodge's commentary on Ephesians."),
    "trench-seven-churches": one(19, "trench/7churches", "R. C. Trench: The Seven Churches", "Trench", "Richard Chenevix Trench",
                                 "Commentary on the Epistles to the Seven Churches in Asia", "1861", "Trench on Revelation 2 and 3."),
    "bullinger-revelation": one(20, "bullinger/apocalypse", "E. W. Bullinger: Commentary on Revelation", "Bullinger", "E. W. Bullinger",
                                "Commentary on Revelation", 1909, "E. W. Bullinger's reading of Revelation, one school's view of the book."),
    "jowett-peter": one(21, "jowett/epistpeter", "J. H. Jowett: The Epistles of St. Peter", "Jowett", "John Henry Jowett",
                        "The Epistles of St. Peter", "1905", "J. H. Jowett's devotional commentary on 1 and 2 Peter."),
    "meyer-hebrews": one(22, "meyer/into_holiest", "F. B. Meyer: The Way into the Holiest", "Meyer", "F. B. Meyer",
                         "The Way into the Holiest: Expositions of the Epistle to the Hebrews", "1893", "F. B. Meyer's expositions of Hebrews."),
    "maclaren": {
        "works": [f"maclaren/{w}" for w in ("gen_num", "deut", "2kings_eccl", "psalms", "isa_jer", "ezek_matt1", "matt2", "mark", "luke", "john1",
                                           "john2", "acts", "rom_cor", "iicor_tim")],
        "order": 23, "name": "Alexander Maclaren: Expositions of Holy Scripture", "short": "Maclaren", "author": "Alexander Maclaren",
        "title": "Expositions of Holy Scripture", "year": "1900s",
        "description": "Alexander Maclaren's expositions of passages of Scripture.",
    },
    "expositors-bible": {
        "works": """dods/expositor1 chadwick/expositor2 kellogg/expositor3 watson_ra/expositornum harper/expositordeut blaikie/expositorjosh
            watson_ra/expositor7 blaikie/expositor8 blaikie/expositor2sam farrar/expositor1kings farrar/expositor2kings bennett/expositor10
            adeney/expositoreznehes watson_ra/expositorjob maclaren/expositorpsalms1 maclaren/expositorpsalms2 maclaren/expositorpsalms3
            horton/expositorprov cox_s/expositoreccl adeney/expositorsonglament smith_ga/expositorisa1 smith_ga/expositorisa2 ball/expositorjer1
            bennett/expositorjer2 skinner/expositorezek farrar/expositordan smith_ga/expositorprophets1 gibson/expositormatt chadwick/mark
            burton/expositorluke dods/expositorjohn1 dods/expositorjohn2 stokes/expositoracts1 stokes/expositoracts2 moule/expositorromans
            dods/expositor1cor denney/expositor2cor findlay/expositorgal findlay/expositoreph rainy/expositorphil maclaren/expositorcolphm
            denney/expositorthess plummer/expositorpastoral edwards_tc/expositorheb plummer/expositorjamesjude lumby/expositorpeter
            alexander_w/expositorjohnepistles milligan/expositorrev""".split(),
        "order": 24, "name": "The Expositor's Bible", "short": "Expositor's", "author": "Various authors, edited by W. Robertson Nicoll",
        "title": "The Expositor's Bible", "year": "1887-1905",
        "description": "The Expositor's Bible: a series of expositions of the books of the Bible by various scholars.",
    },
})

# chosen by the owner 2026-12-29. Volumes 1 to 3 only: scripts/ccel_trim.py cuts the later volumes, which are still in copyright.
WORKS["word-pictures"] = one(25, "robertson_at/word", "A. T. Robertson: Word Pictures (volumes 1 to 4)", "Word Pictures",
                             "A. T. Robertson", "Word Pictures in the New Testament, volumes 1 to 4", "1930-1931",
                             "A. T. Robertson's notes on the Greek words of Matthew, Mark, Luke, Acts and the letters of Paul (1930-1931).")


# Volumes without <scripCom>: where the passage is printed instead.
HEADING_MARKS = {"bennett/expositor10"}  # the scripRef in a division's own heading
SERMON_MARKS = {"maclaren/iicor_tim"}  # "...'—2 COR. iv. 18." after the text quoted at the head of each sermon
PRINTED = re.compile(r"\u2014\s*(?:([123])\s*)?([A-Z][A-Za-z]+)\.?,?\s*([ivxlc]+)\.\s*(\d+)(?:\s*[-\u2013,]\s*(\d+))?", re.I)
PRINTED_BOOKS = {"cor": "Cor", "gal": "Gal", "phil": "Phil", "col": "Col", "thess": "Thess", "tim": "Tim"}


def printed_ref(div):
    """The osisRef printed after the text that opens a sermon, or None."""
    for p in list(div.iter("p"))[:4]:
        m = PRINTED.search(" ".join("".join(p.itertext()).split()))
        if m and m[2].lower() in PRINTED_BOOKS:
            n, c, last = 0, 0, 0
            for ch in reversed(m[3].lower()):
                n = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[ch]
                c, last = (c - n, last) if n < last else (c + n, n)
            book = (m[1] or "") + PRINTED_BOOKS[m[2].lower()]
            end = f"-{book}.{c}.{m[5]}" if m[5] else ""
            return f"{book}.{c}.{m[4]}{end}"
    return None


class Walk:
    def __init__(self, link_tally, counts, verse_numbers, end_marks=False, harmony=False):
        self.harmony = harmony
        self.ctx = ccel.Ctx(ccel.linker(counts, link_tally))
        self.counts, self.verse_numbers, self.end_marks = counts, verse_numbers, end_marks
        self.level, self.mark_level, self.intro_heads, self.heading = 0, 0, True, False
        self.books, self.group, self.entries = {}, [], []
        self.fresh = False  # a verse mark has been read and no text has followed it yet
        self.intro, self.intro_title, self.title, self.last = [], "", "", None
        self.dropped, self.unplaced, self.verse, self.book = [], 0, 0, ""
        self.section, self.parallels, self.marked = [], [], set()  # a harmony's section and the passages it sets side by side
        self.work = ""

    # ---- marks --------------------------------------------------------------------------------------------------
    def ref(self, osis):
        """(book, chapter, first verse or 0, last verse) of an osisRef the verse table knows, else None."""
        parts = re.sub(r"Bible(?:\.\w+)?:", "", osis.strip()).split()
        if not parts:
            return None
        a, _, b = parts[0].partition("-")
        a, b = a.split("."), b.split(".")
        if len(a) not in (2, 3) or not all(x.isdigit() for x in a[1:]) or (a[0], int(a[1])) not in self.counts:
            return None
        top = self.counts[(a[0], int(a[1]))]
        v = int(a[2]) if len(a) == 3 else 0
        if v > top:
            v = 0
        ve = int(b[2]) if v and len(b) == 3 and b[:2] == a[:2] and b[2].isdigit() and v < int(b[2]) <= top else v
        return a[0], int(a[1]), v, ve

    def mark(self, el):
        r = self.ref(el.attrib.get("osisRef", ""))
        if not r:
            book = el.attrib.get("passage", "")
            if self.verse_numbers and (book, 1) in self.counts:  # Wesley marks the start of each book by its name alone
                self.book, self.entries, self.verse = book, [], 0
                self.group = [(book, 1, 0, 0)] if (book, 2) not in self.counts else []
            else:
                self.unplaced += 1
            return
        self.mark_level = self.level
        if self.fresh and self.group and r[0] not in {g[0] for g in self.group}:
            self.group.append(r)
        elif self.fresh and self.end_marks and self.group[-1][:2] == r[:2] and r[2] and self.group[-1][2]:
            # marks in a row at the end of a paragraph: the next comment is on all those verses
            self.group[-1] = (r[0], r[1], self.group[-1][2], max(r[3], self.group[-1][3]))
        else:
            self.group = [r]
        self.fresh, self.entries, self.verse = True, [], r[2]

    # ---- entries ------------------------------------------------------------------------------------------------
    def chapter(self, book, c):
        return self.books.setdefault(book, {}).setdefault(c, [])

    def flush_intro(self, book, c):
        if not self.intro:
            return
        title = self.intro_title or "Introduction"
        e = {"kind": "intro", "title": title, "paras": self.intro} if c == 1 else {"title": title, "paras": self.intro}
        # Calvin prints his translation of a passage before the comments on it, captioned with its verses
        cap = next((m for p in self.intro for m in [re.match(r"\{(\w+)\.(\d+)\.(\d+)-(\d+)\|[^}]*\}", p)] if m), None)
        if cap and (cap.group(1), int(cap.group(2))) == (book, c):
            e = {"vs": int(cap.group(3)), "ve": int(cap.group(4)), "title": title, "paras": self.intro}
        self.chapter(book, c).append(e)
        self.intro, self.intro_heads = [], True

    def open_entries(self, first):
        self.entries = []
        m = RANGE.match(first.replace("*", ""))
        for book, c, v, ve in self.group:
            if v and m and int(m.group(1)) == v and v < int(m.group(2)) <= self.counts[(book, c)]:
                ve = max(ve, int(m.group(2)))
            lead = []
            if v and self.intro and self.intro_heads:  # nothing but headings before this verse: they open its comment
                lead, self.intro, self.intro_heads = self.intro, [], True
            elif v:  # a chapter mark that holds only a line or two ("CHAPTER 1") opens the first comment
                es = self.books.get(book, {}).get(c, [])
                if es and "vs" not in es[-1] and "kind" not in es[-1] and sum(map(len, es[-1]["paras"])) < 80:
                    lead = es.pop()["paras"]
            self.flush_intro(book, c)
            e = {"vs": v, "ve": ve, "paras": list(lead)} if v else {"paras": []}
            self.chapter(book, c).append(e)
            self.entries.append(e)
            self.last = (book, c)

    def chapter_heading(self, text):
        """Wesley's chapters that have no mark (Proverbs 11 to 30 and a few others) open with their Roman numeral alone."""
        if not re.fullmatch(r"[IVXLC]+", text):
            return
        values = [{"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[ch] for ch in text]
        n = sum(-v if v < max(values[i + 1:], default=0) else v for i, v in enumerate(values))
        book, at = (self.group[0][0], self.group[0][1]) if self.group else (self.book, 0)
        if n == at + 1 and (book, n) in self.counts:
            self.group, self.entries, self.verse = [(book, n, 0, 0)], [], 0

    def end_section(self):
        """Calvin's harmonies explain parallel passages together but mark each comment with one book only. The whole
        section is therefore also shown at the parallel passages that have no comment of their own in it."""
        for book, c, v, ve in self.parallels:
            if book not in self.marked and (book, c) in self.counts and v <= self.counts[(book, c)]:
                e = {"vs": v, "ve": max(v, min(ve, self.counts[(book, c)])), "title": self.section_title, "paras": list(self.section)}
                self.chapter(book, c).append(e)
        self.section, self.parallels, self.marked = [], [], set()

    def add(self, paras, classed=False):
        if not paras:
            return
        for p in paras if self.harmony else ():
            refs = CAPTION.findall(p)
            if len(refs) > 1 and not CAPTION.sub("", p).strip(" \u2003;,"):
                self.end_section()
                self.section_title = self.title
                self.parallels = [(b, int(c), int(v), int(ve or v)) for b, c, v, ve in refs]
        if self.parallels:
            self.section.extend(paras)
        if self.verse_numbers:
            self.chapter_heading(paras[0])
        if not self.group:
            if not self.intro:
                self.intro_title, self.intro_heads = self.title, True
            self.intro_heads = self.intro_heads and self.heading
            self.intro.extend(paras)
            return
        if self.verse_numbers and not classed and not self.title.startswith("Introduction"):
            book, c, _, _ = self.group[0]
            m = re.match(r"(\d+)(?:\s*[,\-]\s*(\d+))*\s*[.,:]?\s", paras[0])
            if m and self.verse < int(m.group(1)) <= self.counts[(book, c)]:
                v = int(m.group(1))
                ve = int(m.group(2)) if m.group(2) and v < int(m.group(2)) <= self.counts[(book, c)] else v
                self.group, self.entries, self.verse = [(book, c, v, ve)], [], v
        book, c, v, _ = self.group[0]
        if not v and len(self.group) == 1 and re.match(r"Verse 1\.", paras[0]):  # Barnes marks verse 1 with the chapter only
            self.group, self.entries, self.verse = [(book, c, 1, 1)], [], 1
        if not self.entries:
            self.open_entries(paras[0])
        self.fresh = False
        self.marked.update(g[0] for g in self.group)
        for e in self.entries:
            e["paras"].extend(paras)

    # ---- the tree -----------------------------------------------------------------------------------------------
    def render(self, e):
        """The paragraphs of a block element. A table row is one paragraph, its cells apart by an em space."""
        if e.tag == "table":
            rows = []
            for tr in e.iter("tr"):
                cells, notes = [], []
                for td in tr:
                    for p in self.render(td):
                        (notes if re.match(r"\[[^\]]*\] ", p) else cells).append(p)
                if cells:
                    rows.append("\u2003".join(cells))
                rows.extend(notes)
            return rows
        return ccel.blocks(e, self.ctx)

    def walk(self, e):
        if e.tag == "scripCom":
            self.mark(e)
            return
        self.heading = False
        if DIV.fullmatch(e.tag):
            title = " ".join(e.attrib.get("title", "").split())
            if own_division(e):
                self.dropped.append(title)
                return
            self.level = int(e.tag[3])
            if not self.fresh and self.level <= self.mark_level:  # leaving the division that holds the last mark
                self.group, self.entries = [], []
            self.title = title
            m = self.verse_numbers and re.match(r"(?:Introduction to|Commentary on) Chapter ([IVXLC]+)$", title, re.I)
            if m and not self.group:  # Leviticus 1 has no mark: its division says which chapter it is
                self.chapter_heading(m.group(1))
        if DIV.fullmatch(e.tag):
            osis = None
            if self.work in HEADING_MARKS:
                head = next((c for c in e if re.fullmatch(r"h[1-6]", c.tag)), None)
                ref = head.find(".//scripRef") if head is not None else None
                osis = ref.get("osisRef") if ref is not None else None
            elif self.work in SERMON_MARKS and not any(DIV.fullmatch(c.tag) for c in e):
                osis = printed_ref(e)
            if osis:
                self.fresh = False
                self.mark(ET.Element("scripCom", osisRef=osis))
        if e.tag in ccel.SKIP and not (e.tag == "added" and ccel.restored(e)):
            return
        inside = list(e.iter("scripCom"))
        nested = any(ccel.is_block(c) or DIV.fullmatch(c.tag) for c in e)
        if DIV.fullmatch(e.tag) or e.tag == "ThML.body" or (nested and e.tag not in ("table", "ol", "ul")):
            # text and inline elements that sit between blocks make one paragraph together, not one each
            run = ET.Element("x")
            run.text = e.text
            for c in e:
                if ccel.is_block(c) or DIV.fullmatch(c.tag) or c.tag == "scripCom":
                    self.loose(run)
                    level = self.level
                    self.walk(c)
                    self.level = level
                    run = ET.Element("x")
                    run.text = c.tail
                else:
                    run.append(c)
            self.loose(run)
            return
        paras = self.render(e)
        self.heading = bool(re.fullmatch(r"h[1-6]", e.tag))
        if inside and not self._text_before(e):
            for m in inside:
                self.mark(m)
            inside = []
        self.add(paras, classed=e.attrib.get("class", "").startswith("List"))
        for m in inside:
            self.mark(m)

    def loose(self, run):
        """What sits between blocks: `run` holds the text and the inline elements in a row."""
        if "".join(run.itertext()).strip():
            self.heading = False
            self.add(self.render(run))

    @staticmethod
    def _text_before(e):
        """Whether any text comes before the first scripCom inside `e`."""
        def walk(x):
            if (x.text or "").strip():
                return True
            for c in x:
                if c.tag == "scripCom":
                    return False
                found = walk(c)
                if found is not None:
                    return found
                if (c.tail or "").strip():
                    return True
            return None
        return bool(walk(e))

    def finish_work(self):
        """What follows the last mark of a file (no later mark can claim it) stays with the last chapter."""
        self.end_section()
        if self.intro and self.last:
            book, c = self.last
            self.chapter(book, c).append({"kind": "appendix", "title": self.intro_title or "Appendix", "paras": self.intro})
            self.intro, self.intro_heads = [], True
        self.group, self.entries, self.fresh, self.title, self.last = [], [], False, "", None


def convert(spec_id, raws):
    """({book: {chapter: [entry]}}, tally) from the raw files of one commentary, in volume order."""
    import collections
    import sword
    from canon import ORDER
    spec, tally = WORKS[spec_id], collections.Counter()
    w = Walk(tally, sword.kjv_counts(), spec.get("verse_numbers", False), spec.get("end_marks", False), spec.get("parallels", False))
    for work, data in zip(spec["works"], raws):
        w.work = work
        w.walk(ccel.parse(data).find("ThML.body"))
        w.finish_work()
    out = {}
    for book in [b for b in ORDER if b in w.books]:
        out[book] = {}
        for c in sorted(w.books[book]):
            out[book][str(c)] = [{**{k: v for k, v in e.items() if k != "paras"}, "text": "\n\n".join(e["paras"])} for e in w.books[book][c]]
    missing = set(w.books) - set(out)
    if missing:
        raise ccel.CcelError(f"{spec_id}: marks for books the site lacks: {sorted(missing)}")
    return out, {"references": w.ctx.refs, "linked": tally["linked"], "left as text": tally["left as text"],
                 "marks not placed": w.unplaced, "divisions left out": dict(collections.Counter(w.dropped))}


def volumes(spec_id):
    """[{title, url, books}] for a work in several volumes, so that each volume's own CCEL page is linked."""
    out = []
    spec = WORKS[spec_id]
    for work in spec["works"]:
        WORKS["_one"] = {**spec, "works": [work]}
        data = ccel.raw(work)
        books = list(convert("_one", [data])[0])
        out.append({"title": ccel.head(ccel.parse(data))["title"], "url": ccel.work_url(work), "books": books})
    del WORKS["_one"]
    return out


def import_commentary(spec_id):
    spec = WORKS[spec_id]
    pins = [ccel.load_pin(work) for work in spec["works"]]
    for pin in pins:
        if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
            raise ccel.CcelError(f"{pin['work']}: tier {pin['tier']} without a recorded confirmation from CCEL (CCEL-00)")
    data, tally = convert(spec_id, (ccel.raw(work) for work in spec["works"]))
    d = ccel.CONTENT / "commentary" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": spec_id, "type": "commentary", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description")}}
    pin = pins[0]
    meta.update(ccel.credit_fields(pin, spec["author"], spec["title"], spec["year"]))
    if len(pins) > 1:  # many volumes: credit the author's page, not the first volume
        author = spec["works"][0].split("/")[0]
        url = f"{ccel.HOST}/ccel/{author}"
        meta.update(via_url=url, source_url=url, attribution=f"{spec['author']}, {spec['title']} ({spec['year']}). Text from the {ccel.VIA}, "
                    f"ccel.org/ccel/{author}. Public domain.")
    if len(pins) > 1:  # each volume's own page at CCEL, with the books it comments on, for the link in the pane
        meta["volumes"] = volumes(spec_id)
    meta.update(managed="ccel", file="commentary.generated.json.gz")
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (d / meta["file"]).write_bytes(gzip.compress(body, 9, mtime=0))
    entries = sum(len(es) for ch in data.values() for es in ch.values())
    print(f"  {spec_id}: {len(data)} books, {sum(len(c) for c in data.values())} chapters, {entries} entries, {len(body) / 1e6:.1f} MB; {tally}")
