#!/usr/bin/env python3
"""Check the CNTR readings against the raw files with a separate reader: same manuscripts and references, the same
Greek letters in the same order, and as many damaged letters. Exit 1 on any difference."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "cntr" / "class1"
OUT = ROOT / "content" / "manuscript" / "cntr-transcriptions" / "readings"
BOOKS = ("Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet "
         "1John 2John 3John Jude Rev").split()
GREEK = set(map(chr, range(0x3B1, 0x3CA))) | set("\u00af\u03d7\u03db\u03df\u2ce8\u0375\ufffd")


def letters(s):
    return "".join(c for c in s if c in GREEK)


def main():
    want, damaged_in = Counter(), 0
    for f in RAW.glob("*.txt"):
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                ref, text = line[:8], line[9:]
                key = (BOOKS[int(ref[:2]) - 40], f"{int(ref[2:5])}.{int(ref[5:])}", f.stem)
                want[key + (letters(text.replace("\ue001", "μου")),)] += 1
                damaged_in += text.count("%")
    got, damaged_out = Counter(), 0
    for f in OUT.glob("*.json"):
        for ref, rows in json.loads(f.read_text(encoding="utf-8")).items():
            for siglum, text in rows:
                text = re.sub(r"first hand|second hand|third hand|fourth hand|corrected|nothing|\([^)]*\)", "", text)
                got[(f.stem, ref, siglum, letters(text))] += 1
                damaged_out += text.count("\u0323")
    missing, extra = want - got, got - want
    print(f"{sum(want.values())} raw lines, {sum(got.values())} readings, {sum(len(k[3]) for k in got.elements())} Greek letters; "
          f"damaged letters {damaged_in} raw, {damaged_out} shown; {sum(missing.values())} lines differ")
    for k in list(missing)[:10]:
        print("  raw only:", k)
    for k in list(extra)[:10]:
        print("  built only:", k)
    sys.exit(1 if missing or extra or damaged_in != damaged_out else 0)


if __name__ == "__main__":
    main()
