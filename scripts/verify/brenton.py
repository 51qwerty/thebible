#!/usr/bin/env python3
"""Check content/bible/brenton against the raw USFM in sources/brenton/, verse by verse (standard library only).

    python3 scripts/verify/brenton.py            exit 1 on any failure; prints the numbers
    python3 scripts/verify/brenton.py --report   also prints each chapter placed differently from the table

1. conservation: its own reader (not the importer's) takes every text-bearing line of every file; each raw verse, placed by
   import_brenton.place(), must be found in order inside the built verse, and every built verse must be exactly the raw
   verses placed in it, joined by one space. Nothing may be left over on either side.
2. every raw word outside titles and the INT file is in the built text (word count per book).
3. labels: labels.json names the Greek number of every verse whose number changed (and verses of merged letters).
4. placement (needs content/bible/kjv): per chapter moved by the importer, the mean word overlap with the KJV verse at
   the placed number must not be beaten by the overlap at the verse's own number or its neighbours by a clear margin.
"""
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import import_brenton as ib  # noqa: E402
import versify  # noqa: E402
from canon import USFM_TO_OSIS  # noqa: E402

STOP = set("the and of to in a that he his for is i unto shall they with was it be not as but them have thou from by all which "
           "their me my thee on are upon were will said him had an or this lord ye out up so then there who thy hath your you "
           "we our if at no".split())
HEAD = ("id", "h", "toc1", "toc2", "toc3", "mt1", "mt2", "b", "nb", "is1", "ip", "im", "ib")


def raw_verses(path):
    """Independent reader: [(chapter, label, text)], plus words found outside any verse."""
    book, chap, cur, out, loose = None, 0, None, [], []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"\\(\w+)\*?\s?(.*)", line.rstrip())
        if not m:
            continue
        mk, rest = m[1], m[2]
        if mk == "id":
            book = rest.split()[0]
        elif mk == "c":
            chap, cur = int(rest), None
        elif mk == "v":
            mm = re.match(r"(\S+)\s*(.*)", rest)
            cur = [chap, mm[1], mm[2]]
            out.append(cur)
        elif mk not in HEAD and rest.strip():
            if cur:
                cur[2] += " " + rest
            elif mk != "d":
                loose.append((chap, rest))
    norm = lambda s: re.sub(r"\s+", " ", re.sub(r"\\[a-z0-9]+\*?", "", s)).strip()  # noqa: E731
    return book, [(c, lab, norm(t)) for c, lab, t in out if norm(t)], loose


def words(s):
    return {w for w in re.findall(r"[a-z]+", (s or "").lower()) if w not in STOP and len(w) > 2}


def overlap(a, b):
    x, y = words(a), words(b)
    return len(x & y) / len(x | y) if x and y else None


def main(report=False):
    bad = []
    built = {}
    data = json.loads((ROOT / "content/bible/brenton/text.json").read_text(encoding="utf-8"))
    for b in data["books"]:
        for c in b["chapters"]:
            for v in c["verses"]:
                built[(b["osisID"], c["n"], v["n"])] = v["t"]
    labels = json.loads((ROOT / "content/bible/brenton/labels.json").read_text(encoding="utf-8"))
    moves = versify.table("lxx")
    expect, own, rawwords, loose_n = {}, {}, 0, 0
    for f in sorted(glob.glob(str(ROOT / "sources/brenton/*.usfm"))):
        usfm, verses, loose = raw_verses(Path(f))
        if usfm == "INT":
            continue
        loose_n += len(loose)
        for ch, rest in loose:  # text before verse 1 of a chapter: the importer puts it in front of that verse
            i = next(i for i, v in enumerate(verses) if v[0] == ch)
            lead = re.sub(r"\s+", " ", re.sub(r"\\[a-z0-9]+\*?", "", rest)).strip()
            verses[i] = (ch, verses[i][1], lead + " " + verses[i][2])
        book = USFM_TO_OSIS[usfm]
        for c, lab, t in verses:
            key = ib.place(moves, usfm, book, c, int(re.match(r"\d+", lab)[0]))
            expect.setdefault(key, []).append(t)
            own.setdefault(key, []).append((c, lab))
            rawwords += len(t.split())
    for k, parts in expect.items():
        if built.get(k) != " ".join(parts):
            bad.append(f"verse {k}: built text is not the raw verses placed in it")
    for k in built:
        if k not in expect:
            bad.append(f"verse {k}: built but not in the raw files")
    got = sum(len(t.split()) for t in built.values())
    if got != rawwords:
        bad.append(f"word count: raw {rawwords}, built {got}")
    for (b, c, v), refs in own.items():
        moved = {(rc, int(re.match(r"\d+", rl)[0])) for rc, rl in refs} != {(c, v)}
        if moved != (f"{b}.{c}.{v}" in labels):
            bad.append(f"label for {b}.{c}.{v}: {'missing' if moved else 'not needed'}")
    kjv_path = ROOT / "content/bible/kjv/text.json"
    flagged = []
    allowed = json.loads((ROOT / "config/verify/brenton.json").read_text(encoding="utf-8"))["unresolved"]
    if kjv_path.exists():
        from build import read_text  # noqa: E402
        kjv = {(b, c, v): t for b, chs in read_text(kjv_path).items() for c, ch in enumerate(chs, 1)
               for v, t in enumerate(ch, 1) if t}
        chapters = {}
        for (b, c, v), t in built.items():
            chapters.setdefault((b, c), []).append((v, t))
        for (b, c), vs in chapters.items():
            if (b, c, 1) not in kjv:
                continue
            s0 = [s for v, t in vs if (s := overlap(t, kjv.get((b, c, v)))) is not None]
            best = {}
            for sh in (-2, -1, 1, 2):
                ss = [s for v, t in vs if (s := overlap(t, kjv.get((b, c, v + sh)))) is not None]
                best[sh] = sum(ss) / len(ss) if ss else 0
            m0 = sum(s0) / len(s0) if s0 else 0
            sh = max(best, key=best.get)
            if f"{b} {c}" not in allowed and best[sh] > m0 * 1.3 + 0.01 and len(vs) >= 5:
                flagged.append(f"{b} {c}: overlap with KJV {m0:.2f} at own numbers, {best[sh]:.2f} shifted by {sh:+d}")
    for f in flagged:
        (print if report else (lambda *_: None))("placement:", f)
    bad += [f"placement {f}" for f in flagged]
    print(f"brenton: {len(expect)} verses, {rawwords} words, {len(labels)} labels, {loose_n} text lines before a verse 1, "
          f"{len(flagged)} chapters whose placement looks shifted, {len(bad)} failures")
    for line in bad[:40]:
        print("  FAIL", line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("--report" in sys.argv))
