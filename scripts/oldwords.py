#!/usr/bin/env python3
"""Old words of the King James Version, verse by verse, from "Words Obsolete or Ambiguous" in the Oxford Helps.

The table is in content/guide/ccel-oxford-helps (scripts/ccel_guides.py) and is not changed. Each of its rows names a
word, passages and an explanation. The build (build_guide in scripts/build.py) looks for the word in the King James text
of each passage and writes where it stands, so that a tap on that word there can show the row. A row is used only where
the word is found in the verse the row names; the others are listed by

    python3 scripts/oldwords.py
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDE = "ccel-oxford-helps"
TITLE = "Words Obsolete or Ambiguous"
TEXTS = ["kjv", "kjv-ob"]  # the site's copies of the King James Version
BOOKS = {  # the table's own abbreviations
    "gen": "Gen", "ex": "Exod", "lev": "Lev", "num": "Num", "deut": "Deut", "josh": "Josh", "judg": "Judg",
    "1 sam": "1Sam", "2 sam": "2Sam", "1 kin": "1Kgs", "2 kin": "2Kgs", "1 chr": "1Chr", "1 chron": "1Chr", "2 chron": "2Chr",
    "ezra": "Ezra", "est": "Esth", "job": "Job", "ps": "Ps", "psal": "Ps", "prov": "Prov", "s of s": "Song", "is": "Isa", "jer": "Jer",
    "ezek": "Ezek", "dan": "Dan", "joel": "Joel", "amos": "Amos", "mic": "Mic", "nah": "Nah", "hag": "Hag", "mal": "Mal", "wisd": "Wis",
    "ecclus": "Sir", "1 macc": "1Macc", "2 esdras": "2Esd", "matt": "Matt", "mark": "Mark", "luke": "Luke", "john": "John",
    "acts": "Acts", "rom": "Rom", "1 cor": "1Cor", "2 cor": "2Cor", "gal": "Gal", "eph": "Eph", "phil": "Phil", "1 thess": "1Thess",
    "2 thess": "2Thess", "2 tim": "2Tim", "heb": "Heb", "1 pet": "1Pet", "2 pet": "2Pet", "rev": "Rev"}
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
# Letters the digital copy misread in a reference. The row is shown as it is; only the look-up reads it so.
MISREAD = {"Ps. 1 v. 15": "Ps. lv. 15", "Is. Iii. 12": "Is. lii. 12", "2 Kin. 2. 20": "2 Kin. ii. 20", "Job xii. 7": "Job xli. 7"}
REF = re.compile(r"(?:((?:[12]\s*)?(?:S\. of S|[A-Z][a-z]+))\.?\s*)?\b([ivxlc]+)\b\.?\s*((?:\d+)(?:\s*,\s*\d+)*)?")
WORD = re.compile(r"[a-z]+")
SMALL = {"to", "a", "be", "at", "with", "or", "of", "by", "see"}


def number(roman):
    n = [ROMAN[c] for c in roman]
    return sum(-a if any(b > a for b in n[i + 1:i + 2]) else a for i, a in enumerate(n))


def passages(text):
    """'1 Sam. xvii. 22; Acts xxi. 15.' -> [('1Sam', 17, 22), ('Acts', 21, 15)]; a chapter alone has verse None."""
    for wrong, right in MISREAD.items():
        text = text.replace(wrong, right)
    text = re.sub(r"\(\d\)", " ", text)
    text = re.sub(r"(?<=[a-z])\.?(?=[ivxlc]+\.?\s*\d)(?<=Ps|tt|ob)\.?", ". ", text)  # "Ps.li.17", "Matt.xii. 1", "Jobxxxii. 12"
    out, book = [], None
    for name, chapter, verses in REF.findall(text):
        if name:
            key = re.sub(r"^([12])\s*", r"\1 ", name.lower().replace(".", ""))
            book = BOOKS.get(key)
        if not book:
            continue
        for v in re.findall(r"\d+", verses) or [None]:
            out.append((book, number(chapter), int(v) if v else None))
    return out


def rows(guide):
    """(heading, passages as printed, explanation) of each row. A row of two cells goes on with the word above it."""
    page = next(p for p in guide["pages"] if p["title"] == TITLE)
    head = ""
    for block in page["blocks"]:
        for row in block[1] if block[0] == "table" else []:
            if row[0] == "Word.":
                continue
            if len(row) == 3 and not PASSAGE_FIRST.match(row[0]):
                head = row[0]
                yield head, row[1], row[2]
            else:
                cells = [c for c in row if c.strip()]
                if len(cells) == 2:
                    yield head, cells[0], cells[1]


PASSAGE_FIRST = re.compile(r"(?:[12] )?[A-Z][a-z]+\.? [ivxlc]+\. \d")


def names(head):
    """The words or phrases a heading stands for: 'Pill, Peel.' -> [['pill'], ['peel']]; 'Mete yard.' -> [['mete', 'yard']]."""
    head = re.sub(r"\([^)]*\)", " ", head)
    out = []
    for part in re.split(r",\s*or\s|,|\sor\s(?=[A-Z])", head.replace("\n", " ")):
        words = WORD.findall(part.lower())
        if words and not (len(words) == 1 and words[0] in {"to", "a"}):
            out.append(words)
    return out


def same(word, head):
    """Whether a word of the verse is the heading's word or a plain inflection of it (prevented, sherds, halting)."""
    if word == head:
        return True
    if len(head) < 3:
        return False
    stems = {head, head.rstrip("e"), head.rstrip("s"), re.sub(r"y$", "i", head)} | ({head[:-1]} if head.endswith("ed") else set())
    endings = r"(?:e?s|e?d|e?th|e?st|ing|en|er|ers|ies|ied)"
    return any(len(s) > 2 and re.fullmatch(re.escape(s) + r"(?:" + re.escape(s[-1]) + r")?" + endings, word) for s in stems)


def place(guide, verses):
    """verses: {(book, chapter, verse): text}. -> ({'Book.c.v': [[words of the verse, heading, passages, explanation]]}, rows not placed)"""
    chapters = collections.defaultdict(list)
    for b, c, v in verses:
        chapters[b, c].append(v)
    out, missed = collections.defaultdict(list), []
    for head, where, text in rows(guide):
        refs = [(b, c, x) for b, c, v in passages(where) for x in ([v] if v else sorted(chapters[b, c]))]
        found = False
        for ref in refs:
            here = WORD.findall(verses.get(ref, "").lower())
            hit = []
            for words in names(head):
                got = [[h for h in here if same(h, w)] for w in words]
                if len(words) == 1 and words[0] in SMALL:  # "withs", not every "with" beside it
                    got = [[h for h in got[0] if h != words[0]] or got[0]]
                elif len(words) > 1 and "".join(words) in here:  # "mete yard" is one word in the text
                    got = [["".join(words)]] * len(words)
                if all(got):
                    hit += [h for w, hs in zip(words, got) if len(words) == 1 or w not in SMALL for h in hs]
            if hit:
                found = True
                out[".".join(map(str, ref))].append([sorted(set(hit)), head, where, text])
        if not found:
            missed.append((head, where))
    return dict(out), missed


def plain_verses(data):
    """{(book, chapter, verse): text} of content/bible/kjv/text.json."""
    out = {}
    for b in data["books"]:
        for c in b["chapters"]:
            for it in c["content"]:
                if it.get("type") == "verse":
                    book, chapter, verse = it["osisID"].split(".")
                    out[book, int(chapter), int(verse)] = it["text"]
    return out


def build():
    guide = json.loads((ROOT / "content" / "guide" / GUIDE / "guide.json").read_text(encoding="utf-8"))
    return place(guide, plain_verses(json.loads((ROOT / "content" / "bible" / "kjv" / "text.json").read_text(encoding="utf-8"))))


if __name__ == "__main__":
    found, left = build()
    total = len(list(rows(json.loads((ROOT / "content" / "guide" / GUIDE / "guide.json").read_text(encoding="utf-8")))))
    print(f"{total} rows: {total - len(left)} placed at {len(found)} verses, {len(left)} not placed")
    for head, where in left:
        print(f"  {head!r}: {where}")
    sys.exit(0)
