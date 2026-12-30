#!/usr/bin/env python3
"""Compare the collections of config/gutenberg-collections.json with their Gutenberg files, using a separate reader
(a stream of html.parser events, not the importer's tree).

Each entry's blocks must be found in the file, in order, ignoring white space and asterisks (footnotes anywhere in it).
Whatever the file has between two blocks of one volume must be headings, title lines or page numbers; anything else
is listed and counted. References must be real verses.

    python3 scripts/verify/gutenberg_collections.py [-v]
"""
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "gutenberg-sermons"
MARKS = set("\u2666\u2660\u2665\u2663\u2b58")
SKIP = {"tnote", "tn_blk", "tei-pb", "pagenum", "indexpageno", "pg-boilerplate"}
VOID = {"br", "hr", "img", "col", "meta", "link", "input"}


class Stream(HTMLParser):
    """The text a file shows; headings apart too."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.headings, self.open = [], [], []  # open: [tag, hidden]
        self.anchor = self.head = None
        self.aside = False
        self.notes, self.para = [], 0  # footnotes printed at the back of the book

    def hidden(self):
        return any(h for _, h in self.open)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in VOID:
            return
        if tag in ("p", "tr", "td", "li") and self.open and self.open[-1][0] == tag:
            self.open.pop()
        if tag == "p":
            self.para = len(self.text)
        hide = tag in ("head", "script", "style") or bool(SKIP & set((a.get("class") or "").split()))
        if tag == "td" and (a.get("class") or "").startswith("ft_"):
            self.open.append(["ft", False])
        self.open.append([tag, hide])
        if re.fullmatch(r"h[1-6]", tag):
            self.head = []
        if tag == "a":
            self.anchor = [a.get("href", ""), len(self.text)]

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor:
            href, at = self.anchor
            label = "".join(self.text[at:]).strip()
            m = re.fullmatch(r"#(?:note_|fn_)(\d+)", href)
            if href.startswith("#citation") and not "".join(self.text[self.para:at]).strip():  # a footnote at the back
                self.notes.extend(self.text[at:])
                del self.text[at:]
                self.aside = True
            if label and set(label) <= MARKS:
                del self.text[at:]
            elif m and label.isascii() and label.isdigit() and not (self.open and "ft_nmbr" in self.open[-1]):
                self.text[at:] = [f"[{m[1]}]"]
            self.anchor = None
        if tag == "p":
            self.aside = False
        if re.fullmatch(r"h[1-6]", tag) and self.head is not None:
            self.headings.append("".join(self.head))
            self.head = None
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i][0] == tag:
                del self.open[i - 1 if tag == "td" and i and self.open[i - 1][0] == "ft" else i:]
                return

    def handle_data(self, data):
        if not self.hidden():
            if self.aside or any(t in ("dt", "dd", "ft") for t, _ in self.open):
                self.notes.append(data)
                return
            self.text.append(data)
            if self.head is not None:
                self.head.append(data)


def flat(s):
    return re.sub(r"[\s*\u2217]+", "", s)


def key(s):
    return re.sub(r"[\W_]+", "", re.sub(r"\[\w+\]", "", s)).casefold()


def main(verbose=False):
    cfg = json.loads((ROOT / "config" / "gutenberg-collections.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(ROOT / "scripts"))
    from checks import kjv_counts
    verses = {f"{b}.{c}.{v}" for (b, c), n in kjv_counts().items() for v in range(1, n + 1)}
    bad, total, files = [], 0, {}
    for sid, work in cfg["works"].items():
        for vol, part in enumerate(work["parts"], 1):
            n = part["ebook"]
            if n not in files:
                reader = Stream()
                reader.feed((RAW / f"pg{n}-images.html").read_text(encoding="utf-8-sig"))
                files[n] = (flat("".join(reader.text)), flat("".join(reader.notes)), sorted({flat(h) for h in reader.headings} - {""}, key=len, reverse=True))
            text, aside, headings = files[n]
            sermons = json.loads((ROOT / "content" / "sermon" / sid / f"vol-{vol:02d}.json").read_text(encoding="utf-8"))["sermons"]
            pos = first = None
            held, left = 0, []
            for i, s in enumerate(sermons):
                total += 1
                for o in s["osis"]:
                    if not all(x in verses for x in o.split("-")):
                        bad.append(f"{sid} {s['id']}: no such verse {o}")
                for b in s["blocks"]:
                    note = re.match(r"(\[\d+\]|\{\d+\}) ", b[-1])
                    want = flat(b[-1][len(note[0]):] if note else b[-1])
                    if not note and want in aside and (pos is None or text.find(want, pos) != pos):
                        if want in aside and (len(want) > 40 or text.find(want, pos or 0) < 0):
                            held += len(want)  # a later paragraph of a footnote
                            continue
                    if note:
                        if want not in text and want not in aside and flat(b[-1]) not in aside:
                            bad.append(f"{sid} {s['id']}: footnote not in the file: {b[-1][:60]!r}")
                        held += len(want)
                        continue
                    if pos is None:  # the first block of a part: find it with the block after it, past any contents list
                        two = [flat(x[-1]) for x in s["blocks"] if not re.match(r"\[\d+\] ", x[-1])][:2]
                        start = text.find(two[-1])
                        pos = first = text.rfind(two[0], 0, start + len(two[-1]) if len(two) == 1 else start) if start >= 0 else -1
                        if pos < 0:
                            pos = first = 0
                    at = text.find(want, pos)
                    if at < 0 and "\n" in b[-1] and Counter(text[pos:pos + len(want)]) == Counter(want):
                        print(f"  note: {sid} vol {vol} {s['id']}: columns set side by side, same characters read across")
                        at = pos
                        pos, held = at + len(want), held + len(want)
                        continue
                    if at < 0:
                        if not (want.startswith("\u00b9") and want in text):  # a footnote printed in place in the print
                            bad.append(f"{sid} vol {vol} {s['id']}: not in the file, or out of order: {b[-1][:80]!r}")
                        continue
                    if at > pos:
                        left.append((s, text[pos:at]))
                    pos = at + len(want)
                    held += len(want)
            odd = []
            for s, gap in left:
                rest = re.sub(r"\[pg\w+\]", "", gap)
                for h in headings:
                    rest = rest.replace(h, "")
                if key(rest) and key(rest) not in key(s["title"]) and key(s["title"]) not in key(rest):
                    odd.append((s["id"], rest))
            print(f"  {sid} vol {vol} pg{n}: {len(sermons)} entries, {held:,} characters matched; "
                  f"not accounted for between blocks: {sum(len(g) for _, g in odd):,} characters in {len(odd)} places")
            if verbose:
                for i, rest in odd[:12]:
                    print(f"      {i}: {rest[:150]!r}")
    for b in bad[:None if verbose else 30]:
        print("  FAIL", b)
    print(f"{total} entries; {len(bad)} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("-v" in sys.argv))
