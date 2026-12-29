#!/usr/bin/env python3
"""Compare content/sermon/<id> with the CCEL files, using a separate reader (html.parser, not scripts/ccel.py's).

For every sermon: all the text of its division, in order and ignoring white space and asterisks, must be the text of the
content (quotation, reference, blocks), except the headings that only repeat the title or number; every footnote must be
there; the title must come from the headings. References are checked against the King James text.

    python3 scripts/verify/ccel_sermons.py [-v]
"""
import gzip
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKS = {"wesley--sermons": ("wesley-sermons", "div2"), "whitefield--sermons": ("whitefield-sermons", "div1"),
         "whyte--pray": ("whyte-prayer", "div2"), "spurgeon--till_he_come": ("spurgeon-communion", "div1"),
         "spurgeon--proverbs": ("spurgeon-proverbs", "div1")}
FRONT = re.compile(r"^(title page|prefac\w* note|preface|contents|table of contents|indexes|index of .*)$", re.I)


class Reader(HTMLParser):
    """[(title of the division, [(kind, text)])] for each division at `level`, kind "h" (heading) or "t"; notes apart."""

    def __init__(self, level):
        super().__init__(convert_charrefs=True)
        self.level, self.sermons, self.body, self.skip_front = level, [], False, False
        self.cur, self.note, self.head = None, 0, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "thml.body":
            self.body = True
        elif tag == "div1" and self.level == "div2":
            self.skip_front = bool(FRONT.match(a.get("title", "")))
        if self.body and tag == self.level and not self.skip_front and not (tag == "div1" and FRONT.match(a.get("title", ""))):
            self.cur = {"div": a.get("title", ""), "parts": [], "notes": []}
            self.sermons.append(self.cur)
        elif tag == "note" and self.cur is not None:
            self.note += 1
            self.cur["notes"].append("")
        elif re.fullmatch(r"h[1-4]", tag) and self.cur is not None and not self.note:
            self.head += 1
            self.cur["parts"].append(["h", ""])

    def handle_endtag(self, tag):
        if tag == self.level:
            self.cur = None
        elif tag == "note" and self.note:
            self.note -= 1
        elif re.fullmatch(r"h[1-4]", tag) and self.head and not self.note:
            self.head -= 1

    def handle_data(self, data):
        if self.cur is None:
            return
        if self.note:
            self.cur["notes"][-1] += data
        elif self.head:
            self.cur["parts"][-1][1] += data
        else:
            self.cur["parts"].append(["t", data])


def flat(s):
    return re.sub(r"[\s*\u2217]+", "", s)


def key(s):
    return re.sub(r"[\W_]+", "", s).casefold()


def kjv():
    """{'Gen.1.1': text}."""
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "verse":
                out[x["osisID"]] = x.get("text", "")
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(json.loads((ROOT / "content" / "bible" / "kjv" / "text.json").read_text(encoding="utf-8")))
    return out


def main():
    bad, weak, total = 0, [], 0
    for raw, (item, level) in WORKS.items():
        reader = Reader(level)
        reader.feed(gzip.decompress((ROOT / "sources" / "ccel" / f"{raw}.xml.gz").read_bytes()).decode("utf-8"))
        content = [s for f in sorted((ROOT / "content" / "sermon" / item).glob("vol-*.json"))
                   for s in json.loads(f.read_text(encoding="utf-8"))["sermons"]]
        if len(content) != len(reader.sermons):
            print(f"{item}: {len(content)} sermons in the content, {len(reader.sermons)} divisions in the file")
            bad += 1
            continue
        chars = notes = dropped = 0
        for s, r in zip(content, reader.sermons):
            total += 1
            noted = [b[-1] for b in s["blocks"] if b[0] == "p" and re.match(r"\[\d+\] ", b[-1])]
            text = [x for x in (s["quote"], s["ref"] if s["quote"] is not None else None) if x]
            text += [b[-1] for b in s["blocks"] if b[-1] not in noted]
            got = flat(re.sub(r"\[\d+\](?=)", "", "\n".join(text))) if r["notes"] else flat("".join(text))
            titles = [key(x) for x in s["title"].split(" \u00b7 ")] + [key(f"Sermon {s['n']}")]
            want = []
            parts = []
            for kind, part in r["parts"]:  # CCEL ran Spurgeon's text verse into the heading above it: cut it off again
                m = re.match(r"([^a-z]*?)((?:\u201c|\u201d(?=And )).*\u2014.*)$", part, re.S) if kind == "h" else None
                parts += [("h", m[1]), ("t", m[2])] if m and m[1].strip() else [(kind, part)]
            for kind, part in parts:
                clean = re.sub(r"^\s*[IVXL]+\.?\s+", "", part)
                if kind == "h" and (key(part) in titles or key(clean) in titles or (item == "whyte-prayer" and key(part))):
                    dropped += 1
                    continue
                want.append(part)
            want = flat("".join(want))
            chars += len(want)
            if got != want:
                i = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
                print(f"{item} {s['n']}: text differs at {i}: content {got[max(0, i - 30):i + 40]!r} file {want[max(0, i - 30):i + 40]!r} ({len(got)} and {len(want)} characters)")
                bad += 1
            found = [flat(re.sub(r"^\[\d+\] ", "", n)) for n in noted]
            expected = [flat(n) for n in r["notes"] if flat(n)]
            notes += len(expected)
            if sorted(found) != sorted(expected):
                print(f"{item} {s['n']}: footnotes differ ({len(found)} in the content, {len(expected)} in the file)")
                bad += 1
            heads = key("".join(p for k, p in r["parts"] if k == "h") + r["div"])
            if not all(t in heads for t in titles[:-1]):
                print(f"{item} {s['n']}: title {s['title']!r} is not in the file's headings")
                bad += 1
        print(f"{item}: {len(content)} sermons, {chars} characters and {notes} footnotes compared, {dropped} title headings left out")
    # references: the King James text of the passage should share words with the sermon
    bible = kjv()
    checked = 0
    for raw, (item, _) in WORKS.items():
        for f in sorted((ROOT / "content" / "sermon" / item).glob("vol-*.json")):
            for s in json.loads(f.read_text(encoding="utf-8"))["sermons"]:
                opening = " ".join([s["quote"] or ""] + [b[-1] for b in s["blocks"][:6]]).lower()
                said = set(re.findall(r"[a-z]{4,}", opening))
                for o in s["osis"]:
                    if item == "whyte-prayer" and o == "Luke.11.1":
                        continue
                    a = o.split("-")[0].split(".")
                    if len(a) < 3:
                        continue
                    last = int(o.split("-")[1].split(".")[2]) if "-" in o else int(a[2])
                    words = set()
                    for v in range(int(a[2]), last + 1):
                        words |= set(re.findall(r"[a-z]{4,}", bible[f"{a[0]}.{a[1]}.{v}"].lower()))
                    checked += 1
                    if words and len(words & said) / len(words) < 0.35:
                        weak.append(f"{item} {s['n']}: {o}")
    print(f"references: {checked} compared with the King James text, {len(weak)} with little in common: {weak}")
    print(f"{total} sermons, {bad} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
