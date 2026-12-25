#!/usr/bin/env python3
"""Compare content/sermon/<id> with the Wikisource pages, using a separate reader (a flat pass over the tags, not the
importer's tree).

The page is cut into the pieces that stand between block tags. Ignoring white space and asterisks, a sermon's
paragraphs must be that many pieces in a row, so none is split, joined, changed or left out. The only pieces that may
be passed over are the title again, a part's number given twice, and empty ones. Footnotes must be the page's own, and Wikisource's editors' notes
must not appear. References must be real verses.

    python3 scripts/verify/wikisource_sermons.py [-v]
"""
import gzip
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gutenberg_sermons import kjv  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "wikisource-sermons"
BREAKS = set("p div blockquote h1 h2 h3 h4 h5 h6 table tbody tr ul ol li dl dd dt hr center section figure".split())
VOID = set("br img hr link meta wbr input source".split())


def flat(s):
    return re.sub(r"[\s*]+", "", s)


def letters(s):
    return re.sub(r"[\W_]+", "", s).casefold()


class Pieces(HTMLParser):
    """The text of .mw-parser-output as a list of pieces, and the footnotes by themselves."""

    def __init__(self):
        super().__init__()
        self.stack, self.pieces, self.notes, self.buf = [], [], [], []
        self.inside = False

    def state(self, key):
        return any(e[key] for e in self.stack)

    def cut(self):
        text = flat("".join(self.buf))
        if text:
            (self.notes if self.state("note") else self.pieces).append(text)
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes, style = (a.get("class") or "").split(), a.get("style") or ""
        margin = "PageNumber" in classes  # stands inside a paragraph without ending it
        unseen = re.search(r"display:\s*none|visibility:\s*hidden|font-size:\s*1%", style)
        skip = (margin or bool(unseen) or tag in ("style", "script") or a.get("id") == "textdaten"
                or bool({"ws-noexport", "noprint", "mw-cite-backlink", "mw-empty-elt", "mw-editsection"} & set(classes))
                or (tag == "sup" and "reference" in classes and '"group":"WS"' in (a.get("data-mw") or "")))
        if tag in BREAKS and not margin and "display:none" not in style.replace(" ", "") and not self.state("skip"):
            self.cut()
        if tag in VOID:
            if tag == "br":
                self.buf.append(" ")
            return
        self.stack.append({"tag": tag, "skip": skip, "body": "mw-parser-output" in classes,
                           "note": tag == "ol" and "references" in classes})

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                if tag in BREAKS and not any(e["skip"] for e in self.stack):
                    self.cut()
                del self.stack[i:]
                return

    def handle_data(self, data):
        if self.state("body") and not self.state("skip"):
            self.buf.append(data.replace("*", "\u2217"))


def main(verbose=False):
    cfg = json.loads((ROOT / "config" / "wikisource-sermons.json").read_text(encoding="utf-8"))
    files = {hashlib.sha256(gzip.decompress(f.read_bytes())).hexdigest(): f for f in RAW.glob("*.html.gz")}
    bad, total, held = [], 0, 0
    for sid, work in cfg["works"].items():
        sermons = json.loads((ROOT / "content" / "sermon" / sid / "vol-01.json").read_text(encoding="utf-8"))["sermons"]
        if len(sermons) != len(work["pages"]):
            bad.append(f"{sid}: {len(sermons)} sermons for {len(work['pages'])} pages")
        for spec, s in zip(work["pages"], sermons):
            total += 1
            where = f"{sid} {s['id']} ({s['title'][:40]})"
            if spec["sha256"] not in files:
                bad.append(f"{where}: its page is not under sources/")
                continue
            page = Pieces()
            text = gzip.decompress(files[spec["sha256"]].read_bytes()).decode("utf-8")
            # a Portuguese reader's notes are not the book's: take out each one and its mark
            for item in re.findall(r'(?s)<li [^>]*id="cite_note[^"]*".*?</li>', text):
                if "Nota de usu\u00e1rio da Wikisource" in item:
                    ident = re.search(r'id="(cite_note[^"]*)"', item)[1]
                    text = re.sub(r'(?s)<sup [^>]*>(?:(?!</sup>).)*href="#' + re.escape(ident) + r'".*?</sup>', "", text.replace(item, ""))
            if spec.get("editor_notes"):  # all its notes are a modern editor's: none of them, and no mark
                text = re.sub(r'(?s)<sup [^>]*class="[^"]*reference[^>]*>.*?</sup>|<ol [^>]*class="[^"]*references.*?</ol>', "", text)
            page.feed(text)
            page.close()
            page.cut()
            pieces = page.pieces
            # the book's own notes, without the arrow that leads back to the text
            notes = [n.lstrip("\u2191") for n in page.notes]
            body = []
            for b in s["blocks"]:
                m = re.match(r"\[(\d+)\] (.*)", b[-1], re.S)
                if m and flat(m[2]) in notes:
                    continue
                if flat(b[-1]):
                    body.append(flat(b[-1]))
            if not body:
                bad.append(f"{where}: no text")
                continue
            title = letters(s["title"])
            starts = [i for i, p in enumerate(pieces) if p == body[0]]
            best = None
            for at in starts:
                i, j = at, 0
                while j < len(body) and i < len(pieces):
                    if pieces[i] == body[j]:
                        j += 1
                    elif (letters(pieces[i]) != title and "Anmerkungen(Wikisource)" not in pieces[i]
                          and pieces[i] != pieces[i - 1]):  # a part's number given twice
                        break
                    i += 1
                if best is None or j > best[0]:
                    best = (j, i)
                if j == len(body):
                    break
            if not best or best[0] < len(body):
                j = best[0] if best else 0
                bad.append(f"{where}: paragraph {j + 1} of {len(body)} differs from the page: {body[j][:80]!r}")
            else:
                held += sum(map(len, body))
                # a whole page must be used to its end; a small book says where its sermon stops
                rest = [p for p in pieces[best[1]:] if letters(p) != title and "Anmerkungen(Wikisource)" not in p]
                if rest and not spec.get("stop"):
                    bad.append(f"{where}: the page goes on after the last paragraph: {rest[0][:80]!r}")
    verses = kjv()
    for sid in cfg["works"]:
        for s in json.loads((ROOT / "content" / "sermon" / sid / "vol-01.json").read_text(encoding="utf-8"))["sermons"]:
            bad.extend(f"{sid} {s['id']}: no such verse {o}" for o in s["osis"]
                       if not all(x in verses or f"{x}.1" in verses for x in o.split("-")))
    for b in bad if verbose else bad[:60]:
        print("  FAIL", b)
    print(f"{total} sermons; {held:,} characters matched paragraph by paragraph; {len(bad)} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("-v" in sys.argv))
