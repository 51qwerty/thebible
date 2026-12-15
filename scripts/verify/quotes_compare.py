#!/usr/bin/env python3
"""Compare the heuristic NT-quotes-OT index (scripts/xrefs_index.py) with a published list.

    python3 scripts/verify/quotes_compare.py quotations_single.csv

The list is the Bible Quotation Database by Luke Plant (github.com/spookylukey/bible-quotation-database, public domain),
merging bible-researcher.com and kalvesmaki.com. CSV columns: scripture_reference (the NT verse), quoted_from (the OT verse).
Pairs are compared as (NT verse, OT verse) in KJV numbering as the published list gives them (English numbering).
Prints precision (heuristic pairs found in the list), recall (listed pairs the heuristic finds), and the same by NT verse.
"""
import csv
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import xrefs_index  # noqa: E402
from build import read_text  # noqa: E402
from canon import ORDER, NAMES  # noqa: E402

NAME2ID = {v: k for k, v in NAMES.items()}
NAME2ID.update({"Psalm": "Ps", "Song of Songs": "Song", "Song of Solomon": "Song", "Revelation of John": "Rev"})


def ref(s):
    book, _, rest = s.strip().rpartition(" ")
    c, _, v = rest.partition(":")
    return NAME2ID.get(book), c, v


def main(path):
    folder = next((ROOT / "content" / "crossrefs").iterdir())
    data = json.loads((folder / next(f for f in ("xrefs.generated.json", "xrefs.json") if (folder / f).exists())).read_text(encoding="utf-8"))
    kjv = read_text(ROOT / "content/bible/kjv/text.json")
    captured = {}
    xrefs_index.build(data, kjv, lambda p, d, h: captured.update({"q": d}), Path(tempfile.mkdtemp()), __import__("hashlib").sha256())
    heur = {(s, t) for s, ts in captured.get("q", {}).items() for t in ts}
    listed, skipped = set(), 0
    for row in csv.DictReader(open(path, encoding="utf-8")):
        (nb, nc, nv), (ob, oc, ov) = ref(row["scripture_reference"]), ref(row["quoted_from"])
        if not nb or not ob or not nv.isdigit() or not ov.isdigit():
            skipped += 1
            continue
        listed.add((f"{nb}.{nc}.{nv}", f"{ob}.{oc}.{ov}"))
    hv, lv = {s for s, _ in heur}, {s for s, _ in listed}
    tp = heur & listed
    print(f"heuristic: {len(heur)} pairs over {len(hv)} NT verses; list: {len(listed)} pairs over {len(lv)} NT verses ({skipped} rows unreadable)")
    print(f"pairs: precision {len(tp) / max(1, len(heur)):.1%}, recall {len(tp) / max(1, len(listed)):.1%}")
    print(f"NT verses: precision {len(hv & lv) / max(1, len(hv)):.1%}, recall {len(hv & lv) / max(1, len(lv)):.1%}")


if __name__ == "__main__":
    main(sys.argv[1])
