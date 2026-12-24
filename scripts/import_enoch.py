#!/usr/bin/env python3
"""The Book of Enoch (1 Enoch), R. H. Charles, SPCK 1917 -> content/background/enoch/. Standard library only.

    python3 scripts/import_enoch.py fetch      keep the Project Gutenberg HTML, unmodified, under sources/enoch/
    python3 scripts/import_enoch.py convert    sources/ -> content/background/enoch/
    python3 scripts/verify/enoch.py            compare content/ with sources/ again, from the raw file

Source: Project Gutenberg eBook #77935 (tenth impression, 1962, of the 1917 edition). Public domain: published in
1917; R. H. Charles died in 1931 and W. O. E. Oesterley, who wrote the introduction, in 1950.

What convert does: the book, from the editors' note of thanks to the last verse of chapter 108, with its footnotes,
becomes the background reader's nodes (scripts/import_background.py lists them), with two more that carry meaning in
this edition: ["b", kids] thick type (words the translator emended) and ["sup", kids] a raised letter. ["t", title]
marks where a chapter starts, for the chapter list, and prints nothing. Footnotes stand where their marks stood.
The words are the file's. Left out: the cover, title pages and imprint, the printer's line, printed page numbers,
the footnote numbers and Gutenberg's own header, footer and transcriber's note. An element this script does not know
stops it.
"""
import argparse
import hashlib
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "enoch"
OUT = ROOT / "content" / "background" / "enoch"
FILE = "pg77935-images.html"
URL = f"https://www.gutenberg.org/cache/epub/77935/{FILE}"
PAGE = "https://www.gutenberg.org/ebooks/77935"
VOID = {"br", "hr", "img", "col", "meta", "link"}
KIND = {"p": "p", "h2": "h", "h3": "h", "h4": "h", "i": "i", "b": "b", "sup": "sup", "br": "br", "table": "table",
        "tr": "tr", "td": "td", "th": "td"}
CAVEAT = ("Not part of the Bible in most churches. The Ethiopian Orthodox Tewahedo and Eritrean Orthodox Tewahedo "
          "Churches receive it as Scripture.")
# Where each part starts: the heading's words, as squeezed text. The order is the book's.
TRANSLATION = ["ABBREVIATIONS, BRACKETS", "THE BOOK OF ENOCH I-XXXVI", "THE PARABLES", "THE BOOK OF THE COURSES",
               "THE DREAM-VISIONS", "THE CONCLUDING SECTION", "FRAGMENT OF THE BOOK OF NOAH", "CVIII. AN APPENDIX"]
# Chapters whose number the book prints in the heading only, not before the first verse.
HEADING_ONLY = ["XXXVIII"]


class Tree(HTMLParser):
    """The file as [tag, attributes, children]."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = ["root", {}, []]
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = [tag, dict(attrs), []]
        self.stack[-1][2].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack[-1][0] != tag:
            raise ValueError(f"line {self.getpos()[0]}: </{tag}> closes <{self.stack[-1][0]}>")
        self.stack.pop()

    def handle_data(self, data):
        self.stack[-1][2].append(data)


def every(node):
    yield node
    for c in node[2]:
        if not isinstance(c, str):
            yield from every(c)


def text(node):
    """The words of an element, without printed page numbers."""
    return "".join(c if isinstance(c, str) else " " if c[0] == "br" else "" if "pageno" in classes(c) else text(c) for c in node[2])


def classes(node):
    return (node[1].get("class") or "").split()


def squeeze(s):
    return re.sub(r"[ \t\r\n]+", " ", s)


def tidy(kids):
    out = []
    for k in kids:
        if isinstance(k, str) and out and isinstance(out[-1], str):
            out[-1] = squeeze(out[-1] + k)
        elif k != "":
            out.append(squeeze(k) if isinstance(k, str) else k)
    return out


ROMAN = re.compile(r"[IVXLC]+\.?")


def chapter_mark(node):
    """The number where a paragraph or verse line opens a chapter ("XXI. 1. And ..."), else None."""
    for c in node[2]:
        if isinstance(c, str):
            if c.strip(" \t\r\n[‘“⌜〚‹†"):
                return None
        elif "pageno" not in classes(c):
            if c[0] == "abbr" and ROMAN.fullmatch(text(c).strip()):
                return text(c).strip().rstrip(".")
            return None
    return None


def convert_element(e, notes, out):
    tag, attrs, kids = e
    cls = classes(e)
    if "pageno" in cls:
        return
    if tag == "a":
        href = attrs.get("href", "")
        if href.startswith("#f"):
            out.append(["note", "footnote", notes[href[1:]]])
        elif kids:
            raise ValueError(f"unknown link {href}")
        return
    if tag == "hr":
        return
    inner = []
    if tag in ("p", "div") and (mark := chapter_mark(e)) and (tag == "p" or "line" in cls):
        if not any(n == ["t", f"Chapter {mark}"] for n in walk(out)):  # parallel columns open it twice
            out.append(["t", f"Chapter {mark}"])
    for c in kids:
        if isinstance(c, str):
            inner.append(c)
        else:
            convert_element(c, notes, inner)
    inner = tidy(inner)
    if tag in ("table", "tbody", "tr", "ul", "colgroup") or "linegroup" in cls:
        inner = [k for k in inner if not (isinstance(k, str) and not k.strip())]
    if tag == "br":
        out.append(["br"])
    elif tag in KIND:
        out.append([KIND[tag], inner])
    elif tag == "div" and "line" in cls:
        out.append(["l", inner])
    elif tag == "div" and ("group" in cls or any(c.startswith("lg-container") for c in cls)):
        out.append(["block", inner])
    elif tag in ("div", "span", "abbr", "tbody"):
        out.extend(inner)
    elif tag not in ("col", "colgroup"):
        raise ValueError(f"unknown element <{tag}>")


def footnotes(root):
    """{id: nodes} of the footnotes at the end, without their numbers."""
    out = {}
    for d in every(root):
        if d[0] == "div" and "footnote" in classes(d):
            paras = []
            for p in (c for c in d[2] if not isinstance(c, str)):
                if p[0] != "p":
                    raise ValueError("unexpected footnote")
                kids = []
                for c in p[2]:
                    if isinstance(c, str):
                        kids.append(c)
                    elif "label" not in classes(c):
                        convert_element(c, {}, kids)
                kids = tidy(kids)
                if kids and isinstance(kids[0], str):
                    kids[0] = kids[0].lstrip()
                paras.append(kids)
            out[d[1]["id"]] = paras[0] if len(paras) == 1 else [["p", p] for p in paras]
    return out


def flat(root):
    """The book's blocks in order: the children of <body>, with the wrappers that only place a heading opened."""
    body = next(n for n in every(root) if n[0] == "body")
    for c in body[2]:
        if isinstance(c, str):
            if c.strip():
                raise ValueError(f"loose text: {c.strip()[:60]!r}")
        elif c[0] == "div" and ("chapter" in classes(c) or (not c[1] and any(not isinstance(k, str) and k[0] in ("h2", "h3", "h4") for k in c[2]))):
            yield from (k for k in c[2] if not isinstance(k, str))
        else:
            yield c


def parse(path):
    """-> {"preface": nodes, "introduction": nodes, "translation": [(label, nodes)]}."""
    tree = Tree()
    tree.feed(path.read_text(encoding="utf-8"))
    tree.close()
    notes = footnotes(tree.root)
    preface, intro, parts, at, used = [], [], [], None, 0
    want = list(TRANSLATION)
    for e in flat(tree.root):
        words = squeeze(text(e)).strip()
        if at is None:
            if words.startswith("We desire to express"):
                at = preface
            else:
                continue
        if words.startswith("Printed in Great Britain"):
            break
        if e[0] in ("h2", "h3", "h4"):
            if e[0] == "h2" and words == "INTRODUCTION":
                at = intro
            elif want and words.startswith(want[0]):
                want.pop(0)
                title = re.sub(r"^\d+\s+", "", words)
                parts.append((title.rstrip("."), []))
                at = parts[-1][1]
        before = len(at)
        for n in HEADING_ONLY:
            if e[0] == "h4" and words.startswith(f"{n}."):
                at.append(["t", f"Chapter {n}"])
        convert_element(e, notes, at)
        used += sum(1 for n in walk(at[before:]) if n[0] == "note")
    if want:
        raise ValueError(f"headings not found: {want}")
    if used != len(notes):
        raise ValueError(f"{len(notes)} footnotes, {used} placed")
    return {"preface": preface, "introduction": intro, "translation": parts}


def walk(nodes):
    for n in nodes:
        if not isinstance(n, str):
            yield n
            if n[0] not in ("t", "br"):
                yield from walk(n[-1])


def sums():
    return f"{hashlib.sha256((RAW / FILE).read_bytes()).hexdigest()}  {FILE}\n"


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "bible-study-catalogue-script"})
    with urllib.request.urlopen(req, timeout=120) as r:
        (RAW / FILE).write_bytes(r.read())
    (RAW / "SOURCE.txt").write_text(
        f"The Book of Enoch, translated by R. H. Charles, introduction by W. O. E. Oesterley (SPCK, 1917; 1962 impression).\n"
        f"Project Gutenberg eBook #77935, byte for byte: {URL}\nPublic domain. SHA256SUMS lists the file.\n", encoding="utf-8")
    (RAW / "SHA256SUMS").write_text(sums(), encoding="utf-8")


def convert():
    if not (RAW / "SHA256SUMS").exists() or (RAW / "SHA256SUMS").read_text(encoding="utf-8") != sums():
        sys.exit("sources/enoch is missing or differs from its SHA256SUMS: run fetch")
    book = parse(RAW / FILE)
    OUT.mkdir(parents=True, exist_ok=True)
    works = [
        ("1-enoch", "1 Enoch", book["translation"],
         "Signs in the text are the translator’s own; the first part explains them. Thick type marks words he emended."),
        ("introduction", "Introduction (1917)", [("Editors’ Preface", book["preface"]), ("Introduction", book["introduction"])], None),
    ]
    listed = []
    for wid, title, parts, warning in works:
        data = {"work": wid, "lang": "en", "edition": "R. H. Charles, The Book of Enoch (London: S.P.C.K., 1917; tenth impression, 1962)",
                "source_url": PAGE, "front": [], "books": [{"n": str(i + 1), "label": label, "nodes": nodes} for i, (label, nodes) in enumerate(parts)]}
        (OUT / f"{wid}.en.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        listed.append({"id": wid, "title": title, "langs": ["en"], **({"warning": warning} if warning else {})})
    meta = {"id": "enoch", "type": "background", "name": "1 Enoch (the Book of Enoch)", "short": "1 Enoch", "lang": "en",
            "license": "Public domain", "order": 20,
            "description": "An ancient Jewish apocalypse, one of the Old Testament pseudepigrapha, in R. H. Charles's "
                           "translation (1917). " + CAVEAT,
            "attribution": "The Book of Enoch, translated by R. H. Charles, with an introduction by W. O. E. Oesterley "
                           "(S.P.C.K., 1917). Public domain. Digital text: Project Gutenberg eBook #77935.",
            "source": "Project Gutenberg eBook #77935", "source_url": PAGE, "caveat": CAVEAT, "managed": "enoch", "works": listed}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ch = [n[1] for _, nodes in book["translation"] for n in walk(nodes) if n[0] == "t"]
    print(f"  enoch: {len(book['translation'])} parts, {len(ch)} chapter marks")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "convert"))
    fetch() if ap.parse_args().cmd == "fetch" else convert()
