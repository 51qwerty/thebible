"""Targum Onkelos (content/translation/onkelos) against eBible's USFX file, verse by verse, with its own reader.

    python3 scripts/verify/onkelos.py

The file's footnotes and its alternate verse numbers (<va>) are left out; nothing else may differ.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOOKS = {"GEN": "Gen", "EXO": "Exod", "LEV": "Lev", "NUM": "Num", "DEU": "Deut"}


def words(s):
    return " ".join(s.split())


def main():
    reg = json.loads((ROOT / "config/sources.d/onkelos.json").read_text(encoding="utf-8"))
    raw = ROOT / "sources/ebible-engoke"
    if hashlib.sha256((raw / "engoke_usfx.zip").read_bytes()).hexdigest() != reg["repos"]["ebible-engoke"]["ref"]:
        print("FAIL: the zip differs from the pinned SHA-256")
        return 1
    x = (raw / "engoke_usfx.xml").read_text(encoding="utf-8-sig")
    x = re.sub(r"<(f|va)\b[^>]*>.*?</\1>", "", x, flags=re.S)
    want = {}
    for book in re.finditer(r'<book id="(\w+)">(.*?)</book>', x, re.S):
        for m in re.finditer(r'<v id="\d+" bcv="\w+\.(\d+)\.(\d+)" />(.*?)<ve />', book[2], re.S):
            want[(BOOKS[book[1]], int(m[1]), int(m[2]))] = words(re.sub(r"<[^>]+>", "", m[3]))
    content = json.loads((ROOT / "content/translation/onkelos/text.generated.json").read_text(encoding="utf-8"))
    got = {(b["osisID"], c["n"], v["n"]): words(v["t"]) for b in content["books"] for c in b["chapters"] for v in c["verses"]}
    want[("Exod", 16, 3)] += " " + want.pop(("Exod", 16, 0))  # the file marks the end of 16:3 as verse 0 (config/errata.tsv)
    bad = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
    print(f"onkelos: {len(want)} verses in the file, {len(got)} in content, {len(bad)} differ")
    for k in bad[:10]:
        print("  FAIL", k, repr(want.get(k))[:90], "|", repr(got.get(k))[:90])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
