"""The typed text of the grammar books, laid into the pages that scripts/grammar_books.py makes (docs/GRAMMAR_BOOKS.md).

sources/grammar-typed/<book>/pNNN.txt holds what was typed from image NNN of the scan: the running head on the first line,
one line per printed line, "¶ " where a paragraph starts and "---" before the footnotes. Nothing is respelled here.
Running heads and printer's signature marks are left out, words broken at a line's end are joined, and a link to each
page image stands where its page begins. A book with no folder there is left as page images.
"""
import re
from collections import Counter
from pathlib import Path

TYPED = Path(__file__).resolve().parent.parent / "sources" / "grammar-typed"
SIGNATURE = re.compile(r"(?:¶ )?(?:[A-Za-zτυ*] ?\d|\d{1,3}|[A-Z]{1,2}|\[\?\]\.? ?\d?)")
RAISED = str.maketrans("0123456789aoeth", "⁰¹²³⁴⁵⁶⁷⁸⁹ªºᵉᵗʰ")
CAVEAT = ("This text was typed from page images by software and has not been proofread, so it may contain errors, "
          "above all in Greek and Hebrew accents. [?] marks what could not be read. Each page number links to its image: check the image before quoting.")


def typed(b):
    return {int(p.stem[1:]): p.read_text(encoding="utf-8").split("\n") for p in sorted((TYPED / b["id"]).glob("p*.txt"))}


def split(lines):
    """(body lines, footnote lines) of one typed page."""
    lines = [ln.strip() for ln in lines]
    lines = lines[1:]  # the running head
    cut = lines.index("---") if "---" in lines else len(lines)
    body, notes = [ln for ln in lines[:cut] if ln], [ln for ln in lines[cut:] if ln and ln != "---"]
    last = notes or body
    if len(body) + len(notes) > 1 and last and SIGNATURE.fullmatch(last[-1]):
        last.pop()
    return body, notes


def capitals(line):
    text = line.removeprefix("¶ ")
    return (not any(c.islower() for c in text)) and sum(c.isupper() and c.isascii() for c in text) >= 4


class Book:
    def __init__(self, pages):
        self.blocks = []
        self.open = None    # the segments of the paragraph the next line may carry on
        self.notes = []     # footnotes waiting for that paragraph to end
        self.mark = None    # the link of a page whose first words are not yet placed
        self.vocabulary = Counter()
        for lines in pages.values():
            for ln in lines:
                self.vocabulary.update(w.lower() for w in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", ln))

    def join(self, text, line):
        """line carried on from text, a word broken by the line's end put together again."""
        found = re.search(r"([^\W\d_]+)-$", text)
        if not found or not line[:1].isalpha():
            return text + " " + line
        a, c = found.group(1), re.match(r"[^\W\d_]+", line).group()
        keep = c[0].isupper() or self.vocabulary[f"{a}-{c}".lower()] > self.vocabulary[f"{a}{c}".lower()]
        return (text if keep else text[:-1]) + line

    def close(self):
        self.open = None
        self.blocks += self.notes
        self.notes = []

    def add(self, block):
        self.close()
        if self.mark:
            self.blocks.append(["sp", [self.mark]])
            self.mark = None
        self.blocks.append(block)

    def line(self, line):
        marked = line.startswith("¶ ")
        text = line.removeprefix("¶ ")
        heading = text.startswith("§ ") and marked or capitals(line) and (marked or self.open is None
                                                                          or self.open[-1].endswith((".", "’")))
        if heading:
            self.add(["h", text])
            return
        last = self.blocks[-1] if self.blocks else None
        if not marked and self.open is None and last and last[0] == "h" and last[1].startswith("§ ") and not last[1].endswith("."):
            last[1] = self.join(last[1], text)  # a section heading that runs to a second line
            return
        if self.open is None or marked:
            self.close()
            self.open = [self.mark, " " + text] if self.mark else [text]
            self.mark = None
            self.blocks.append(["sp", self.open])
        elif self.mark:  # the paragraph runs on from the page before: the link stands between the two pages' words
            rest = text
            if re.search(r"[^\W\d_]-$", self.open[-1]):  # keep a broken word whole, ahead of the link
                first, _, rest = text.partition(" ")
                self.open[-1] = self.join(self.open[-1], first)
            self.open += [" ", self.mark, (" " + rest) if rest else ""]
            self.mark = None
        else:
            self.open[-1] = self.join(self.open[-1], text)

    def page(self, mark, lines):
        self.mark = mark
        body, notes = split(lines)
        for ln in body:
            self.line(ln)
        on_page = []
        for ln in notes:
            text = ln.removeprefix("¶ ")
            carried = not ln.startswith(("¶ ", "^"))
            if carried and not on_page and (before := self.last_note()):
                before[1] = self.join(before[1], text)
            elif carried and on_page:
                on_page[-1][1] = self.join(on_page[-1][1], text)
            else:
                on_page.append(["p", text])
        if self.mark:  # a page with nothing on it but, at most, footnotes
            self.blocks.append(["sp", [self.mark]])
            self.mark = None
        if self.open is None:
            self.blocks += on_page
        else:
            self.notes += on_page

    def last_note(self):
        for block in [*reversed(self.notes), *reversed(self.blocks[-8:])]:
            if block[0] == "p":
                return block
        return None


def raised(blocks):
    def text(s):
        return re.sub(r"\^([0-9aoeth]+|æ)", lambda m: m.group(1).translate(RAISED), s)
    return [[kind, [text(s) if isinstance(s, str) else s for s in value] if kind == "sp" else text(value)]
            for kind, value in blocks]


def starts(b, block, waiting):
    """The id of the section this block begins, or None."""
    if b["id"] == "trench":
        found = block[0] == "h" and re.match(r"§ ([ivxlc]+)\.", block[1], re.I)
        if not found:
            return None
        values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
        digits = [values[c] for c in found.group(1).lower()]
        number = sum(-d if d < nxt else d for d, nxt in zip(digits, digits[1:] + [0]))
        ident = f"s{number:03d}"
    else:
        if block[0] != "sp":
            return None
        first = next((s.strip() for s in block[1] if isinstance(s, str) and s.strip()), "")
        found = re.match(r"(\d+)\. ", first)
        if not found:
            return None
        ident = f"s{int(found.group(1)):03d}"
    return ident if ident in waiting else None


def add_text(b, guide, images):
    """guide, with the typed text in place of the bare lists of images. images: the scan's addresses, by manifest index."""
    pages = typed(b)
    if not pages:
        return guide
    number = {int(re.search(r"_(\d+)\.jp2", a).group(1)): a.replace("/full/max/", "/full/1000,/") for a in images}
    offset = int(re.search(r"_(\d+)\.jp2", images[1 + b["page_offset"]]).group(1)) - 1  # image number - printed page

    def link(n):
        return [f"Page {n - offset}" if n > offset else "Image of this page", number[n]]

    book = Book(pages)
    front = [int(re.search(r"_(\d+)\.jp2", images[i]).group(1)) for i in range(*b["front_leaves"])]
    for n in front:
        if n in pages and sum(len(ln) < 45 for ln in pages[n][1:]) > 0.7 * len(pages[n][1:]):  # a title page or the like
            body, notes = split(pages[n])
            book.add(["sp", [link(n)]])
            if body or notes:
                book.add(["pre", "\n".join(ln.removeprefix("¶ ") for ln in body + notes)])
        elif n in pages:
            book.page(link(n), pages[n])
        else:
            book.add(["sp", [link(n)]])
    book.close()
    boundary = len(book.blocks)
    last = offset + b["last_page"]
    # sections past the last typed page (indexes) keep their lists of images
    links_only = {ident: offset + first for ident, _, _, first in b["sections"] if offset + first > max(pages)}
    if links_only:
        last = min(links_only.values()) - 1
    for n in range(offset + 1, last + 1):
        if n in pages:
            book.page(link(n), pages[n])
        else:
            book.add(["sp", [link(n)]])
    book.close()

    waiting = [p["id"] for p in guide["pages"][1:] if p["id"] not in links_only]
    sections = {"front": book.blocks[:boundary]}
    current, seen = "front", None
    for block in book.blocks[boundary:]:
        if block[0] == "sp":
            marks = [s for s in block[1] if not isinstance(s, str)]
        else:
            marks = []
        ident = starts(b, block, waiting)
        if ident:
            # headings and page links just above the section's first line belong to it
            above = []
            while sections[current] and (sections[current][-1][0] == "h" or sections[current][-1][0] == "sp"
                                         and all(not isinstance(s, str) for s in sections[current][-1][1])):
                above.insert(0, sections[current].pop())
            if not any(not isinstance(s, str) for x in above if x[0] == "sp" for s in x[1]) and not (
                    block[0] == "sp" and marks and not isinstance(block[1][0], str)) and seen:
                above.insert(0, ["sp", [seen]])  # the section begins part of the way down a page
            waiting.remove(ident)
            current, sections[ident] = ident, above
        elif current == "front" and "s001" in waiting:
            current = "s001"
            waiting.remove("s001")
            sections[current] = []
        sections[current].append(block)
        if marks:
            seen = marks[-1]
    if waiting:
        raise SystemExit(f"grammar-{b['id']}: no heading found in the typed text for {', '.join(waiting)}")
    for ident, n in links_only.items():
        sections[ident] = [["sp", [link(k)]] for k in range(n, offset + b["last_page"] + 1)]
    for page in guide["pages"]:
        page["blocks"] = raised(sections[page["id"]])
    guide["notice"] = (f"{b['edition']}. Typed by software from the Internet Archive's page images; running heads are left out."
                       " Each page number links to its image.")
    return guide
