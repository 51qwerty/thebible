#!/usr/bin/env python3
"""Check the books in content/guide/book-*/ against their raw files, with code of its own (not scripts/books.py).

    python3 scripts/verify/books.py

Each side is reduced to its letters and digits, in order, so layout and punctuation do not count: a lost, added or
moved word does. From the raw side only the digital edition's header and licence, its printed page numbers, its
transcribers' credit lines, the sidenote brackets of plain text files and the sections listed in "leave_out" are
taken out. Also checks each raw file's SHA-256.
"""
import gzip
import hashlib
import html
import io
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def letters(s):
    return "".join(c for c in unicodedata.normalize("NFKC", s).lower() if c.isalnum())


def source(b):
    f = ROOT / "sources" / (b.get("path") or f"books/{b['id']}.{b['file'].rsplit('.', 1)[1]}.gz")
    data = f.read_bytes()
    if f.suffix == ".gz":
        data = gzip.decompress(data)
    if hashlib.sha256(data).hexdigest() != b["sha256"]:
        sys.exit(f"{f}: not the pinned file")
    head = data[:20000].lower()
    latin = re.search(rb"(charset=[\"']?|encoding: )(iso-8859-1|us-ascii|windows-1252|latin)", head)
    try:
        return data.decode("cp1252" if latin else "utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def stories(b):
    """Open Bible Stories: the Markdown files in the order of the pages, without pictures and link targets."""
    f = ROOT / "sources" / f"books/{b['id']}.zip"
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != b["sha256"]:
        sys.exit(f"{f}: not the pinned file")
    z = zipfile.ZipFile(io.BytesIO(data))
    names = {n[n.index("/") + 1:]: n for n in z.namelist() if n.endswith(".md")}
    order = ["content/front/title.md", "content/front/intro.md"] + [f"content/{n:02}.md" for n in range(1, 51)]
    t = "\n".join(z.read(names[n]).decode("utf-8-sig") for n in order + ["content/back/intro.md"] if n in names)
    t = re.sub(r"<font[^>]*>|</font>", " ", t)
    return re.sub(r"\]\([^)\s]*\)", "]", re.sub(r"!?\[?Image\]\(https://cdn[^)]*\)|!\[[^\]]*\]\([^)]*\)", " ", t))


def tcp(t):
    """A TEI file's words: each block's own text, its margin notes counted where they stood and written after it."""
    import xml.etree.ElementTree as ET
    out, count = [], [0]

    def words(e, notes):
        tag = e.tag.rsplit("}", 1)[-1]
        if tag == "note":
            count[0] += 1
            notes.append((count[0], e))
            return f"[{count[0]}]"
        if tag == "gap":
            return e[0].text if len(e) else "\u3008\u25ca\u3009"
        if tag == "g" and e.get("ref") == "char:EOLhyphen" or tag == "pb":
            return ""
        s = (e.text or "") + "".join(words(x, notes) + (x.tail or "") for x in e)
        return f" {s} " if tag in ("p", "item", "l", "head", "q", "list", "closer", "signed", "trailer", "epigraph", "bibl", "label") else s

    def walk(e):
        for x in e:
            tag = x.tag.rsplit("}", 1)[-1]
            if tag in ("div", "front", "body", "back", "group", "text"):
                walk(x)
            elif tag != "pb":
                notes = []
                out.append(words(x, notes))
                for n, note in notes:
                    out.append(f"[{n}] " + (note.text or "") + "".join(words(c, []) + (c.tail or "") for c in note))

    walk(next(e for e in ET.fromstring(t.encode("utf-8")) if e.tag.endswith("}text")))
    return " ".join(out)


def raw_text(b):
    if b["format"] == "obs":
        return stories(b)
    t = source(b).replace("\r", "")
    if b["format"] == "tcp":
        return tcp(t)
    if b["format"] == "wikitext":  # the section headings and paragraphs, under the label the config gives the page
        t = t[re.search(r"(?m)^=+ *\d", t).start():]
        t = re.sub(r"\{\{(PD|Pd|translation license|Translation license).*?\}\}", " ", t, flags=re.S)
        t = re.sub(r"\[\[:?(Category|[a-z][a-z]):[^\]]*\]\]", " ", t)
        t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
        return b["label"] + " " + t
    if b["format"] == "glossary":
        t = re.search(r'<book id="GLO">(.*?)</book>', t, re.S)[1]
        t = t[t.index('sfm="ip"'):]
        t = re.sub(r"<(id|h|toc)\b[^>]*>.*?</\1>", " ", "<p " + t, flags=re.S)
        return html.unescape(re.sub(r"<[^>]*>", " ", t))
    if b["file"].endswith(".xhtml"):
        t = re.search(r"<body[^>]*>(.*)</body>", t, re.S)[1].replace("\u21a9", "")
        return html.unescape(re.sub(r"<[^>]*>", " ", re.sub(r"</?(a|span|i|em|b|abbr|cite|q)\b[^>]*>", "", t)))
    lines = t.split("\n")
    first = next(i for i, x in enumerate(lines) if re.search(r"\*\*\* ?START OF TH|\*END\*THE SMALL PRINT", x))
    last = next((i for i in range(first + 1, len(lines)) if re.search(
        r"\*\*\* ?END OF TH|End of (the )?(Project )?Gutenberg|id=\"pgfooter\"", lines[i])), len(lines))
    t = "\n".join(lines[first + 1:last])
    if b["file"].endswith(".txt"):
        t = re.sub(r"^[^\n<]*\*\*\*\n", "", t)  # the second line of a long title in the start marker
        t = re.sub(r"\{(\d+|[ivxl]+)\}", " ", t)
        t = re.sub(r"(?m)^(E-text prepared|Produced by|This eBook was produced)\b.*(\n.+)*", " ", t)
        return t
    t = re.sub(r"\A[^<]*</pre>", " ", t)  # the rest of the digital edition's header
    t = re.sub(r"<(style|script)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    if b.get("tei"):  # printed page numbers, and the transcriber's note on the made-up cover
        t = re.sub(r"<span\s+class=\s*\"tei\s+tei-pb\".*?</span>", "", t, flags=re.S)
        t = re.sub(r"<p\b[^>]*>\s*\[Transcriber's\s+Note:\s+The\s+above\s+cover\s+image[^<]*</p>", " ", t)
    if b.get("pageno"):
        t = re.sub(r"<span class='pageno'[^>]*>[^<]*</span>", "", t)
    t = re.sub(r"<div[^>]*class=\s*[\"']pagenum[\"'][^>]*>.*?</div>", " ", t, flags=re.S)
    t = re.sub(r'<(p|td) class="pagenum">.*?</\1>', " ", t, flags=re.S)
    t = re.sub(r"<span[^>]*class=\s*[\"'][^\"']*\bpagenum\d*\b[^>]*>(?:(?!</?span).|<span[^>]*>.*?</span>)*</span>", "", t, flags=re.S)
    t = re.sub(r"<([pP]|[hH]\d|center)\b[^>]*>(?:\s|<[^>]*>)*(E-text prepared|Produced by|This eBook was produced)(?:(?!</\1>).)*</\1>", " ", t, flags=re.S)
    if b.get("margin_notes"):  # a note printed in the margin is shown in front of its paragraph, so compare it there
        mark = rf'<span class="{b["margin_notes"]}">(.*?)</span>'
        pieces = re.split(r"(?=<p\b)|(?<=</p>)", t)
        t = "".join(" ".join(["", *re.findall(mark, x, re.S), re.sub(mark, "", x, flags=re.S)]) if x.startswith("<p") else x
                    for x in pieces)
    t = re.sub(r"<b>Produced by\b.*?</b>", " ", t, flags=re.S)  # a credit line set in the header's own preformatted block
    for name in b.get("leave_out_classes", []):
        t = re.sub(rf"<(span|div|small)\b[^>]*class=\s*[\"']{name}[\"'][^>]*>.*?</\1>", "", t, flags=re.S)
    if b.get("braces"):
        t = re.sub(r"\{(\d+|[ivxl]+)\}", " ", t)
    t = re.sub(r"</?(a|i|b|em|strong|span|small|big|sup|sub|u|font|abbr|cite|ins|del|tt|q)\b[^>]*>", "", t, flags=re.I)
    # a tag, with any ">" inside a quoted value
    t = re.sub(r"<[a-zA-Z/!?](?:=\s*\"[^\"]*\"|=\s*'[^']*'|[^>])*>", " ", t)
    return html.unescape(t)


def converted(b):
    pages = json.loads((ROOT / "content/guide" / f"book-{b['id']}" / "guide.json").read_text(encoding="utf-8"))["pages"]
    out = []
    for p in pages:
        for kind, value in p["blocks"]:
            out.append(" ".join(c for row in value for c in row) if kind == "table" else value)
    return " ".join(out)


def main():
    bad = 0
    for b in json.loads((ROOT / "config/books.json").read_text(encoding="utf-8"))["books"]:
        files = [b]
        if b.get("volumes"):
            files = [{**{k: v for k, v in b.items() if k != "volumes"}, **v, "id": f"{b['id']}-{n}"}
                     for n, v in enumerate(b["volumes"], 1)]
        wants = []
        for f in files:  # what is left out, and where a book ends, is said for each file
            one = letters(raw_text(f))
            for first, stop in f.get("leave_out", []):
                i = one.index(letters(first))
                one = one[:i] + one[one.index(letters(stop), i + len(letters(first))) if stop else len(one):]
            if f.get("ends_with"):
                one = one[:one.rindex(letters(f["ends_with"])) + len(letters(f["ends_with"]))]
            wants.append(one)
        want, got = "".join(wants), letters(converted(b))
        if any(f["format"] == "txt" for f in files):  # a sidenote standing alone becomes a heading, so the word "Sidenote" is not compared
            want, got = want.replace("sidenote", ""), got.replace("sidenote", "")
        if b["format"] == "glossary":  # the pages are by first letter, so compare the pieces, not the order of the whole
            want, got = "".join(sorted(want)), "".join(sorted(got))
        if want == got:
            print(f"ok    {b['id']}: {len(got):,} letters and digits match")
            continue
        bad += 1
        n = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
        print(f"DIFF  {b['id']}: raw {len(want):,}, converted {len(got):,}, first difference at {n:,}\n"
              f"      raw: {want[max(0, n - 60):n + 100]}\n      new: {got[max(0, n - 60):n + 100]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
