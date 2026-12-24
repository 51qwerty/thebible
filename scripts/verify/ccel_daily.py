#!/usr/bin/env python3
"""Check content/guide/spurgeon-morning-evening against the raw CCEL file, with its own reader.

    python3 scripts/verify/ccel_daily.py      exit 1 on any difference; prints the counts
"""
import gzip
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def squeeze(s):
    return re.sub(r"[\s*∗{}]", "", s)


def main():
    pin = json.loads((ROOT / "config/ccel/spurgeon--morneve.json").read_text(encoding="utf-8"))
    data = gzip.decompress((ROOT / "sources/ccel/spurgeon--morneve.xml.gz").read_bytes())
    problems = [] if hashlib.sha256(data).hexdigest() == pin["sha256"] else ["the raw file is not the pinned one"]
    text = data.decode("utf-8")
    # each reading of the raw file as letters, read with regular expressions rather than the importer's XML parser
    want = {}
    for ident, inner in re.findall(r'<div2\b[^>]*\bid="(d\d{4}[ap]m)"[^>]*>(.*?)</div2>', text, re.S):
        inner = re.sub(r'<p class="crossref".*?</p>', "", inner, flags=re.S)
        plain = "".join(ET.fromstring(f"<x>{re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|#)', '&amp;', inner)}</x>").itertext())
        want[ident] = squeeze(plain)
    pages = json.loads((ROOT / "content/guide/spurgeon-morning-evening/guide.json").read_text(encoding="utf-8"))["pages"]
    got = {p["id"]: squeeze("".join(re.sub(r"\{[^{}|]+\|([^{}]*)\}", r"\1", b[1]) for b in p["blocks"])) for p in pages}
    days = sorted({i[1:5] for i in want})
    if [p.replace(".", "") for p in got] != days:
        problems.append("the days differ")
    for d in days:
        if got.get(f"{d[:2]}.{d[2:]}") != want.get(f"d{d}am", "") + want.get(f"d{d}pm", ""):
            problems.append(f"{d[:2]}.{d[2:]} differs")
    print(f"  {len(want)} readings on {len(days)} days")
    for p in problems[:10]:
        print(" ", p)
    print(f"{len(problems)} differences")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
