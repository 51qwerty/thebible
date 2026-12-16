#!/usr/bin/env python3
"""Check content/original/byz against sources/byzantine/ (standard library only; one book at a time).

    python3 scripts/verify/byz.py

For every verse of both raw files (accented text, and the Strong's/parsing text): the verse exists in the built text and
nothing else does; the built words, with accents and marks removed, are the raw accented words; where the verse is tagged,
the Strong's numbers and morphology codes equal those of the Strong's file word for word, and its unaccented words equal
the accented ones. Reports verse, word, tagged-word and untagged-verse counts. Exit 1 on any difference.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import import_byzantine as ib  # noqa: E402


def bare(s):
    s = unicodedata.normalize("NFD", s.lower().replace("ς", "σ"))
    return re.sub(r"[^α-ωa-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def raw_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {(int(r["chapter"]), int(r["verse"])): r["text"] for r in csv.DictReader(f)}


def main():
    data = json.loads((ROOT / "content/original/byz/text.json").read_text(encoding="utf-8"))
    built = {b["osisID"]: {(c["n"], v["n"]): v["w"] for c in b["chapters"] for v in c["verses"]} for b in data["books"]}
    bad, verses, words, tagged_words, untagged, empties = [], 0, 0, 0, 0, 0
    for osis, code in ib.BOOKS.items():
        acc = raw_rows(ib.RAW / "accented/no-variants" / f"{code}.csv")
        tag = raw_rows(ib.RAW / "strongs/with-parsing" / f"{code}.csv")
        have = built.get(osis, {})
        if set(have) != set(acc):
            bad.append(f"{osis}: verses differ (built {len(have)}, raw {len(acc)})")
        if set(tag) - set(acc):
            bad.append(f"{osis}: Strong's file has verses the accented file lacks: {sorted(set(tag) - set(acc))[:5]}")
        for key, text in acc.items():
            verses += 1
            toks = have.get(key)
            if toks is None:
                continue
            raw_words = text.split()
            words += len(raw_words)
            if not raw_words:  # a verse the Majority text omits: empty in both raw files, kept empty
                empties += 1
                if tag.get(key, "").strip() or toks:
                    bad.append(f"{osis} {key}: empty in the accented file but not elsewhere")
                continue
            if len(toks) != len(raw_words):
                bad.append(f"{osis} {key}: {len(toks)} built words, {len(raw_words)} raw")
                continue
            if "".join(t[0] + t[1] for t in toks) != "".join(raw_words):
                bad.append(f"{osis} {key}: built characters differ from the accented file")
            tg = ib.tagged(tag.get(key, ""))
            if not toks or len(toks[0]) < 3:
                untagged += 1
                if len(tg) == len(raw_words):
                    bad.append(f"{osis} {key}: left untagged although the counts agree")
                continue
            if len(tg) != len(toks):
                bad.append(f"{osis} {key}: tagged but the Strong's file has {len(tg)} words")
                continue
            for i, (t, g) in enumerate(zip(toks, tg)):
                tagged_words += 1
                if t[2] != " ".join(g[1]) or t[3] != " ".join(g[2]):
                    bad.append(f"{osis} {key} word {i + 1}: tags {t[2:]} vs raw {g[1:]}")
                if g[0] and bare(g[0]) != bare(t[0]):
                    bad.append(f"{osis} {key} word {i + 1}: {t[0]!r} is not the Strong's file word {g[0]!r}")
    print(f"byz: {verses} verses, {words} words, {tagged_words} tagged words, {untagged} untagged verses, {empties} verses empty in the source, {len(bad)} failures")
    for b in bad[:30]:
        print("  FAIL", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
