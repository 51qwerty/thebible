"""Report chapters whose verse counts still differ from the KJV after versification.

    python3 scripts/versify_check.py [text-id ...]      (default: danish bkr swedish karoli)

Output per text: the scheme used, the number of differing chapters, and each one as book chapter: has/KJV.
Differences of 1-2 verses are often real (a text that omits or adds a verse, or splits one), so each line is a
lead for a human to check against the text's own edition, not an error.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import read_text  # noqa: E402
from versify import SCHEMES, kjv_counts, overrides_for, to_english  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def check(tid, schemes=None):
    d = ROOT / "content" / "bible" / tid
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    books = read_text(d / meta.get("file", "text.json"))
    out = {}
    for scheme in schemes or [meta.get("versification")]:
        conv = to_english(books, scheme, overrides_for(tid, books))[0] if scheme else books
        counts = kjv_counts()
        out[scheme] = [(b, c, len(ch), counts[(b, c)]) for b, chs in conv.items()
                       for c, ch in enumerate(chs, 1) if (b, c) in counts and len(ch) != counts[(b, c)]]
    return out


if __name__ == "__main__":
    for tid in sys.argv[1:] or ["danish", "bkr", "swedish", "karoli"]:
        for scheme, bad in check(tid, [None, *SCHEMES, "org+vul"]).items():
            print(f"{tid:10} scheme={scheme or 'none':4} differing chapters: {len(bad)}")
            if scheme == json.loads((ROOT / "content/bible" / tid / "meta.json").read_text()).get("versification"):
                for b, c, have, want in bad:
                    print(f"    {b} {c}: {have} verses, KJV {want}")
