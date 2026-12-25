#!/usr/bin/env python3
"""Sermon books from Project Gutenberg -> content/sermon/<id>/, in the shape the sermon viewer reads. Standard library only.

    python3 scripts/gutenberg_sermons.py fetch      keep each book's HTML, unmodified, under sources/gutenberg-sermons/
    python3 scripts/gutenberg_sermons.py convert    sources/ -> content/sermon/<id>/
    python3 scripts/verify/gutenberg_sermons.py     compare the content with the raw files, with a separate reader

The text is the file's own, in order. A sermon runs from its heading to the next one; what stands before the first
sermon and after the last (title pages, contents, prefaces, advertisements, Gutenberg's own header and licence) is
left out, as are the print's page numbers. The headings used as the title are not repeated in the text. A footnote
keeps its printed mark and is given after the paragraph that carries it. Italics are *marked*, a literal asterisk is
written U+2217 so that the viewer does not read it as emphasis. Nothing is reworded, respelled or corrected.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccel_sermons import titled  # noqa: E402
from spurgeon_refs import parse_reference  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "gutenberg-sermons"
OUT = ROOT / "content" / "sermon"
CONFIG = ROOT / "config" / "gutenberg-sermons.json"
AGENT = "bible-study-catalogue-script"
VOID = {"br", "hr", "img", "col", "meta", "link", "input"}
BLOCK = {"p", "div", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "table", "tbody", "tr", "ul", "ol", "li", "pre",
         "body", "html", "header", "footer", "section", "hr", "center", "dl", "dt", "dd"}


def url(n):
    return f"https://www.gutenberg.org/cache/epub/{n}/pg{n}-images.html"


class Node:
    def __init__(self, tag, attrs=()):
        self.tag, self.a, self.kids = tag, dict(attrs), []

    def classes(self):
        return (self.a.get("class") or "").split()

    def has(self, *names):
        return any(c in names for c in self.classes())


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK and self.stack[-1].tag == "p":  # an unclosed paragraph ends where a block begins
            self.stack.pop()
        node = Node(tag, attrs)
        self.stack[-1].kids.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].kids.append(data)


def skipped(n):
    return (n.tag in ("head", "script", "style") or n.has("pagenum", "indexpageno")
            or (n.tag in ("header", "footer", "section", "div") and any("boilerplate" in c for c in n.classes()))
            or n.a.get("id") in ("pg-header", "pg-footer", "pg-machine-header"))


def inline(n, notes):
    """The text of an inline run, with <br> as a line break; `notes` collects the footnote anchors met."""
    if isinstance(n, str):
        return re.sub(r"\s+", " ", n).replace("*", "\u2217")
    if skipped(n):
        return ""
    if n.tag == "br":
        return "\n"
    if n.tag == "img":
        return ""
    s = "".join(inline(k, notes) for k in n.kids)
    if n.tag in ("i", "em") and s.strip():
        lead, tail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
        s = lead + "\n".join(f"*{x.strip()}*" if x.strip() else x for x in s.strip().split("\n")) + tail
    if n.tag == "a" and "footnote" not in n.classes():
        href = n.a.get("href", "")
        if re.match(r"#(footnote|Footnote|FNanchor|fn)", href) or n.has("citation", "fnanchor"):
            notes.append(href[1:])
    return s


def clean(s):
    s = re.sub(r"[ \t\r\f]+", " ", s)
    return re.sub(r" ?\n ?", "\n", re.sub(r"\n\s*\n", "\n", s)).strip()


def blocks_of(root, footnotes):
    """[(kind, level, text, [footnote ids])] for the whole document, in order."""
    out = []

    def emit(kind, level, run):
        notes = []
        text = clean("".join(inline(k, notes) for k in run))
        if text:
            out.append((kind, level, text, notes))

    def walk(node, quoted):
        run = []

        def flush():
            if run:
                emit("q" if quoted else "p", 0, run)
                run.clear()
        for k in node.kids:
            if isinstance(k, str) or k.tag not in BLOCK:  # (a page number inside a paragraph shows nothing)
                run.append(k)
                continue
            flush()
            if skipped(k):
                continue
            if re.fullmatch(r"h[1-6]", k.tag):
                emit("h", int(k.tag[1]), [k])
            elif k.has("stanza"):
                notes, lines = [], []
                if any(not isinstance(c, str) and c.has("line") for c in k.kids):
                    lines = [clean(inline(c, notes)) for c in k.kids if not isinstance(c, str)]
                else:
                    lines = clean("".join(inline(c, notes) for c in k.kids)).split("\n")
                out.append(("q", 0, "\n".join(x.strip() for x in lines if x.strip()), notes))
            elif k.tag == "tr" and any(not isinstance(c, str) and any(getattr(g, "tag", "") == "br" for g in c.kids) for c in k.kids):
                # columns set side by side line by line (verse numbers beside lines of verse): join them line by line
                notes = []
                columns = [re.sub(r"[ \t\r]+", " ", inline(c, notes)).split("\n") for c in k.kids if not isinstance(c, str)]
                lines = [" ".join(x.strip() for x in row if x.strip()) for row in zip_longest(*columns, fillvalue="")]
                out.append(("q", 0, "\n".join(x for x in lines if x), notes))
            elif k.tag == "tr":
                notes = []
                cells = [clean(inline(c, notes)) for c in k.kids if not isinstance(c, str)]
                if any(cells):
                    out.append(("p", 0, "\u2003".join(c for c in cells if c), notes))
            else:
                ids = [a.a.get("id", "") for a in k.kids if not isinstance(a, str) and a.tag == "a"]
                first = next((c for c in k.kids if not isinstance(c, str) and c.tag == "a" and c.has("footnote")), None)
                if k.tag == "p" and first is not None:  # a footnote's own paragraph, kept aside
                    footnotes[ids[0] or first.a.get("id", "")] = clean(inline(k, []))
                    continue
                walk(k, quoted or k.tag == "blockquote")
        flush()

    walk(root, False)
    return out


def plain(s):
    return " ".join(s.replace("*", "").split())


def split(spec, blocks):
    """[(start block index, end index)] of the sermons."""
    heads = [i for i, b in enumerate(blocks) if b[0] == "h"]
    begin = 0
    for pattern in spec.get("after", []):  # headings that must be passed first, in order
        begin = next(i for i in heads if i >= begin and re.search(pattern, plain(blocks[i][2]))) + 1
    starts = [i for i in heads if i >= begin and blocks[i][1] in spec["levels"] and re.search(spec["start"], plain(blocks[i][2]))]
    stop = spec.get("stop")
    if not starts:
        raise ValueError(f"{spec['id']}: no sermon heading")
    limit = next((i for i in heads if i > starts[0] and stop and re.search(stop, plain(blocks[i][2]))), len(blocks))
    starts = [i for i in starts if i < limit]
    return [(a, z) for a, z in zip(starts, starts[1:] + [limit])]


ABBREV = r"((?:[1-3] |I{1,3}\.? )?[A-Z][A-Za-z]+\.?(?: of Solomon)?)"
REF = re.compile(ABBREV + r",? +([ivxlcIVXLC]+|\d+)[.:,] ?(\d+)(?:\s*[-\u2013]\s*(\d+))?")


def arabic(s):
    if s.isdigit():
        return int(s)
    total, last = 0, 0
    for ch in reversed(s.lower()):
        v = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[ch]
        total, last = (total - v, last) if v < last else (total + v, v)
    return total


def passage(blocks):
    """(printed reference, [osis]) of a sermon's text, read from the short lines at its head; ('', []) when not there."""
    for b in blocks[:4]:
        text = plain(b[2])
        if len(text) > 700:
            break
        for m in REF.finditer(text.title() if text == text.upper() else text):  # a head printed in capitals
            osis = parse_reference(f"{m[1].rstrip('.')} {arabic(m[2])}:{m[3]}" + (f"-{m[4]}" if m[4] else ""))
            if osis:
                return text[m.start():m.end()], osis  # as printed
    return "", []


def convert_book(spec, data):
    tree = Tree()
    tree.feed(data.decode("utf-8-sig"))
    footnotes = {}
    blocks = blocks_of(tree.root, footnotes)
    sermons = []
    for a, z in split(spec, blocks):
        head, body = blocks[a], blocks[a + 1:z]
        title = plain(head[2])
        how = spec.get("title", "head")
        titled_from = [head]
        if how == "next" or (how == "chapter" and not re.search("ADDRESS", title)):
            if body and re.fullmatch(r"[IVXL]+\.?|CHAPTER [IVXL]+\.?", plain(body[0][2])):
                body = body[1:]
            titled_from.append(body[0])
            title, body = plain(body[0][2]), body[1:]
        elif how == "after-number":  # "SERMON IV. FALL AND RECOVERY OF MAN."
            title = re.sub(r"^.*?SERMON [IVXL]+\.\s*", "", title)
        elif how == "numeral":  # "IV. TRUE LIBERTY."
            title = re.sub(r"^[IVXL]+\.\s*", "", title)
        title = re.sub(r"\[\w+\]", "", title).strip().rstrip(".,")
        if title[:1] + title[-1:] in ("\u201c\u201d", '""'):  # a title printed wholly in quotation marks
            title = title[1:-1].rstrip(".,")
        if title == title.upper():
            title = re.sub(r"([\u201c(])([a-z])", lambda m: m[1] + m[2].upper(), titled(title))
        key = re.sub(r"[\W_]+", "", title).casefold()
        while body and body[0][0] == "h" and re.sub(r"[\W_]+", "", plain(body[0][2])).casefold() == key:
            body = body[1:]  # the title printed a second time
        ref, osis = passage(body)
        out = [["p", footnotes[n]] for b in titled_from for n in b[3] if n in footnotes]  # a note on the title itself
        for kind, level, text, notes in body:
            out.append(["h", level, text] if kind == "h" else [kind, text])
            out.extend(["p", footnotes[n]] for n in notes if n in footnotes)
        sermons.append({"title": title, "ref": ref, "osis": osis, "quote": None, "blocks": out})
    return sermons


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def raw(n, spec):
    data = (RAW / f"pg{n}-images.html").read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != spec["sha256"]:
        raise ValueError(f"pg{n}: the file under sources/ is not the pinned one ({got})")
    return data


def fetch():
    books = load_config()["books"]
    RAW.mkdir(parents=True, exist_ok=True)
    for n, spec in books.items():
        path = RAW / f"pg{n}-images.html"
        if not path.exists():
            with urllib.request.urlopen(urllib.request.Request(url(n), headers={"User-Agent": AGENT}), timeout=90) as r:
                path.write_bytes(r.read())
            time.sleep(2)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if spec.get("sha256") not in (None, got):
            raise SystemExit(f"pg{n}: the download differs from the pinned file")
        print(n, got)


def meta_of(sid, work):
    ebooks = ", ".join(f"#{n}" for n in work["ebooks"])
    page = f"https://www.gutenberg.org/ebooks/{work['ebooks'][0]}"
    meta = {"id": sid, "type": "sermon", "lang": "en", **{k: work[k] for k in ("name", "short", "order", "description", "category")},
            "license": "Public domain",
            "attribution": f"{work['author']}, {work['title']} ({work['year']}). Text from Project Gutenberg eBook {ebooks}. "
                           f"Public domain: {work['why_pd']}.",
            "via": "Project Gutenberg", "via_url": page, "source": "Project Gutenberg", "source_url": page,
            "managed": "gutenberg"}
    return meta


def convert():
    cfg = load_config()
    for sid, work in cfg["works"].items():
        d = OUT / sid
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("vol-*.json"):
            old.unlink()
        count = 0
        for vol, n in enumerate(work["ebooks"], 1):
            spec = cfg["books"][str(n)]
            sermons = convert_book({"id": sid, **spec}, raw(str(n), spec))
            for s in sermons:
                count += 1
                s.update(id=str(count), n=str(count), vol=vol)
            obj = {"vol": vol, "series": spec["series"], "year": None, "sermons": sermons}
            (d / f"vol-{vol:02d}.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        (d / "meta.json").write_text(json.dumps(meta_of(sid, work), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        vols = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("vol-*.json"))]
        print(f"  {sid}: {count} sermons, {sum(1 for v in vols for s in v['sermons'] if s['osis'])} indexed by passage")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("fetch", "convert"))
    {"fetch": fetch, "convert": convert}[p.parse_args().command]()
