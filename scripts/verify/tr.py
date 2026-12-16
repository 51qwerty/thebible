#!/usr/bin/env python3
"""Check content/original/tr against sources/textus-receptus/ (standard library only; does not import the importer).

    python3 scripts/verify/tr.py

Each verse is read twice from the raw file, once as reading A and once as reading B of every "| A | B |", as plain
running text, and compared with the same reading of the built verse, word for word: spelling (the built Greek letters
turned back into the source's Latin ones), Strong's numbers and parsing codes. Where the two readings differ in the
tags alone, the built word carries both; such words are counted and listed. Verse numbers are compared with the
King James counts, and the words with the Byzantine text's as a test of the letter table. Exit 1 on any difference.
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "sources" / "textus-receptus" / "parsed"
BACK = str.maketrans("αβγδεζηθικλμνξοπρσςτυφχψω", "abgdezhqiklmnxoprsvtufcyw")
FILES = dict(zip("Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split(),
                 "MT MR LU JOH AC RO 1CO 2CO GA EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JO 2JO 3JO JUDE RE".split()))
GREEK = str.maketrans("abgdezhqiklmnxoprsvtufcyw", "αβγδεζηθικλμνξοπρσςτυφχψω")
USFM = "MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV".split()


def raw_verses(path):
    text = path.read_bytes().decode("ascii")
    parts = re.split(r"(?m)^(\d+):(\d+)(?=\s)", text)
    assert not parts[0].strip()
    return {(int(c), int(v)): body for c, v, body in zip(parts[1::3], parts[2::3], parts[3::3])}


def reading(body, which):
    """[(word, [numbers], [codes])] of one reading, as running text."""
    pieces = body.split("|")
    assert len(pieces) % 3 == 1, "bars do not come in threes"
    linear = [p for i, p in enumerate(pieces) if i % 3 == 0 or i % 3 == which]
    out = []
    for t in re.findall(r"\{[^}]*\}|[^\s{}]+", " ".join(linear)):
        if t.startswith("{"):
            out[-1][2].append(t[1:-1])
        elif t.isdigit():
            if 0 < int(t) <= 5624:
                out[-1][1].append("G" + t)
        elif not t.startswith("("):
            out.append((t, [], []))
    return out


def built_reading(tokens, which):
    out, bars = [], 0
    for t in tokens:
        if t[0] == "|":
            bars += 1
        elif bars % 3 in (0, which) and not t[0].startswith("("):
            out.append((t[0].translate(BACK), t[2].split() if len(t) > 2 else [], t[3].split() if len(t) > 3 else []))
    return out


def bare(s):
    s = unicodedata.normalize("NFD", s.lower().replace("ς", "σ"))
    return "".join(c for c in s if c.isalpha() and not unicodedata.combining(c))


def main():
    data = json.loads((ROOT / "content/original/tr/text.json").read_text(encoding="utf-8"))
    built = {b["osisID"]: {(c["n"], v["n"]): v["w"] for c in b["chapters"] for v in c["verses"]} for b in data["books"]}
    kjv = json.loads((ROOT / "sources/versification/eng.json").read_text(encoding="utf-8"))["maxVerses"]
    byz = json.loads((ROOT / "content/original/byz/text.json").read_text(encoding="utf-8"))
    other = {(b["osisID"], c["n"], v["n"]): [bare(t[0]) for t in v["w"]] for b in byz["books"] for c in b["chapters"] for v in c["verses"]}
    bad, both, n = [], [], collections.Counter()
    for (osis, code), usfm in zip(FILES.items(), USFM):
        raw, have = raw_verses(RAW / f"{code}.UTR"), built.get(osis, {})
        if set(raw) != set(have):
            bad.append(f"{osis}: verses differ (built {len(have)}, raw {len(raw)})")
        counts = {("3JN", 1): 14, ("REV", 12): 17}
        for c, m in enumerate(kjv[usfm], 1):
            got = sorted(v for x, v in raw if x == c)
            if got != list(range(1, counts.get((usfm, c), int(m)) + 1)):
                n["chapters numbered unlike the KJV"] += 1
                print(f"  note: {osis} {c} has verses {got[0]}-{got[-1]} ({len(got)}), the KJV {m}")
        for key in raw:
            if key not in have:
                continue
            body, toks = raw[key], have[key]
            n["verses"] += 1
            n["markers"] += len(re.findall(r"\(\d+:\d+\)", body))
            if re.findall(r"\(\d+:\d+\)", body) != [t[0] for t in toks if t[0].startswith("(")]:
                bad.append(f"{osis} {key}: verse-number markers differ")
            n["verses with two readings"] += "|" in body
            for which in (1, 2):
                a, z = reading(body, which), built_reading(toks, which)
                if [w[0] for w in a] != [w[0] for w in z]:
                    bad.append(f"{osis} {key} reading {which}: words differ")
                    continue
                for (w, ids, codes), (_, bids, bcodes) in zip(a, z):
                    n[f"words compared, reading {'AB'[which - 1]}"] += 1
                    if (ids, codes) == (bids, bcodes):
                        continue
                    o = next((x for x in reading(body, 3 - which) if x[0] == w and x[1] == ids), None)
                    if ids == bids and o and set(bcodes) == set(codes) | set(o[2]):
                        both.append(f"{osis} {key[0]}:{key[1]} {w} {' / '.join(bcodes)}")
                    else:
                        bad.append(f"{osis} {key} reading {which}: {w} raw {ids} {codes}, built {bids} {bcodes}")
            if (osis, *key) in other:
                n["verses shared with byz"] += 1
                n["verses spelled as byz (reading A or B)"] += any(
                    [bare(w.translate(GREEK)) for w, *_ in reading(body, k)] == other[(osis, *key)] for k in (1, 2))
    for k, v in n.items():
        print(f"tr: {v} {k}")
    for line in sorted(set(both)):
        print("  both readings' tags on one word:", line)
    print(f"tr: {len(bad)} failures")
    for b in bad[:30]:
        print("  FAIL", b)
    print(f"tr: {n['verses']} verses, {n['words compared, reading A']} words, {len(bad)} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
