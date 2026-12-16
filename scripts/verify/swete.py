#!/usr/bin/env python3
"""Why Swete's Greek Septuagint from First1KGreek is not imported: the figures, repeatable (standard library only).

    python3 -I scripts/verify/swete.py <clone of OpenGreekAndLatin/First1KGreek>

Reads data/tlg0527 and prints the licence each Greek file states, the books with no text, and the faults that can be
seen in the verse text without a printed edition. It changes nothing and is not part of the build.
"""
import collections
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://www.tei-c.org/ns/1.0}"
NOT_VERSE_TEXT = {"note", "head", "pb", "milestone"}
# one Greek text per book: not the old Greek Daniel, Susanna and Bel (Theodotion's are read), not Odes or the Psalms of
# Solomon (the site has no books for them), not Hart's Sirach (grc2 is Swete's) or Ottley's Isaiah (grc1 is Swete's)
NOT_READ = {"tlg028", "tlg035", "tlg054", "tlg056", "tlg058"}
SHOW = [("tlg002", "20", "13"), ("tlg008", "18", "8"), ("tlg011", "11", "11"), ("tlg016", "4", "220")]


def verse_text(e):
    out = e.text or ""
    for c in e:
        if c.tag.removeprefix(NS) not in NOT_VERSE_TEXT:
            out += verse_text(c)
        out += c.tail or ""
    return out


def faults(word):
    d = unicodedata.normalize("NFD", word)
    core = d.strip(".,·;:’'ʼ‘“”()[]—-")
    if re.search(r"[A-Za-z]", core):
        yield "Latin letter in a Greek word"
    if re.search(r"[0-9²³¹⁰⁴-⁹]|U\+", word):
        yield "digit or escape code in the text"
    if re.search(r"[|§¶+<>*\\/]", word):
        yield "stray sign"
    if re.search(r"ς(?=[̀-ͯ]*[α-ω])", d):
        yield "final sigma inside a word (words run together)"
    start = re.match(r"([αεηιουω][̀-ͯ]*){1,2}", core)
    if start and "̓" not in start[0] and "̔" not in start[0] and not word.startswith(("’", "'", "ʼ", "᾿", "῾")):
        yield "initial vowel without a breathing"


def main(clone):
    base = Path(clone) / "data" / "tlg0527"
    licences, counts, total, shown = collections.Counter(), collections.Counter(), collections.Counter(), {}
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        files = sorted(folder.glob("*grc*.xml"))
        if not files:
            title = ET.parse(folder / "__cts__.xml").getroot().findtext("{*}title")
            print(f"no text file: {folder.name} {title}")
        for f in files:
            lic = ET.parse(f).getroot().find(f".//{NS}availability/{NS}licence")
            licences[(None, None) if lic is None else (lic.get("target"), " ".join("".join(lic.itertext()).split()))] += 1
        wanted = [f for f in files if f.name.endswith("grc2.xml" if folder.name == "tlg034" else "grc1.xml")]
        if folder.name in NOT_READ or not wanted:
            continue
        for chapter in ET.parse(wanted[0]).getroot().iter(NS + "div"):
            if chapter.get("subtype") != "chapter":
                continue
            for verse in chapter.iter(NS + "div"):
                if verse.get("subtype") != "verse":
                    continue
                text = " ".join(verse_text(verse).split())
                found = [k for w in text.split() for k in faults(w)]
                counts.update(found)
                total["verses"] += 1
                total["words"] += len(text.split())
                total["verses with a visible fault"] += bool(found)
                total["words broken by a line-end hyphen"] += len(re.findall(r"[^\W\d]- [^\W\d]", text))
                key = (folder.name, chapter.get("n"), verse.get("n"))
                if key in SHOW:
                    shown[key] = text
    for (target, words), n in licences.items():
        print(f"licence in {n} Greek files: {words} <{target}>")
    for k, n in [*total.items(), *counts.most_common()]:
        print(f"{n:>7}  {k}")
    for key, text in shown.items():
        print(f"{'.'.join(key)} ({len(text.split())} words): {text[:200]}")


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
