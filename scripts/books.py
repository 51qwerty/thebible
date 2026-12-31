#!/usr/bin/env python3
"""Public-domain books about the Bible, listed in the Library under Books (docs/BOOKS.md).

    python3 scripts/books.py fetch     # download what is missing into sources/books/
    python3 scripts/books.py import    # write content/guide/book-<id>/ from the raw files

The list is config/books.json: for each book its raw file, the SHA-256 of that file (uncompressed) and where to cut it
into pages. Digital texts come from the GITenberg repositories at a fixed commit; the glossary is read from the World
English Bible file already in sources/open-bibles/. Every word of a book is kept, in order; only the digital edition's
own header, licence and credits, its page numbers and its pictures are left out (scripts/verify/books.py checks this).
Standard library only.
"""
import gzip
import hashlib
import html
import io
import json
import re
import sys
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
import limits  # noqa: E402

ROOT = extras.ROOT
LIST = ROOT / "config" / "books.json"
PART_SIZE = 150_000  # characters of text in one data file of a book


def books():
    return json.loads(LIST.read_text(encoding="utf-8"))["books"]


def raw_path(b):
    kind = b["file"].rsplit(".", 1)[1]  # a zip file is stored as it is, everything else compressed
    return ROOT / "sources" / (b.get("path") or f"books/{b['id']}.{kind}" + ("" if kind == "zip" else ".gz"))


def url(b):
    return f"https://raw.githubusercontent.com/GITenberg/{b['repo']}/{b['commit']}/{b['file']}"


def volumes(b):
    """The raw files of a book: itself, or one for each volume listed under "volumes"."""
    if not b.get("volumes"):
        return [b]
    base = {k: v for k, v in b.items() if k not in ("volumes", "origin", "source_url")}
    return [{**base, **v, "id": f"{b['id']}-{n}"} for n, v in enumerate(b["volumes"], 1)]


def raw_bytes(b):
    """The book's raw file, checked against its pin."""
    f = raw_path(b)
    data = f.read_bytes()
    if f.suffix == ".gz":
        data = limits.inflate(data, f.name, wbits=31)
    if b.get("sha256") and hashlib.sha256(data).hexdigest() != b["sha256"]:
        sys.exit(f"{f.relative_to(ROOT)} differs from the SHA-256 in config/books.json")
    return data


def read(b):
    """The book's raw file as text."""
    return decode(raw_bytes(b))


def decode(data):
    declared = re.search(rb"charset=[\"']?([\w-]+)", data[:4000]) or re.search(rb"Character set encoding: ([\w-]+)", data[:20000])
    name = declared.group(1).decode().lower() if declared else "utf-8"
    if name in ("iso-8859-1", "us-ascii", "ascii", "latin-1", "latin1"):
        name = "cp1252"
    try:
        return data.decode("utf-8-sig" if name == "utf-8" else name)
    except (UnicodeDecodeError, LookupError):
        return data.decode("cp1252")


def fetch():
    for b in (v for book in books() for v in volumes(book)):
        f = raw_path(b)
        if f.exists():
            continue
        if not b.get("repo") and not b.get("url"):
            sys.exit(f"{f.relative_to(ROOT)} is missing: run python3 scripts/sources.py sync")
        address = b.get("url") or url(b)
        request = urllib.request.Request(address, headers={"User-Agent": "static-bible-site/1.0"})
        with urllib.request.urlopen(request, timeout=600) as r:
            data = r.read(limits.LIMIT + 1)
        if len(data) > limits.LIMIT or hashlib.sha256(data).hexdigest() != b["sha256"]:
            sys.exit(f"{address}: too large, or not the pinned file")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(gzip.compress(data, 9, mtime=0) if f.suffix == ".gz" else data)
        print("  fetched", f.relative_to(ROOT))


# ---- the book without the digital edition's own header and licence ---------------------------------------------------
def body(text, b):
    """The part of the raw file between the digital edition's header and its licence."""
    if b["file"].endswith(".xhtml"):  # one file of a Standard Ebooks book: its body, without the links back to a note
        return re.search(r"(?s)<body[^>]*>(.*)</body>", text)[1].replace("\u21a9", "")
    if b["file"].endswith(".txt"):
        start = re.search(r"\*\*\* ?START OF TH[^\n]*\n(?:[^\n]*\*\*\*[ \t]*\r?\n)?|\*END\*THE SMALL PRINT[^\n]*\n", text)
        end = re.search(r"\n[ \t]*(?:\*\*\* ?END OF TH|End of (?:the )?(?:Project )?Gutenberg)", text)
        return text[start.end():end.start() if end else len(text)]
    start = re.search(r"\*\*\* ?START OF TH[^<]*", text)
    # the marker's own element closes right after it; in older files more of the header comes first
    after = (re.compile(r"</(?:pre|p|div|span)>", re.I).match(text, start.end())
             or re.compile(r"</pre>|</p>", re.I).search(text, start.end()))
    end = re.compile(r"\*\*\* ?END OF TH|End of (?:the )?(?:Project )?Gutenberg|id=\"pgfooter\"").search(text, after.end())
    cut = len(text)
    if end:  # back to the start of the element that holds the closing words
        cut = max(text.rfind(tag, after.end(), end.start()) for tag in ("<pre", "<p", "<div"))
        cut = end.start() if cut < 0 else cut
    return text[after.end():cut]


# ---- HTML ------------------------------------------------------------------------------------------------------------
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
BREAKS = {"p", "div", "li", "blockquote", "center", "hr", "ul", "ol", "dl", "dt", "dd", "body", "html"}


SUPERSCRIPT = str.maketrans("0123456789abcdefghijklmnoprstuvwxyz", "⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ")


class Page(HTMLParser):
    """[kind, text] blocks of a page of HTML: h<n>, p, q, pre, and ["table", [[cell, ...], ...]]."""

    def __init__(self, sup=False, cell_lines=False, leave_out_classes=(), cell_paragraphs=False, br_lines=False):
        super().__init__(convert_charrefs=True)
        self.br_lines = br_lines  # config/books.json: a <br> ends a printed line (verse, index), outside tables
        self.centred = False  # in a centred title or caption, whose wrapped lines stay together
        self.cell_paragraphs = cell_paragraphs  # a paragraph inside a table cell starts a new line of the cell
        self.sup, self.cell_lines, self.raised = sup, cell_lines, 0  # config/books.json options of the same names
        self.left_out = set(leave_out_classes)  # the digital edition's own links, marked by class
        self.out, self.text, self.kind, self.quote, self.skip, self.pre = [], [], "p", 0, [], 0
        self.table, self.row, self.depth = None, None, 0

    def flush(self):
        raw = "".join(self.text)
        self.text = []
        if self.table is not None:
            return
        if self.kind == "pre":
            value = raw.strip("\n")
        elif self.cell_lines:  # the printed lines are kept
            value = "\n".join(" ".join(x.split()) for x in raw.split("\x00")).strip("\n")
        else:
            value = " ".join(raw.split())
        if value.strip():
            self.out.append(["q" if self.quote and self.kind == "p" else self.kind, value])

    def cell(self):
        raw = "".join(self.text)
        if self.cell_lines:  # parallel columns: the printed lines, and the gaps that set them level, are kept
            value = "\n".join(" ".join(x.split()) for x in raw.split("\x00")).rstrip("\n")
            value = value if value.strip() else ""
            if self.cell_paragraphs:
                value = value.strip("\n")
        else:
            value = " ".join(raw.split())
        self.text = []
        if value or self.row:
            if self.row is None:
                self.row = []
            self.row.append(value)

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if self.skip or tag in ("script", "style") or self.left_out & set(classes) or any(re.fullmatch(r"pagenum\d*", c) for c in classes):
            if tag not in ("br", "img", "hr", "meta", "link", "input"):
                self.skip.append(tag)
            return
        if tag == "sup" and self.sup:
            self.raised += 1
        elif tag == "br" and self.br_lines and self.table is None and not self.pre and self.kind == "p" and not self.centred:
            self.flush()
        elif tag == "br":
            self.text.append("\n" if self.pre else "\x00" if self.cell_lines else " ")
        elif self.table is not None:
            if tag == "table":
                self.depth += 1
            elif tag in ("tr", "td", "th"):
                if "".join(self.text).strip():
                    self.cell()
                if tag == "tr":
                    self.end_row()
                self.text = []
            elif tag in BREAKS or tag in HEADINGS:
                self.text.append("\x00" if self.cell_paragraphs and self.cell_lines and tag == "p" else " ")
        elif tag == "table":
            self.flush()
            self.table, self.row = [], None
        elif tag in HEADINGS:
            self.flush()
            self.kind = tag
        elif tag == "pre":
            self.flush()
            self.kind, self.pre = "pre", self.pre + 1
        elif tag in BREAKS:
            self.flush()
            if tag == "p":
                self.centred = bool({"center", "figcenter"} & set(classes))
            if tag == "blockquote":
                self.quote += 1

    def end_row(self):
        if self.row:
            self.table.append(self.row)
        self.row = None

    def handle_endtag(self, tag):
        if self.skip:
            if tag in self.skip:
                while self.skip.pop() != tag:
                    pass
            return
        if tag == "sup" and self.sup:
            self.raised = max(0, self.raised - 1)
        elif self.table is not None:
            if tag in ("td", "th"):
                self.cell()
            elif tag == "tr":
                self.end_row()
            elif tag == "table" and self.depth:
                self.depth -= 1
            elif tag == "table":
                if "".join(self.text).strip():
                    self.cell()
                self.end_row()
                rows, self.table = self.table, None
                if rows:
                    self.out.append(["table", rows])
            return
        if tag in HEADINGS or tag == "pre":
            self.flush()
            self.kind = "p"
            if tag == "pre":
                self.pre = max(0, self.pre - 1)
        elif tag in BREAKS:
            self.flush()
            if tag == "blockquote":
                self.quote = max(0, self.quote - 1)

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data.translate(SUPERSCRIPT) if self.raised else data)


def tei(text):
    """Project Gutenberg files made from TEI (config "tei"): their page numbers and the note on the made-up cover are not
    the book's, and a footnote's number is set in a styled span, not in <sup>."""
    text = re.sub(r'<span\s+class=\s*"tei\s+tei-pb"[^>]*>[^<]*</span>', "", text)
    text = re.sub(r"<p\b[^>]*>\s*\[Transcriber's\s+Note:\s+The\s+above\s+cover\s+image[^<]*</p>", "", text)
    return re.sub(r'<span\s+class=\s*"tei\s+tei-noteref"><span\s[^>]*>([^<]*)</span></span>', r"<sup>\1</sup>", text)


def margin_notes(part, name):
    """Each <span class=name> inside a paragraph is moved to a small heading in front of that paragraph."""
    note = re.compile(rf'(?s)<span class="{name}">(.*?)</span>')

    def move(m):
        return "".join(f"<h6>{x}</h6>" for x in note.findall(m[0])) + note.sub("", m[0])
    return re.sub(r"(?s)<p\b[^>]*>.*?</p>", move, part)


def html_blocks(text, b):
    page = Page(b.get("sup", False), b.get("cell_lines", False), b.get("leave_out_classes", ()),
                b.get("cell_paragraphs", False), b.get("br_lines", False))
    part = body(text, b)
    if b.get("tei"):
        part = tei(part)
    if b.get("sup_anchor"):  # a footnote's number is a link set as superscript by the style sheet, not by <sup>
        part = re.sub(r'(<a\b[^<>]*?class="anchor(?: pginternal)?"[^<>]*>)\s*(\d+)\s*</a>', r"\1<sup>\2</sup></a>", part)
    if b.get("pageno"):  # printed page numbers, marked in a way of their own
        part = re.sub(r"<span class='pageno'[^>]*>[^<]*</span>", "", part)
    if b.get("braces"):  # printed page numbers written as {99}
        part = re.sub(r"\{(?:\d+|[ivxl]+)\}", "", part)
    if b.get("sup_class"):  # a footnote's number is a link set as superscript by the style sheet, marked by this class
        part = re.sub(rf'(<a\b[^<>]*?class="{b["sup_class"]}"[^<>]*>)\s*([^<]*?)\s*</a>', r"\1<sup>\2</sup></a>", part)
        page.sup = True
    if b.get("head_class"):  # headings set as paragraphs of this class
        part = re.sub(rf'(?s)<p class="{b["head_class"]}">(.*?)</p>', r"<h2>\1</h2>", part)
    if b.get("margin_notes"):  # notes printed in the margin stand before their paragraph, not inside its sentences
        part = margin_notes(part, b["margin_notes"])
    page.feed(part)
    page.close()
    page.flush()
    return page.out


# ---- plain text ------------------------------------------------------------------------------------------------------
def text_blocks(text, b):
    """Paragraphs are separated by blank lines; an indented run of lines keeps its lines. A line matching the book's
    "heading" pattern starts a page."""
    heading = re.compile(b["heading"])
    out = []
    for para in re.split(r"\n[ \t]*\n", body(text, b).replace("\r", "")):
        para = re.sub(r"\{(?:\d+|[ivxl]+)\}", "", para).strip("\n")  # printed page numbers
        lines = para.split("\n")
        if not para.strip():
            continue
        plain = re.sub(r"_([^_]+)_", r"\1", para)  # _words_ are the transcriber's mark for italics
        if b.get("italic_marks"):  # italics that run over several paragraphs leave a lone mark at each end
            plain = plain.replace("_", "")
        joined = " ".join(plain.split())
        if b.get("no_spaces"):  # Japanese: a line break inside a sentence is not a space, and U+3000 is a character
            joined = re.sub(r"(?<=[^\x00-\x7f])\n(?=[^\x00-\x7f])", "", plain)
            joined = re.sub(r"[ \t\n]+", " ", joined).strip(" ")
        note = re.fullmatch(r"\[Sidenote: (.*)\]", joined)
        if note:
            out.append(["h4", note[1]])
        elif heading.fullmatch(joined) and len(lines) < 3:
            out.append(["h2", joined])
        elif all(line.startswith("  ") for line in lines):
            out.append(["pre", plain])
        elif len(joined) < 90 and joined.isupper():
            out.append(["h3", joined])
        else:
            out.append(["p", joined])
    return out


# ---- Wikisource wikitext --------------------------------------------------------------------------------------------
def wikitext_blocks(text, b):
    """A Wikisource page of running text: "=== 1 ===" headings and paragraphs. Left out: the navigation header and the
    table of section links at the top, the links to the Latin text, and the license notice. Markup it does not know
    stops it."""
    start = re.search(r"(?m)^=+ *\d", text)
    body_ = text[start.start():]
    body_ = re.sub(r"(?s)\{\{(?:PD|Pd|translation license|Translation license).*?\}\}\s*(\}\})?", "", body_)
    body_ = re.sub(r"''\(?\[\[:la:[^\]]*\]\]\)?''\)?", "", body_)  # the link to the Latin, after a section
    body_ = re.sub(r"(?m)^\[\[(?:Category|[a-z]{2}):[^\]]*\]\][ \t]*$", "", body_)  # the same page in other languages
    body_ = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", body_).replace("'''", "").replace("''", "")
    out = []
    for para in re.split(r"(?m)\n[ \t]*\n|^(=+[^=\n]+=+)[ \t]*$", body_):
        para = " ".join((para or "").split())
        head = re.fullmatch(r"=+ *(.*?) *=+", para)
        if head:
            out.append(["h4", head[1]])
        elif para:
            if re.search(r"\{\{|\}\}|\[\[|<|\{\|", para):
                raise ValueError(f"{b['id']}: unknown markup: {para[:200]!r}")
            out.append(["p", para])
    return [["h2", b["label"]], *out]


# ---- Open Bible Stories ----------------------------------------------------------------------------------------------
def markdown_blocks(text):
    """The Markdown of Open Bible Stories: headings, paragraphs and list items. Pictures are left out; a link keeps its
    printed words, and the marks for bold and italics, and stray <font> tags, are dropped."""
    # pictures; the Chinese edition has one whose "[" is missing and one whose "!" is
    picture = r"!?\[[^\[\]\n]*\]\(https://cdn\.door43\.org/[^)]*\)|!(?:\[[^\]]*\]|\w+\])\([^)]*\)"
    text = re.sub(picture + r"|</?font\b[^>]*>", "", text.replace("\r", ""))
    text = re.sub(r"\[([^\[\]]*)\]\([^()\s]*\)", r"\1", text)
    text = re.sub(r"\*+|__|(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", "", text)
    out, para = [], []

    def flush():
        value = " ".join(" ".join(para).split())
        para.clear()
        if value:
            out.append(["p", value])
    for line in (x.strip() for x in text.split("\n")):
        head = re.fullmatch(r"(#+)\s*(.*?)(?:\s+#+)?", line)
        if head:
            flush()
            if head[2]:
                out.append(["h2" if len(head[1]) == 1 else "h3", head[2]])
        else:
            if not line or re.match(r"[-+] ", line):
                flush()
            if line:
                para.append(line)
    flush()
    return out


def obs_pages(b):
    """A page for each of the 50 stories, with the edition's own front and back matter around them, from the zip file
    of its repository."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes(b))) as z:
        names = {n.split("/", 1)[1]: n for n in z.namelist() if "/" in n}

        def blocks(name):
            return markdown_blocks(limits.member(z, names[name]).decode("utf-8-sig")) if name in names else []
        stories = [f"content/{n:02d}.md" for n in range(1, 51)]
        order = ["content/front/title.md", "content/front/intro.md", *stories, "content/back/intro.md"]
        out = []
        for name in order:
            chunk = blocks(name)
            if name in stories and not (chunk and chunk[0][0] == "h2"):
                sys.exit(f"{b['id']}: {name} is missing or has no heading")
            if not chunk:
                continue
            title = chunk[0][1] if name in stories else {"content/front/title.md": "Title page", "content/front/intro.md": "Introduction",
                                                       "content/back/intro.md": "Afterword"}[name]
            out.append({"title": title[:120], "words": [],
                        "blocks": [["h", v] if k in HEADINGS else [k, v] for k, v in chunk]})
    return out


# ---- the glossary of the World English Bible -------------------------------------------------------------------------
def glossary(text, b):
    """[(term, [paragraphs])] from the GLO book of a USFX file, and the paragraphs before the first term."""
    part = re.search(r'<book id="GLO">.*?</book>', text, re.S)[0]
    intro, terms = [], []
    for attrs, inner in re.findall(r"<p( [^>]*)?>(.*?)</p>", part, re.S):
        value = " ".join(html.unescape(re.sub(r"<[^>]+>", "", inner)).split())
        term = re.search(r"<k>(.*?)</k>", inner, re.S)
        if term:
            terms.append((" ".join(html.unescape(re.sub(r"<[^>]+>", "", term[1])).split()), []))
            rest = " ".join(html.unescape(re.sub(r"<[^>]+>", "", inner.replace(term[0], ""))).split())
            if rest:
                terms[-1][1].append(rest)
        elif value and 'sfm="mt"' not in (attrs or ""):
            (terms[-1][1] if terms else intro).append(value)
    return intro, terms


def glossary_pages(text, b):
    intro, terms = glossary(text, b)
    letters = {}
    for term, paras in terms:
        letters.setdefault(term[0].upper(), []).append((term, paras))
    pages = [{"title": "About this glossary", "words": [], "blocks": [["p", p] for p in intro]}]
    for letter in sorted(letters):
        blocks = []
        for term, paras in letters[letter]:
            blocks += [["h", term]] + [["p", p] for p in paras]
        pages.append({"title": f"{letter}: {letters[letter][0][0]} to {letters[letter][-1][0]}",
                      "words": [t.lower() for t, _ in letters[letter]], "blocks": blocks})
    return pages


# ---- pages -----------------------------------------------------------------------------------------------------------
ROMAN = re.compile(r"[IVXL]+[.,\-:]*([IVXL]+[.,]*)?")
SMALL = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


def titled(s):
    """A heading printed in capitals, for the contents list."""
    if s != s.upper():
        return s
    words = s.split()
    return " ".join(w if ROMAN.fullmatch(w) else
                    w.lower() if i and w.lower() in SMALL and words[i - 1][-1] not in ".:-" else
                    "-".join(x[:1] + x[1:].lower() for x in w.split("-")) for i, w in enumerate(words))


NUMBER_ONLY = re.compile(r"(chapter|part|lecture|lesson|book)?\s*[IVXL\d]+\.?", re.I)


def pages_of(blocks, b):
    """Cut at the headings of the book's split levels. Headings with nothing between them stay together."""
    split = set(b.get("split", ["h2"]))
    pages, current = [], []
    for block in blocks:
        if block[0] in split and any(x[0] not in HEADINGS for x in current):
            pages.append(current)
            current = []
        current.append(block)
    if current:
        pages.append(current)
    if b.get("page_chars"):  # a long stretch without headings is cut between two paragraphs, so a page still opens quickly
        cut = []
        for chunk in pages:
            piece, size = [], 0
            for block in chunk:
                length = len(json.dumps(block[1], ensure_ascii=False))
                if piece and size + length > b["page_chars"] and any(x[0] not in HEADINGS for x in piece):
                    cut.append(piece)
                    piece, size = [], 0
                piece.append(block)
                size += length
            cut.append(piece)
        pages = cut
    out = []
    for chunk in pages:
        heads = []
        for kind, value in chunk:
            if kind not in HEADINGS:
                break
            heads.append(value)
        skip = b.get("running_head")  # a heading that every chapter repeats says nothing in the contents list
        # a page cut by "page_chars" has no heading of its own: it carries on the one before
        title = next((h for h in heads if h != skip), out[-1]["title"] if out and b.get("page_chars") else "Title page")
        if skip and title.isdigit():
            title = f"Book {title}"
        if NUMBER_ONLY.fullmatch(title) and len(chunk) > 1:  # "CHAPTER I." and its subject on the next line
            subject = heads[1] if len(heads) > 1 else chunk[len(heads)][1]
            if isinstance(subject, str) and len(subject) < 90 and not subject.isdigit():
                title = f"{title.rstrip('.')}. {subject.lstrip('>')}"
        title = titled(" ".join(title.split()).rstrip(" .:"))
        out.append({"title": title[:120], "words": [],
                    "blocks": [["h", v] if k in HEADINGS else [k, v] for k, v in chunk]})
    return out


def tcp_blocks(text):
    """A Text Creation Partnership TEI file (CC0): its paragraphs and headings as keyed, old spelling and all. A letter the
    keyboarder could not read stays as the file's own mark, the long s is written s, and a margin note follows its
    paragraph as "[n] text"."""
    import xml.etree.ElementTree as ET
    import calvin
    if "publicdomain/zero/1.0" not in text or "<!DOCTYPE" in text:
        sys.exit("TCP file with no CC0 statement, or with a document type declaration")
    out, count = [], [0]

    def paragraph(e, kind):
        inner = []  # notes, numbered in the order met

        def take(x):
            for child in x:
                if calvin.tag(child) == "note":
                    count[0] += 1
                    inner.append((count[0], child))
                    mark = f"[{count[0]}]"
                    child.tail = mark + (child.tail or "")
                else:
                    take(child)
        take(e)
        said = calvin.tidy(calvin.inline(e, [], False))
        for part in said.split("\n\n"):
            if part:
                out.append([kind, part])
        for n, note in inner:
            note.tag, note.tail = "seg", None
            said = calvin.tidy(calvin.inline(note, [], False)).replace("\n\n", " ")
            out.append(["p", f"[{n}] {said}"])

    def walk(e, depth):
        for x in e:
            name = calvin.tag(x)
            if name == "div":
                walk(x, depth + 1 if x.get("type") == "answer" else 2)
            elif name == "head":
                paragraph(x, f"h{depth}")
            elif name in ("front", "body", "back", "group", "text"):
                walk(x, depth)
            elif name != "pb":
                paragraph(x, "p")

    walk(next(e for e in ET.fromstring(text.encode("utf-8")) if calvin.tag(e) == "text"), 2)
    return out


def convert(b):
    """The book as pages: [{"title", "words", "blocks"}]. Each volume starts its own pages."""
    if b.get("volumes"):
        out = []
        for v in volumes(b):
            label = f"{v['label']}: " if v.get("label") else ""
            out += [{**p, "title": p["title"] if p["title"] == v.get("label") else f"{label}{p['title']}"[:120]}
                    for p in convert(v)]
        return out
    if b["format"] == "obs":
        return obs_pages(b)
    text = read(b)
    if b["format"] == "glossary":
        return glossary_pages(text, b)
    if b["format"] == "tcp":
        return pages_of(tcp_blocks(text), b)
    blocks = {"txt": text_blocks, "wikitext": wikitext_blocks}.get(b["format"], html_blocks)(text, b)
    # the transcribers' own credit lines and notes added to the book are not part of it
    blocks = [x for x in blocks if not (x[0] != "table" and re.match(r"(E-text prepared|Produced by|Transcribed by|This eBook was produced)\b", x[1]))]
    for first, stop in b.get("leave_out", []):
        said = [" ".join(x[1].split()) if isinstance(x[1], str) else None for x in blocks]  # printed lines count as spaces
        i = said.index(first)
        j = said.index(stop, i + 1) if stop else len(blocks)
        del blocks[i:j]
    if b.get("ends_with"):  # the last paragraph of the book, where the printing goes on with advertisements
        del blocks[max(i for i, x in enumerate(blocks) if x[1] == b["ends_with"]) + 1:]
    for x in blocks:  # headings that start a page although set smaller than the others (config "starts")
        if x[1] in b.get("starts", ()):
            x[0] = "h2"
    pages = pages_of(blocks, b)
    if b.get("front_until"):  # the title pages, contents and lists before this page stand together as one
        n = next(i for i, p in enumerate(pages)
                 if p["title"] == b["front_until"] or ["h", b["front_until"]] in p["blocks"])
        front = [x for p in pages[:n] for x in p["blocks"]]
        pages[:n] = [{"title": "Title page and contents", "words": [], "blocks": front}]
    for p in pages:  # contents-list titles that the capitals of a heading do not give rightly (config "titles")
        p["title"] = b.get("titles", {}).get(p["title"], p["title"])
    return pages


def guide_of(b, pages):
    part, size, out, seen = 0, 0, [], {}
    for n, p in enumerate(pages):
        length = len(json.dumps(p["blocks"], ensure_ascii=False))
        if size and size + length > PART_SIZE:
            part, size = part + 1, 0
        size += length
        title = p["title"]
        seen[title] = seen.get(title, 0) + 1
        if seen[title] > 1:
            title = f"{title} ({seen[title]})"
        out.append({"id": f"{n:03d}", "title": title, "group": "Contents", "part": f"p{part:02d}",
                    **({"words": p["words"]} if p["words"] else {}), "blocks": p["blocks"]})
    return {"notice": b["notice"], "pages": out}


# a confession or other short work listed under Creeds and Reading has "book": false in config/books.json
def meta(b, order):
    origin = ("The World English Bible, eBible.org; file from seven1m/open-bibles." if b["format"] == "glossary" else
              b["origin"] if b.get("origin") else
              f"Digital copy: GITenberg, {b['repo']}, at commit {b['commit'][:12]}.")
    return {"id": f"book-{b['id']}", "type": "guide", "lang": b.get("lang", "en"), "file": "guide.json", "book": True,
            "name": f"{b['title']} ({b['year']})" if b.get("year") else b["title"], "short": b["short"], "order": order,
            "year": b.get("year"), "category": b["category"], "license": b.get("license", "Public domain"),
            **({"license_url": b["license_url"], "share_alike": True} if b.get("license_url") else {}),
            "description": f"{b['author']}, {b['title']}.", "attribution": f"{b['author']}. {origin}",
            "source_url": b.get("source_url") or f"https://github.com/GITenberg/{b['repo']}/tree/{b['commit']}",
            **({"commit": b["commit"]} if b.get("commit") else {}), **({"caveat": b["warning"]} if b.get("warning") else {}),
            **({"book": None, "category": None, "order": b.get("order", order)} if b.get("book") is False else {})}


def build():
    for order, b in enumerate(books(), 10):
        pages = convert(b)
        m = {k: v for k, v in meta(b, order).items() if v is not None}
        extras.write("guide", m["id"], {"meta.json": m, "guide.json": guide_of(b, pages)})
        print(f"  {m['id']}: {len(pages)} pages")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
