#!/usr/bin/env python3
"""Overlap of each overridden chapter with the KJV, before and after the overrides of config/verify/versify_overrides.json.

    python3 -I scripts/verify/versify_overlap.py [text-id ...]      (default: every text that has overrides)

For every chapter an override touches (the chapters of the rule plus the KJV chapters it lands in) the score is the mean,
over the KJV verses that hold text, of versify_align.pair(own text, KJV text, ratio): how well the verse length (in the
text's own proportion to the KJV), the numbers and the names agree. It is the evidence the overrides were checked with,
and a regression test: the run fails (exit 1) when a chapter scores more than 0.05 lower than without the overrides.
A small drop is normal where an override fills a KJV verse that was empty before: the mean then includes one more pair.
Standard library only.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import read_text  # noqa: E402
from versify import overrides_for, to_english  # noqa: E402
from versify_align import pair  # noqa: E402

CONFIG = ROOT / "config" / "verify" / "versify_overrides.json"


def _text(x):
    return " ".join(w[0] for w in x) if isinstance(x, list) else (x or "")


def load(tid):
    d = next((ROOT / "content").glob(f"*/{tid}/meta.json"), ROOT / "content" / "bible" / tid / "meta.json").parent  # a Bible or a translation
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    return meta, read_text(d / meta.get("file", "text.json"))


def chapters(tid):
    """[(book, chapter)] touched by the rules of one text, in KJV numbering."""
    meta, books = load(tid)
    return sorted({(b, c) for (b, c), moved in overrides_for(tid, books).items() for _ in [0]}
                  | {(b, kc) for moved in overrides_for(tid, books).values() for (b, kc, _) in moved.values()}, key=lambda x: x)


def scores(tid):
    meta, books = load(tid)
    kjv = read_text(ROOT / "content" / "bible" / "kjv" / "text.json")
    total = lambda bs: sum(len(_text(v)) for b in bs.values() for ch in b for v in ch)  # noqa: E731
    ratio = total(books) / total(kjv)
    before = to_english(books, meta["versification"])[0]
    after = to_english(books, meta["versification"], overrides_for(tid, books))[0]
    out = []
    for b, c in chapters(tid):
        if b not in kjv:  # deuterocanon: the KJV file here has none, so there is nothing to compare with
            continue
        row = []
        for conv in (before, after):
            ch, ref = conv.get(b, [])[c - 1:c], kjv[b][c - 1]
            ch = ch[0] if ch else []
            vals = [pair(_text(ch[v]) if v < len(ch) else "", _text(ref[v]), ratio) for v in range(len(ref)) if _text(ref[v]) and v < len(ch) and _text(ch[v])]
            row.append(sum(vals) / len(vals) if vals else float("-inf"))
        out.append((b, c, *row))
    return out


def main(argv):
    ids = argv or [k for k in json.loads(CONFIG.read_text(encoding="utf-8")) if k != "unresolved" and not k.startswith("_")]
    worse = 0
    for tid in ids:
        print(tid)
        for b, c, was, now in scores(tid):
            mark = "" if now >= was - 0.05 else "  WORSE"
            worse += bool(mark)
            print(f"  {b} {c:3}: {was:6.2f} -> {now:6.2f}{mark}")
    print("chapters made worse:", worse)
    return 1 if worse else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
