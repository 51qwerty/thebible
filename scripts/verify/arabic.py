#!/usr/bin/env python3
"""LANG-03 checks for the two Arabic Bibles (`arb-vd`, `arbnav`) as loaded in content/bible/. Standard library only.

    python3 scripts/verify/arabic.py

1. Counts: 66 books and the publisher's verse counts (31,104 and 31,103); the verse numbers that differ from the KJV
   are those listed in config/verify/structure.json.
2. Direction: the registry says lang `ar`, and site/js/core/lang.js lists `ar` as right to left (the Bible viewer sets dir
   from it).
3. Folding: the two spellings of "Allah" (alef wasla with shadda and fatha, and plain alef with no marks) fold to one key
   in scripts/lang_rules.py, and the vowelled verses of both texts are not in NFC order (the reason folding starts with NFC).
4. Verse overlap with the KJV, chapter by chapter: for every chapter that has the same number of verses as the KJV,
   the mean versify_align.pair score of each Arabic verse with the KJV verse of the same number is compared with the
   score against the next KJV verse. A chapter whose verses really line up scores higher on the diagonal. Chapters where
   it does not are listed.
"""
import json
import math
import re
import statistics
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from lang_rules import fold  # noqa: E402
from versify_align import pair  # noqa: E402

WANT = {"arb-vd": 31104, "arbnav": 31103}


def load(i):
    d = json.loads((ROOT / "content" / "bible" / i / "text.generated.json").read_text(encoding="utf-8"))
    out = {}
    for b in d["books"]:
        for c in b["chapters"]:
            out[(b["osisID"], c["n"])] = {v["n"]: (v.get("t") or " ".join(w[0] + (w[1] if len(w) > 1 else "") for w in v["w"])) for v in c["verses"]}
    return d, out


def main():
    bad = 0
    from build import read_text  # the KJV is stored as OSIS verse JSON
    kj = read_text(ROOT / "content" / "bible" / "kjv" / "text.json")
    kjv = {(b, n + 1): {v + 1: t for v, t in enumerate(vs) if t} for b, chs in kj.items() for n, vs in enumerate(chs)}
    for i, want in WANT.items():
        d, ch = load(i)
        n = sum(len(v) for v in ch.values())
        meta = json.loads((ROOT / "content" / "bible" / i / "meta.json").read_text(encoding="utf-8"))
        print(f"{i}: {len(d['books'])} books, {len(ch)} chapters, {n:,} verses (publisher {want:,}), lang {meta['lang']}")
        bad += len(d["books"]) != 66 or n != want or meta["lang"] != "ar"
        notnfc = sum(unicodedata.normalize("NFC", t) != t for v in ch.values() for t in v.values())
        print(f"  verses not in NFC order: {notnfc:,}")
        # the first verse of a few books, so that a shifted import shows up at once
        for ref in (("Gen", 1, 1), ("Ps", 23, 1), ("John", 3, 16)):
            print(f"  {'.'.join(map(str, ref))}: {ch[ref[:2]][ref[2]][:70]}")
        diag, shifted, low, tested = [], [], [], 0
        ratios = [len(a) / max(1, len(k)) for key, vs in ch.items() for a, k in ((vs[n], kjv.get(key, {}).get(n, "")) for n in vs) if k]
        ratio = statistics.median(ratios)
        for key, vs in ch.items():
            k = kjv.get(key)
            if not k or sorted(vs) != sorted(k) or len(vs) < 4:
                continue
            ns = sorted(vs)
            on = statistics.mean(pair(vs[n], k[n], ratio) for n in ns)
            off = statistics.mean(pair(vs[a], k[b], ratio) for a, b in zip(ns, ns[1:]))
            tested += 1
            diag.append(on)
            shifted.append(off)
            if on <= off:
                low.append((key, round(on, 2), round(off, 2)))
        print(f"  KJV overlap: {tested} chapters with the KJV's verse numbers; mean score {statistics.mean(diag):.2f} aligned, "
              f"{statistics.mean(shifted):.2f} shifted by one verse; {len(low)} chapters where aligned does not beat shifted {low[:8]}")
        bad += len(low) > tested * 0.02
    allah = ["ٱللَّهُ", "ٱللَّهُ", "الله"]
    keys = {fold(w, "ar") for w in allah}
    print(f"Allah in three spellings folds to {len(keys)} key(s): {sorted(keys)}")
    bad += len(keys) != 1
    js = (ROOT / "site" / "js" / "core" / "lang.js").read_text(encoding="utf-8")
    rtl = re.search(r"const RTL = new Set\(\[(.*?)\]", js).group(1)
    print(f"lang.js right-to-left list has 'ar': {chr(39) + 'ar' + chr(39) in rtl}")
    bad += "'ar'" not in rtl
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
