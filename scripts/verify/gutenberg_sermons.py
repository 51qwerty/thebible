#!/usr/bin/env python3
"""Compare content/sermon/<id> with the Gutenberg files, using a separate reader (regular expressions, not the importer's
HTML tree).

For every book: each block of each sermon must be found in the file, in order, ignoring white space and asterisks.
Whatever the file has between two blocks must be a heading, a heading with its title line, or a footnote mark's own
text; anything else is listed and fails the check. Footnotes must be in the file. References must be real verses.

    python3 scripts/verify/gutenberg_sermons.py [-v]
"""
import gzip
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "gutenberg-sermons"


def flat(s):
    return re.sub(r"[\s*\u2217]+", "", s)


def side_by_side(row):
    """A table row whose cells have line breaks is read across, line by line, as the page shows it."""
    cells = [re.sub(r"\n", " ", c).split("\0") for c in (re.sub(r"<br\s*/?>", "\0", c) for c in re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", row[0]))]
    if not any(len(c) > 1 for c in cells):
        return row[0]
    return "".join(c[i] for i in range(max(map(len, cells))) for c in cells if i < len(c))


def visible(fragment):
    """The text a fragment of the file shows, without page numbers."""
    s = re.sub(r"(?s)<!--.*?-->|<(script|style|head)\b.*?</\1>", "", fragment)
    s = re.sub(r'(?s)<span[^>]*class="(?:pagenum|indexpageno)"[^>]*>.*?</span>', "", s)
    s = re.sub(r"(?s)<tr\b.*?</tr>", side_by_side, s)
    return flat(html.unescape(re.sub(r"<[^>]*>", "", s)))


def kjv():
    out = set()

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "verse":
                return
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    sys.path.insert(0, str(ROOT / "scripts"))
    from checks import kjv_counts
    for (b, c), n in kjv_counts().items():
        out.update(f"{b}.{c}.{v}" for v in range(1, n + 1))
    return out


def main(verbose=False):
    cfg = json.loads((ROOT / "config" / "gutenberg-sermons.json").read_text(encoding="utf-8"))
    verses, bad, total = kjv(), [], 0
    for sid, work in cfg["works"].items():
        for vol, n in enumerate(work["ebooks"], 1):
            data = (RAW / f"pg{n}-images.html").read_text(encoding="utf-8-sig")
            body = data[data.index("</header>") if "</header>" in data else 0:]
            text = visible(body)
            headings = [visible(m) for m in re.findall(r"(?s)<h[1-6]\b.*?</h[1-6]>", body)]
            sermons = json.loads((ROOT / "content" / "sermon" / sid / f"vol-{vol:02d}.json").read_text(encoding="utf-8"))["sermons"]
            pos, held, gaps, first = None, 0, [], 0
            for s in sermons:
                total += 1
                if not s["blocks"]:
                    bad.append(f"{sid} {s['id']}: no text")
                for o in s["osis"]:
                    if not all(x in verses for x in o.split("-")):
                        bad.append(f"{sid} {s['id']}: no such verse {o}")
                for b in s["blocks"]:
                    note = re.match(r"\[\w+\]\s", b[-1])
                    want = flat(b[-1])
                    if note and text.find(want, pos or 0) != (pos or 0) and want in text:
                        continue  # a footnote, given after its paragraph
                    if pos is None:  # a first heading also stands in the contents: take its last place before the next block
                        nxt = text.find(flat(s["blocks"][1][-1])) if len(s["blocks"]) > 1 else -1
                        first = pos = text.rfind(want, 0, nxt) if nxt >= 0 else text.find(want)
                        if pos < 0:
                            bad.append(f"{sid} {s['id']}: not in the file: {b[-1][:60]!r}")
                            pos = 0
                        start = pos
                    at = text.find(want, pos)
                    if at < 0:
                        bad.append(f"{sid} {s['id']}: not in the file, or out of order: {b[-1][:60]!r}")
                        continue
                    if at > pos:
                        gaps.append((s["id"], text[pos:at]))
                    pos = at + len(want)
                    held += len(want)
            left = []
            for sid_n, gap in gaps:  # take the headings out of each gap; a title line may remain
                rest = gap
                for h in sorted(headings, key=len, reverse=True):
                    if h:
                        rest = rest.replace(h, "")
                title = flat(sermons[int(sid_n) - int(sermons[0]["id"])]["title"]).casefold()
                if rest and re.sub(r"[\W_]", "", re.sub(r"\[\w+\]", "", rest).casefold()) != re.sub(r"[\W_]", "", title):
                    left.append((sid_n, rest))
            omitted = sum(len(g) for _, g in left)
            print(f"  {sid} pg{n}: {len(sermons)} sermons, {held:,} characters matched; before the first {first:,}, "
                  f"after the last {len(text) - (pos or 0):,}; unexplained {omitted:,}")
            for sid_n, rest in left:
                (bad if len(rest) > 0 else []).append(f"{sid} {sid_n}: in the file but not in the content: {rest[:100]!r}")
    for b in bad if verbose else bad[:60]:
        print("  FAIL", b)
    print(f"{total} sermons; {len(bad)} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("-v" in sys.argv))
