#!/usr/bin/env python3
"""content/background/ against the raw TEI files in sources/background/. Standard library only.

    python3 scripts/verify/background.py

Written apart from the converter: the raw XML is read with regular expressions, not an XML parser. For every file,
all the characters of the body (white space aside) must be in content/, in the same order, and there must be as many
paragraphs, headings, notes, quotations, bracketed passages, chapters, sections and milestones. The raw files must
match SHA256SUMS.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "sources" / "background"
OUT = ROOT / "content" / "background"


def squash(s):
    return "".join(s.split())


def raw_body(text):
    text = re.sub(r"<!--.*?-->|<\?.*?\?>", "", text, flags=re.S)
    return re.search(r"<body\b[^>]*>(.*)</body>", text, re.S).group(1)


def raw_counts(body):
    n = lambda pat: len(re.findall(pat, body))  # noqa: E731
    return {"p": n(r"<p[\s/>]"), "h": n(r"<head[\s/>]"), "note": n(r"<note[\s/>]"), "q": n(r"<q[\s/>]"), "del": n(r"<del[\s/>]"),
            "s": n(r"<div\b[^>]*\bsubtype=\"(?:chapter|section)\""), "m": n(r"<milestone[\s/>]"), "gap": n(r"<gap[\s/>]")}


def walk(nodes, text, counts):
    for node in nodes:
        if isinstance(node, str):
            text.append(node)
            continue
        kind = node[0]
        if kind in counts:
            counts[kind] += 1
        if kind not in ("m", "gap", "br"):
            walk(node[-1], text, counts)


def check(raw_file, data):
    """[errors] for one raw file and the content made from it."""
    body = raw_body(raw_file.read_text(encoding="utf-8"))
    text, counts = [], dict.fromkeys(("p", "h", "note", "q", "del", "s", "m", "gap"), 0)
    walk(data["front"], text, counts)
    books = 0
    for b in data["books"]:
        walk(b["nodes"], text, counts)
        books += bool(b["n"])
    want_text = squash(html.unescape(re.sub(r"<[^>]*>", "", body)))
    got_text = squash("".join(text))
    errors = []
    if want_text != got_text:
        at = next((i for i, (a, z) in enumerate(zip(want_text, got_text)) if a != z), min(len(want_text), len(got_text)))
        errors.append(f"text differs at character {at}: source {want_text[at:at + 40]!r}, content {got_text[at:at + 40]!r}")
    want = raw_counts(body)
    # <q> printed as italic (emphasis, a foreign word, a title) is no quotation in content/
    want["q"] -= len(re.findall(r"<q\b[^>]*\btype=\"(?:emph|foreign|title)\"", body))
    errors += [f"{k}: {want[k]} in the source, {counts[k]} in content" for k in want if want[k] != counts[k]]
    n_books = len(re.findall(r"<div\b[^>]*\bsubtype=\"(?:book|epistle)\"", body))
    if n_books != books:
        errors.append(f"{n_books} books in the source, {books} in content")
    return errors


def main():
    errors = []
    listed = dict(reversed(line.split("  ", 1)) for line in (RAW / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
    have = {p.relative_to(RAW).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in RAW.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "SOURCE.txt")}
    if listed != have:
        errors.append("sources/background differs from its SHA256SUMS")
    used, checked = set(), 0
    for meta in sorted(OUT.glob("*/meta.json")):
        if json.loads(meta.read_text(encoding="utf-8")).get("managed") != "background":  # verify/ccel.py and verify/enoch.py check theirs
            continue
        for w in json.loads(meta.read_text(encoding="utf-8"))["works"]:
            for lang in w["langs"]:
                data = json.loads((meta.parent / f"{w['id']}.{lang}.json").read_text(encoding="utf-8"))
                m = re.search(r"github\.com/[^/]+/([^/]+)/blob/[0-9a-f]+/(.+)$", data["source_url"])
                rel = f"{m.group(1)}/{m.group(2)}"
                used.add(rel)
                checked += 1
                errors += [f"{rel}: {e}" for e in check(RAW / rel, data)]
    errors += [f"{rel}: kept in sources/ but not in content/" for rel in sorted(have) if rel.endswith(".xml") and rel not in used]
    for e in errors[:30]:
        print("MISMATCH:", e)
    if errors:
        print(f"{len(errors)} mismatches")
        return 1
    print(f"verified: {checked} files of background texts match their sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
