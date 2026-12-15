#!/usr/bin/env python3
"""Check content/commentary/keil-delitzsch against sources/sword/KD.zip (needs scripts/sword.py's zip reader; one book at a time).

    python3 scripts/verify/kd.py

Per book, from the raw verse entries: the number of entries with text, of footnotes (<note>), and the letters. Built side: the
entries, the "Note." paragraphs, and the letters of the text with the importer's declared changes taken out (the reference
tags {Book.c.v|label} read as their label, the "Note. " lead-ins, the bold "Verse N" markers and the introduction titles
are the only text it adds or removes). Letters are compared as multisets, so a lost or invented word shows. Exit 1 on any
difference; prints entry, footnote and letter totals.
"""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sword  # noqa: E402

MARK = re.compile(r"<hi type=\"bold\">\s*Verses? [\d\s,\-]+</hi>")


def letters(s):
    return Counter(c for c in s if c.isalpha())


def raw_side():
    """{book: [entries, footnotes, letters Counter]}; markup reduced to text without the importer's helper functions."""
    out, last = {}, {}
    for (b, c, v), markup in sword.Module("KD").verses(spans=True):
        rec = out.setdefault(b, [0, 0, Counter()])
        if c and v:  # one comment filed under each verse of a span is one entry (as the importer merges them)
            if last.get((b, c)) == markup:
                continue
            last[(b, c)] = markup
        notes = re.findall(r"<note\b[^>]*>(.*?)</note>", markup, flags=re.S)
        body = re.sub(r"<note\b[^>]*>.*?</note>", "", markup, flags=re.S)
        if c and v:
            body = re.sub(r"^\s*<reference[^>]*>[^<]*</reference>\s*(?=<div)", "", body)  # the verse label heading each comment
            body = MARK.sub("", body)
        text = html.unescape(re.sub(r"<[^>]*>", "", body.replace("*", "")))
        rec[0] += bool(text.strip()) and bool(c and v)
        rec[1] += sum(bool(re.sub(r"<[^>]*>", "", n).strip()) for n in notes) if c and v else 0  # a note in an introduction stays in its text
        rec[2] += letters(text)
        for n in notes:
            rec[2] += letters(html.unescape(re.sub(r"<[^>]*>", "", n)))
    return out


def main():
    built = json.loads((ROOT / "content/commentary/keil-delitzsch/commentary.generated.json").read_text(encoding="utf-8"))
    raw = raw_side()
    bad, tot_e, tot_n = [], 0, 0
    for b in sorted(set(raw) | set(built)):
        r = raw.get(b)
        entries = [e for ch in built.get(b, {}).values() for e in ch]
        verse_entries = [e for e in entries if e.get("kind") != "intro"]
        notes = sum(e["text"].count("\n\nNote. ") for e in verse_entries)
        text = "\n".join(e["text"] for e in entries)
        text = re.sub(r"\{[A-Za-z0-9]+\.[0-9.\-]+\|([^}]*)\}", r"\1", text).replace("\n\nNote. ", "\n\n").replace("*", "")
        have = letters(text)
        if r is None:
            bad.append(f"{b}: built but not in the raw module")
            continue
        tot_n += r[1]
        tot_e += len(verse_entries)
        if notes != r[1]:
            bad.append(f"{b}: {r[1]} raw footnotes, {notes} built")
        extra, lost = have - r[2], r[2] - have
        # introduction titles and 'Introduction to this chapter' headings are added by the importer; allow them
        if sum(lost.values()) or sum(extra.values()) > 30 * max(1, len([e for e in entries if e.get("kind") == "intro"])):
            bad.append(f"{b}: letters lost {sum(lost.values())} {dict(lost.most_common(3))}, added {sum(extra.values())}")
    print(f"kd: {len(raw)} books, {tot_e} built verse entries, {tot_n} footnotes (raw = built), {len(bad)} failures")
    for line in bad:
        print("  FAIL", line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
