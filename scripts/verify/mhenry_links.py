#!/usr/bin/env python3
"""Check the Bible links inserted into Matthew Henry (scripts/commentary.py link_refs). Standard library only.

    python3 scripts/verify/mhenry_links.py [--sample N] [--seed S] [--no-raw]

1. no change of text: the commentary is rebuilt from sources/mhenry/ with link_refs switched off, and every entry of
   content/commentary/mhenry is compared with it after each {Book.c.v|label} is replaced by its label. Equal text, every chapter,
   or the number of differences (reported, whitespace-only differences counted apart) and exit 1.
2. every link, over the whole commentary: the verse (or chapter) exists in KJV numbering; a label that names a book and chapter
   ("Ro 10:17") names those of its target; a label that is only numbers follows a link of the same book in the same run.
3. a seeded random sample of N links (default 300) printed with their surrounding words, for reading by a person; the checks
   of 2 are counted for the sample and an error rate given.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import commentary  # noqa: E402
import sword  # noqa: E402
from versify import kjv_counts  # noqa: E402

LINK = re.compile(r"\{([A-Za-z0-9]+)\.(\d+)(?:\.(\d+))?(?:-(\d+))?\|([^{}]*)\}")


def unlink(text):
    return LINK.sub(lambda m: m.group(5), text)


def problems(book, c, v, end, label, previous, counts):
    out = []
    if (book, c) not in counts:
        out.append("chapter does not exist")
    elif v and v > counts[(book, c)] or end and end > counts[(book, c)]:
        out.append("verse does not exist")
    named = re.fullmatch(r"((?:[1-3] ?)?[A-Za-z][A-Za-z .]*?)\.?\s*(\d+)(?::(\d+))?.*", label.strip())
    if named:
        key = sword.BOOKS.get(sword._key(named.group(1)))
        if key != book:
            out.append(f"label book {named.group(1)!r} is {key}, link {book}")
        elif v and (int(named.group(2)), int(named.group(3) or 0)) != (c, v if named.group(3) else 0):
            out.append(f"label numbers {named.group(2)}:{named.group(3)} differ from link {c}:{v}")
        elif not v and int(named.group(2)) != c:
            out.append(f"label chapter {named.group(2)} differs from link {c}")
    else:
        digits = re.match(r"\s*(\d+)", label)
        if not previous or previous[0] != book:
            out.append("a bare number with no earlier link of the book in the run")
        elif digits and int(digits.group(1)) not in (v, c):
            out.append(f"label number {digits.group(1)} differs from link {c}:{v}")
    return out


def main():
    args = sys.argv[1:]
    sample = int(args[args.index("--sample") + 1]) if "--sample" in args else 300
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 1
    counts = kjv_counts()
    commentary.link_refs({})  # registers the spellings Henry uses (Jam, Jdg ...) in sword.BOOKS
    built = json.loads((ROOT / "content/commentary/mhenry/commentary.generated.json").read_text(encoding="utf-8"))
    failed = 0
    if "--no-raw" not in args:
        real = commentary.link_refs
        commentary.link_refs = lambda d, counts=None: (d, None)
        try:
            raw = commentary.mhenry_to_commentary(ROOT / "sources/mhenry")
        finally:
            commentary.link_refs = real
        diff = space = chapters = entries = 0
        for b, chs in built.items():
            if set(chs) != set(raw.get(b, {})):
                print(f"FAIL {b}: chapters differ")
                failed += 1
            for c, es in chs.items():
                chapters += 1
                ro = raw.get(b, {}).get(c, [])
                if len(es) != len(ro):
                    print(f"FAIL {b} {c}: {len(es)} entries, source {len(ro)}")
                    failed += 1
                    continue
                for e, r in zip(es, ro):
                    entries += 1
                    if unlink(e["text"]) != r["text"]:
                        if "".join(unlink(e["text"]).split()) == "".join(r["text"].split()):
                            space += 1
                        else:
                            diff += 1
                            if diff < 6:
                                print("DIFF", b, c, e.get("title"))
                    if {k: v for k, v in e.items() if k != "text"} != {k: v for k, v in r.items() if k != "text"}:
                        diff += 1
        del raw
        print(f"text: {chapters} chapters, {entries} entries compared with the source; {diff} differ in words, {space} only in spacing")
        failed += diff
    links, bad, allbad = [], 0, []
    for b, chs in built.items():
        for c, es in chs.items():
            for i, e in enumerate(es):
                text, prev = e["text"], None
                last_end = 0
                for m in LINK.finditer(text):
                    run = text[last_end:m.start()]
                    prev = prev if prev and re.fullmatch(r"\s*[;,]\s*", run) else None
                    book, ch = m.group(1), int(m.group(2))
                    v = int(m.group(3)) if m.group(3) else 0
                    end = int(m.group(4)) if m.group(4) else 0
                    p = problems(book, ch, v, end, m.group(5), prev, counts)
                    links.append((b, c, i, m.start(), p))
                    if p:
                        allbad.append((b, c, i, m.group(0), p))
                    prev = (book, ch)
                    last_end = m.end()
    print(f"links: {len(links)} in all, {len(allbad)} fail the checks (verse exists, label agrees with target)")
    for x in allbad[:15]:
        print("  ", x)
    random.seed(seed)
    pick = random.sample(links, min(sample, len(links)))
    nb = sum(1 for *_, p in pick if p)
    print(f"sample of {len(pick)} (seed {seed}): {nb} fail, error rate {nb / max(1, len(pick)):.2%}")
    for b, c, i, pos, p in pick[:40 if "--show" in args else 0]:
        t = built[b][c][i]["text"]
        print(f"  {b} {c}: ...{t[max(0, pos - 60):pos + 60]!r} {'<-- ' + '; '.join(p) if p else ''}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
