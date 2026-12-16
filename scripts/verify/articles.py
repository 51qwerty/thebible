#!/usr/bin/env python3
"""Check content/lexicon/{isbe,ubs-*} against the raw files in sources/ (a few minutes). Standard library only.

    python3 scripts/verify/articles.py              # every work
    python3 scripts/verify/articles.py isbe         # some of them

The XML is read and the marks are undone here, with no code of the importer (only the SWORD block reader is shared).
  ISBE   the same articles, and in each the same characters in the same order (spaces and the marks *{}() aside).
  UBS    every piece of text of every entry is in its article (handbooks: in the source's order; dictionaries: each as
         often as the source has it); every reference is
         counted; no definition of a sense marked AIGenerated="true" is there, and each such sense leaves one note.
  Hebrew verse numbers: of the references of one-number entries, how many point to a verse whose Hebrew text (content/,
         already under English numbers) has that Strong's number. A wrong numbering conversion lowers it.
Exit 1 on any difference.
"""
import gzip
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from dictionaries import zld  # noqa: E402
from versify import table  # noqa: E402

RAW = ROOT / "sources" / "ubs-dictionaries"
LEFT_OUT = "Machine-translated definition left out"
REFERENCE_TAGS = {"LEXReference", "CONReference", "Reference"}
CODE = re.compile(r"[HGLVA]?\d{14,}\*?(?:-[HGLVA]?\d{14,}\*?)?")


def squeeze(s):
    return re.sub(r"[\s*∗(){}\[\]]", "", s)


def lines(text):
    """An article squeezed line by line, so that no piece is found across two lines."""
    return "\n".join(squeeze(x) for x in shown(text).split("\n"))


def shown(text):
    """An article's text as a reader sees it."""
    return re.sub(r"\{[^{}|]+\|([^{}]*)\}", r"\1", text)


def pieces(s):
    """The stretches of a source string that must appear as they are: marks undone, cut at references."""
    while True:
        s, n = re.subn(r"\{L:((?:[^{}<]|<(?!SDB))*)<SDB[GH]:[^<>{}]*>\}", r"\1", s)
        if not n:
            break
    s = re.sub(r"\{S:[^{}]*\}", "\x00", s)
    s = re.sub(r"\{N:-?0*(\d+)\}", r"\1", s)
    s = re.sub(r"\{[ADL]:\s*([^{}]*)\}", r"\1", s)
    s = re.sub(r"\{D(\d[\d.]*)\}", r"\1", s)
    s = re.sub(r"\|([ib])(.*?)\|\1 ?\*", r"\2", s)  # italics and bold; an unpaired mark stays as it is
    s = re.sub(r"\\\+?(?:u|it|grk|lat|ref|k|ke|a|p|c)\*?(?![a-z])|<(?:FAUNA|FLORA|REALIA):[\d.]+>", "", s)
    return [p for p in (squeeze(x) for x in CODE.sub("\x00", s).split("\x00")) if p]


def walk(element, out, counts):
    tag = element.tag
    if tag in ("BibleImages", "BibleMedia", "Image"):  # pictures and sound are not copied
        out += pieces(element.tail or "")
        return
    if element.get("AIGenerated") == "true":
        counts["ai"] += 1
        out += pieces(element.tail or "")
        return
    if tag in ("LEXReferences", "CONReferences") or tag == "References" and element.find("Reference") is None:
        counts["refs"] += len(element) if tag != "References" else len(" ".join(element.itertext()).split())
        for r in element:  # footnote callers written after a reference
            out += [c for c in re.findall(r"\{N:-?0*(\d+)\}", r.text or "")]
        out += pieces(element.tail or "")
        return
    if tag == "References":  # a list of <Reference>, sometimes with words or numbers between
        tokens = " ".join(element.itertext()).split()
        counts["refs"] += len(tokens)
        out += pieces(element.tail or "")
        return
    if tag == "Strong":  # written as H3 or G2; Aramaic (A0004) as "H4 (Aramaic)"
        for one in filter(None, (element.text or "").split("+")):
            m = re.fullmatch(r"\s*([HGA])0*(\d+[a-z]?)\s*", one, re.I)
            out.append(squeeze(("G" if m[1] in "Gg" else "H") + m[2] + (" (Aramaic)" if m[1] in "Aa" else "") if m else one))
    else:
        out += pieces(element.text or "")
    for child in element:
        walk(child, out, counts)
    out += pieces(element.tail or "")


def listed_refs(text):
    total = 0
    for line in text.split("\n"):
        if line.startswith("§"):
            label, body = line.split("\t")
            n = sum(int(m[1]) if (m := re.search(r"×(\d+)$", x)) else 1 for x in body.split(", "))
            total += n
    return total


def check_ubs(path, articles, problems, totals):
    root = ET.fromstring(gzip.decompress(path.read_bytes()))
    entries = list(root)
    if len(entries) != len(articles):
        problems.append(f"{len(entries)} entries in the source, {len(articles)} articles")
        return
    for entry, (head, _, _, text) in zip(entries, articles):
        where = entry.get("Id") or entry.get("Key")
        counts, want = {"ai": 0, "refs": 0}, []
        note_reference_elements = 0
        for child in entry:
            if child.tag == "Title" and entry.tag == "ThemLex_Entry":
                continue  # the headword
            if child.tag == "Notes":  # their references are written after each note, not folded
                for note in child:
                    note_reference_elements += len(note.findall("References/Reference"))
                    want += pieces(" ".join(filter(None, (c.text for c in note.findall("Content")))))
                continue
            walk(child, want, counts)
        have = lines(text)
        if entry.tag == "ThemLex_Entry":  # a handbook keeps the source's order, so each piece must follow the one before
            at = 0
            for piece in want:
                found = have.find(piece, at)
                if found < 0:
                    problems.append(f"{where}: not in the article, or out of order: {piece[:70]}")
                    break
                at = found + len(piece)
        else:  # a dictionary entry is rearranged: each piece is looked for, longest first, and used once
            for piece in sorted(want, key=len, reverse=True):
                found = have.find(piece)
                if found < 0:
                    problems.append(f"{where}: not in the article: {piece[:70]}")
                    break
                have = have[:found] + "\x00" + have[found + len(piece):]
        if entry.tag == "Lexicon_Entry":
            if head != " ".join(entry.get("Lemma", "").replace("*", "∗").replace("{", "(").replace("}", ")").split()):
                problems.append(f"{where}: headword {head!r}")
        listed = listed_refs(text)
        if listed != counts["refs"]:
            problems.append(f"{where}: {counts['refs']} references in the source, {listed} listed")
        if text.count(LEFT_OUT) != counts["ai"]:
            problems.append(f"{where}: {counts['ai']} machine-made senses, {text.count(LEFT_OUT)} noted")
        totals["refs"] += listed + note_reference_elements
        totals["ai"] += counts["ai"]


def check_isbe(articles, problems, totals):
    entries, lost = zld((ROOT / "sources" / "isbe" / "ISBE.zip").read_bytes())
    if lost or [k for k, _ in entries] != [a[0] for a in articles]:
        problems.append(f"the headwords differ from the module's ({lost} unreadable)")
        return
    for (key, markup), (_, _, _, text) in zip(entries, articles):
        source = squeeze(html.unescape(re.sub(r"<[^>]*>", "", markup)))
        if source != squeeze(shown(text)):
            problems.append(f"{key}: the characters differ")
        totals["refs"] += markup.count("<ref ")


def numbering():
    """Share of the Hebrew dictionary's references that point to a verse holding the word."""
    have = {}
    english = table("wlc")  # from morphhb's VerseMap.xml; the importer converts with another table (org)
    text = json.loads((ROOT / "content" / "original" / "wlc" / "text.generated.json").read_text(encoding="utf-8"))
    for book in text["books"]:
        for chapter in book["chapters"]:
            for verse in chapter["verses"]:
                own = (book["osisID"], chapter["n"], verse["n"])
                b, c, v = english.get(own, own)
                have.setdefault(f"{b}.{c}.{v}", set()).update(t[2] for t in verse["w"] if len(t) > 2)
    path = ROOT / "content" / "lexicon" / "ubs-hebrew-en" / "articles.json.gz"
    hit = total = 0
    for _, numbers, _, text in json.loads(gzip.decompress(path.read_bytes())):
        if len(numbers) != 1:
            continue
        for ref in re.findall(r"\{(\w+\.\d+\.\d+)(?:-\d+)?\|", text):
            if ref in have:
                total += 1
                hit += numbers[0] in have[ref]
    print(f"Hebrew verse numbers: {hit} of {total} references point to a verse that has the word's Strong's number"
          f" ({hit * 100 / max(total, 1):.1f}%)")


def main(names=()):
    bad = 0
    folders = sorted(d for d in (ROOT / "content" / "lexicon").iterdir() if (d / "articles.json.gz").exists())
    for d in folders:
        if names and d.name not in names:
            continue
        articles = json.loads(gzip.decompress((d / "articles.json.gz").read_bytes()))
        problems, totals = [], {"refs": 0, "ai": 0}
        if d.name == "isbe":
            check_isbe(articles, problems, totals)
        else:
            _, what, code = d.name.split("-")
            file_code = {"zhs": "zh-hans", "zht": "zh-hant"}.get(code, code)
            if what == "greek":
                path = RAW / "dictionaries" / "greek" / "XML" / f"UBSGreekNTDic-v1.1-{file_code}.XML.gz"
            elif what == "hebrew":
                path = RAW / "dictionaries" / "hebrew" / "XML" / f"UBSHebrewDic-v0.9.4-{file_code}.XML.gz"
            else:
                book_code = {"zhs": "zh-Hans", "zht": "zh-Hant"}.get(code, code)
                path = RAW / "flora-fauna-realia" / "XML" / f"{what.upper()}_1.1_{book_code}.xml.gz"
            check_ubs(path, articles, problems, totals)
        bad += len(problems)
        print(f"{d.name}: {len(articles)} articles, {totals['refs']} references, {totals['ai']} machine-made senses left out, "
              f"{len(problems)} differences", flush=True)
        for p in problems[:5]:
            print("   ", p)
    if not names or "ubs-hebrew-en" in names:
        numbering()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
