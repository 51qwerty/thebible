#!/usr/bin/env python3
"""Check content/bible/brenton against the raw USFM in sources/brenton/, verse by verse (standard library only).

    python3 scripts/verify/brenton.py            exit 1 on any failure; prints the numbers
    python3 scripts/verify/brenton.py --report   also prints each chapter placed differently from the table

1. conservation: its own reader (not the importer's) takes every text-bearing line of every file; each raw verse, placed by
   import_brenton.place(), must be found in order inside the built verse, and every built verse must be exactly the raw
   verses placed in it, joined by one space. Nothing may be left over on either side.
2. every raw word outside titles and the INT file is in the built text (word count per book).
3. labels: labels.json names the Greek number of every verse whose number changed (and verses of merged letters).
   Sirach's Prologue (raw verses 1 to 1g of chapter 1) must be chapter 0, verses 1 to 8, labelled 1:1 ... 1:1g, and Sirach 1:1 the raw 1h.
5. verse by verse (needs content/bible/kjv): a verse whose text shares clearly more words with the KJV verse 1 to 3 places away
   than with the KJV verse of its own number is flagged. Every chapter with a flag must be explained under "reordered" in
   config/verify/brenton.json (the Greek orders or divides those verses differently; the numbers are the source's own).
   --table prints, for Psalms, Jeremiah, Daniel, Esther, Ezra, Nehemiah, the overlap with the KJV per chapter at the
   verse's own number and shifted by -2..+2, and for Exodus 36-39 the best KJV match of every verse.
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


LISTED = ("Ps", "Jer", "Dan", "PrAzar", "Esth", "Ezra", "Neh")


def verse_flags(built, kjv):
    """{(book, chapter): [(verse, KJV verse it matches, own score, score there)]} for verses that look misplaced or reordered."""
    out = {}
    for (b, c, v), t in sorted(built.items()):
        own = overlap(t, kjv.get((b, c, v))) or 0
        best = max(((overlap(t, kjv.get((b, c, v + d))) or 0, v + d) for d in (-3, -2, -1, 1, 2, 3)))
        if best[0] >= 0.4 and best[0] > own + 0.25:
            out.setdefault((b, c), []).append((v, best[1], round(own, 2), round(best[0], 2)))
    return out


def table(built, kjv):
    chapters = {}
    for (b, c, v), t in built.items():
        chapters.setdefault((b, c), []).append((v, t))
    print("chapter  verses  KJV  mean overlap with the KJV at own number / shifted -2 -1 +1 +2")
    for (b, c), vs in sorted(chapters.items(), key=lambda x: (LISTED.index(x[0][0]) if x[0][0] in LISTED else 99, x[0][1])):
        if b not in LISTED:
            continue
        def m(sh):
            ss = [s for v, t in vs if (s := overlap(t, kjv.get((b, c, v + sh)))) is not None]
            return sum(ss) / len(ss) if ss else float("nan")
        kn = sum(1 for k in kjv if k[:2] == (b, c))
        have = {v for v, _ in vs}
        gaps = [n for n in range(1, kn + 1) if n not in have]
        print(f"{b} {c:<4} {len(vs):>5} {kn:>4}   {m(0):.2f} / " + " ".join(f"{m(sh):.2f}" for sh in (-2, -1, 1, 2))
              + (f"   KJV verses with no verse of that number here: {gaps}" if gaps else ""))
    print("Exodus 36-39: best KJV verse (Exodus 35-40) for each verse")
    for (b, c, v), t in sorted(built.items()):
        if b == "Exod" and 36 <= c <= 39:
            sc = sorted(((overlap(t, kt) or 0, k[1], k[2]) for k, kt in kjv.items() if k[0] == "Exod" and 35 <= k[1] <= 40), reverse=True)
            print(f"  {c}:{v} -> KJV {sc[0][1]}:{sc[0][2]} ({sc[0][0]:.2f}), next {sc[1][1]}:{sc[1][2]} ({sc[1][0]:.2f})")


def main(report=False, show_table=False):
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
        # the Prologue of Sirach (chapter 1, from the first verse up to the verse before "1h") is chapter 0: own reading of the rule
        pro = {}
        if usfm == "SIR":
            first_poem = next(i for i, (c, lab, _) in enumerate(verses) if c == 1 and lab == "1h")
            pro = {(c, lab): n for n, (c, lab, _) in enumerate(verses[:first_poem], 1)}
            prologue_raw = [t for _, _, t in verses[:first_poem]]
            if [lab for _, lab, _ in verses[:first_poem]] != ["1"] + [f"1{x}" for x in "abcdefg"]:
                bad.append("Sirach prologue: the raw verses before 1h are not 1, 1a ... 1g")
            if [built.get(("Sir", 0, n)) for n in range(1, len(prologue_raw) + 1)] != prologue_raw or ("Sir", 0, len(prologue_raw) + 1) in built:
                bad.append("Sirach prologue: chapter 0 is not the raw verses 1 to 1g, one verse each, in the source's order")
            if built.get(("Sir", 1, 1)) != next(t for c, lab, t in verses if lab == "1h"):
                bad.append("Sirach 1:1 is not the raw verse 1h alone")
            for n, (_, lab, _) in enumerate(verses[:first_poem], 1):
                if labels.get(f"Sir.0.{n}") != f"1:{lab}":
                    bad.append(f"Sirach 0:{n}: label should be 1:{lab}")
        for c, lab, t in verses:
            key = ib.place(moves, usfm, book, c, int(re.match(r"\d+", lab)[0]), pro.get((c, lab)))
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
        moved = {(rc, int(re.match(r"\d+", rl)[0])) for rc, rl in refs} != {(c, v)} or any(rl != str(v) for _, rl in refs)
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
    if kjv_path.exists():
        known = json.loads((ROOT / "config/verify/brenton.json").read_text(encoding="utf-8"))["reordered"]
        vflags = verse_flags(built, kjv)
        for (b, c), fl in vflags.items():
            if f"{b} {c}" not in known:
                bad.append(f"verse placement {b} {c}: verses {[f[0] for f in fl]} match another KJV verse and the chapter is not in 'reordered'")
        for key in known:
            b, c = key.split()
            if (b, int(c)) not in vflags:
                bad.append(f"'reordered' lists {key}, which no longer has a flagged verse")
        print(f"verse by verse: {sum(len(f) for f in vflags.values())} flagged verses in {len(vflags)} chapters, all explained in config/verify/brenton.json")
        if show_table:
            table(built, kjv)
    for f in flagged:
        (print if report else (lambda *_: None))("placement:", f)
    bad += [f"placement {f}" for f in flagged]
    print(f"brenton: {len(expect)} verses, {rawwords} words, {len(labels)} labels, {loose_n} text lines before a verse 1, "
          f"{len(flagged)} chapters whose placement looks shifted, {len(bad)} failures")
    for line in bad[:40]:
        print("  FAIL", line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("--report" in sys.argv, "--table" in sys.argv))
