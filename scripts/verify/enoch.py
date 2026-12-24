#!/usr/bin/env python3
"""content/background/enoch/ against the raw HTML in sources/enoch/. Standard library only.

    python3 scripts/verify/enoch.py

Written apart from the converter: the raw file is read with regular expressions, not an HTML parser. All the
characters of the book (white space aside) must be in content/, in the same order; the footnotes' characters too;
there must be as many italic, thick, raised, table-cell and verse-line elements; and every chapter from 1 to 108 must
have a mark. The raw file must match SHA256SUMS.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "sources" / "enoch"
OUT = ROOT / "content" / "background" / "enoch"


def squash(s):
    return "".join(s.split())


def bare(fragment):
    """The characters of some HTML, page numbers, footnote marks and footnote numbers aside."""
    fragment = re.sub(r'<span class="pageno"[^>]*>[^<]*</span>|<span class="label">.*?</span>', "", fragment, flags=re.S)
    fragment = re.sub(r'<a id="r\d+"></a>|<a [^>]*href="#f\d+"[^>]*>.*?</a>', "", fragment, flags=re.S)
    return squash(html.unescape(re.sub(r"<[^>]+>", "", fragment)))


def roman(s):
    total, last = 0, 0
    for c in reversed(s):
        v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[c]
        total += v if v >= last else -v
        last = max(last, v)
    return total


def walk(nodes, text, notes, counts, marks):
    for n in nodes:
        if isinstance(n, str):
            text.append(n)
        elif n[0] == "t":
            marks.append(roman(n[1].split()[-1]))
        elif n[0] == "note":
            walk(n[2], notes, notes, counts, marks)
        elif n[0] != "br":
            counts[n[0]] = counts.get(n[0], 0) + 1
            walk(n[1], text, notes, counts, marks)


def main():
    errors = []
    digest, name = (RAW / "SHA256SUMS").read_text(encoding="utf-8").split()
    raw = (RAW / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        errors.append(f"{name} differs from SHA256SUMS")
    page = raw.decode("utf-8").replace("\r\n", "\n")
    start = page.rindex("<p", 0, page.index("We desire to express"))
    end = page.rindex("<p", 0, page.rindex("Printed in Great Britain by"))
    book = page[start:end]
    foot = "".join(re.findall(r'<div class="footnote" id="f\d+">(.*?)</div>', page, re.S))

    data = {w: json.loads((OUT / f"{w}.en.json").read_text(encoding="utf-8")) for w in ("1-enoch", "introduction")}
    text, notes, counts, marks = [], [], {}, []
    intro, key = data["introduction"]["books"], data["1-enoch"]["books"]
    for part in [*intro, *key]:  # the file's order: preface, introduction, the key to the signs, the translation
        walk(part["nodes"], text, notes, counts, marks)
    for label, got, want in (("text", squash("".join(text)), bare(book)), ("footnotes", squash("".join(notes)), bare(foot))):
        if got != want:
            at = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            errors.append(f"{label} differs at character {at}: content {got[at - 30:at + 40]!r}, file {want[at - 30:at + 40]!r}")
        print(f"  {label}: {len(got)} characters in content, {len(want)} in the file")

    both = re.sub(r'<a [^>]*href="#f\d+"[^>]*>.*?</a>', "", book, flags=re.S) + re.sub(r'<span class="label">.*?</span>', "", foot, flags=re.S)
    for kind, pattern in (("i", r"<i[\s>]"), ("b", r"<b[\s>]"), ("sup", r"<sup[\s>]"), ("td", r"<t[dh][\s>]"), ("l", r'<div class="line[\s"]')):
        want = len(re.findall(pattern, both))
        print(f"  {kind}: {counts.get(kind, 0)} in content, {want} in the file")
        if counts.get(kind, 0) != want:
            errors.append(f"{kind}: counts differ")
    missing = sorted(set(range(1, 109)) - set(marks))
    print(f"  chapter marks: {len(marks)}, chapters 1-108 without one: {missing}")
    if missing or len(marks) != len(set(marks)):
        errors.append("chapter marks")
    for e in errors:
        print("ERROR:", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
