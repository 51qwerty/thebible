#!/usr/bin/env python3
"""Compare the Calvin and Rashi commentaries in content/ with their files in sources/.

    python3 scripts/verify/commentaries.py

Its own readers (regular expressions, not the importers' parsers):
  Calvin  every passage of text in the TCP files stands unbroken in content/, and every paragraph of content/ stands
          in a TCP file. Compared without white space, italics marks or long s.
  Rashi   every book of content/ has exactly the words of its Sefaria file, each as many times.
Standard library only.
"""
import collections
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONTENT = ROOT / "content" / "commentary"
# The parts outside a volume's body that are imported: those below, and the table of matters of the volumes in TABLES.
# Title pages, verses in praise of the book, contents tables and the other indexes are not.
KEPT_FRONT = "argument|preface|authors_letter|dedication|translators_dedication|to_the_reader|translator_to_the_reader"
TABLES = {"A17638", "A17640", "A16078", "A17642", "A17643"}  # their tables point to chapter and verse
BLOCKS = r"p|item|row|l|head|q|epigraph|list|table|lg|closer|signed|trailer|salute|opener|byline|dateline|div|argument|body|front|text|group"


def squash(s):
    s = re.sub(r"\{\w+\.\d+\.\d+\|([^{}]*)\}", r"\1", s)  # the site's links, around the printed numbers
    return re.sub(r"[\s*∗]+", "", s.replace("ſ", "s")).replace("{", "(").replace("}", ")")


def cut(xml, tag, keep=lambda attrs: False):
    """xml without the elements of one name (nesting counted), except those `keep` accepts."""
    out, depth, at = [], 0, 0
    for m in re.finditer(rf"<(/?){tag}\b([^>]*?)(/?)>", xml):
        close, attrs, empty = m.groups()
        if empty:
            continue
        if not depth and not close and not keep(attrs):
            out.append(xml[at:m.start()])
            depth = 1
        elif depth:
            depth += -1 if close else 1
            if not depth:
                at = m.end()
    out.append(xml[at:])
    return "".join(out)


def printed_table(xml):
    """The last <div type="index"> of a file, whole."""
    start = [m.start() for m in re.finditer(r'<div\b[^>]*\btype="index"', xml)][-1]
    depth = 0
    for m in re.finditer(r"<(/?)div\b[^>]*?(/?)>", xml[start:]):
        depth += 0 if m[2] else -1 if m[1] else 1
        if not depth:
            return xml[start:start + m.end()]
    raise ValueError("unclosed index")


def passages(tcp, xml, blocks=BLOCKS):
    """(passages of running text, margin notes) of a TCP file."""
    xml = xml[xml.index("</teiHeader>") + len("</teiHeader>"):]
    if tcp == "A17683":  # the second text is another author's work
        parts = re.split(r"(?=<text\b)", xml)
        xml = "".join(parts[:3])
    table = printed_table(xml) if tcp in TABLES else ""
    xml = cut(xml, "back")
    xml = re.sub(r"<front\b.*?</front>", lambda m: "".join(
        d for d in top_divs(m[0]) if re.match(rf'<div[^>]*type="(?:{KEPT_FRONT})"', d)), xml, flags=re.S)
    if table and table not in xml:
        xml += table
    xml = re.sub(r'<g ref="char:EOLhyphen"\s*/>', "", xml)
    xml = re.sub(r"<gap\b[^>]*/>", "〈◊〉", xml)
    xml = re.sub(r"<gap\b[^>]*>\s*(?:<desc>(.*?)</desc>)?\s*</gap>", lambda m: m[1] or "", xml, flags=re.S)
    xml = re.sub(r"<(figure|am)\b[^>]*(?<!/)>.*?</\1>", "", xml, flags=re.S)
    notes = []

    def text(s):
        return html.unescape(re.sub(r"<[^>]*>", "", s))

    def aside(m):
        notes.extend(x for x in (squash(text(p)) for p in re.split(rf"</?(?:{blocks})\b[^>]*>", m[1])) if x)
        return ""

    xml = re.sub(r"<note\b[^>]*(?<!/)>(.*?)</note>", aside, xml, flags=re.S)
    found = [squash(text(p)) for p in re.split(rf"</?(?:{blocks})\b[^>]*>", xml)]
    return [p for p in found if p], notes


def top_divs(front):
    out, depth, start = [], 0, 0
    for m in re.finditer(r"<(/?)div\b[^>]*?(/?)>", front):
        if m[2]:
            continue
        if not m[1]:
            start = m.start() if not depth else start
            depth += 1
        else:
            depth -= 1
            if not depth:
                out.append(front[start:m.end()])
    return out


def calvin(faults):
    data = json.loads((CONTENT / "calvin" / "commentary.generated.json").read_text(encoding="utf-8"))
    paragraphs = [squash(p) for chapters in data.values() for entries in chapters.values() for e in entries
                  for p in e["text"].split("\n\n")]
    have, whole_paragraphs = "\x00".join(paragraphs), set(paragraphs)
    source, rows, total = [], [], 0
    for f in sorted((ROOT / "sources" / "tcp-calvin").glob("*.xml")):
        xml = f.read_text(encoding="utf-8")
        found, notes = passages(f.stem, xml, BLOCKS + "|cell")  # a table's cell may stand alone in content
        rows += passages(f.stem, xml)[0]  # or with the rest of its row
        for p in found + notes:
            if p not in whole_paragraphs and p not in have:
                faults.append(f"calvin: {f.stem}: not in content: {p[:80]}")
        source += found + notes
        total += len(found) + len(notes)
    whole, whole_source = "\x00".join(source + rows), set(source + rows)
    for p in set(paragraphs):
        q = p.removeprefix("Inthemargin:")
        # the harmony's columns are each labelled with their passage
        if q not in whole_source and q not in whole and not re.fullmatch(r"(?:Matt|Mark|Luke)\d+:\d+-\d+", q):
            faults.append(f"calvin: in content but in no source: {q[:80]}")
    return f"calvin: {total} passages of the sources and {len(paragraphs)} paragraphs of content compared"


def words(s):
    return collections.Counter(re.findall(r"[^\W\d_]+", s))


def rashi(faults):
    data = json.loads((CONTENT / "rashi" / "commentary.generated.json").read_text(encoding="utf-8"))
    books = "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer " \
            "Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal".split()
    if sorted(data) != sorted(books):
        faults.append("rashi: not the 39 books")
    total = 0
    for book in books:
        source, footnotes = collections.Counter(), 0
        stack = [json.loads((ROOT / "sources" / "sefaria-rashi" / f"{book}.json").read_text(encoding="utf-8"))["text"]]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            footnotes += len(re.findall(r'<i class="footnote">', x))
            x = re.sub(r'<sup class="footnote-marker">[^<]*</sup>|<i class="footnote">|<br\s*/?>|</i></span>', " ", x)  # a footnote's end is a word's end
            source += words(html.unescape(re.sub(r"<[^>]*>", "", x)))
        have = words(" ".join(e["text"].replace("*", "") for entries in data[book].values() for e in entries))
        extra, lost = have - source, source - have
        extra["Note"] -= footnotes  # each footnote is headed "Note"
        extra = +extra
        if lost or sum(extra.values()) > 0:
            faults.append(f"rashi: {book}: lost {dict(lost.most_common(5))}, added {dict(extra.most_common(5))}")
        total += sum(source.values())
    return f"rashi: {total} words of 39 books compared"


def main():
    faults = []
    for check in (calvin, rashi):
        print(check(faults))
    for f in faults[:40]:
        print(" ", f)
    print(f"{len(faults)} faults")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
