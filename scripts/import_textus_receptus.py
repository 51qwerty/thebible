#!/usr/bin/env python3
"""Import Maurice A. Robinson's Textus Receptus files (Strong's numbers and parsing).

  python3 scripts/import_textus_receptus.py fetch    copy parsed/*.UTR and README.md into sources/textus-receptus/
  python3 scripts/import_textus_receptus.py import   write content/original/tr/ from sources/ (no network)

Source: https://github.com/byztxt/greektext-textus-receptus ("Public Domain.  Copy freely.", README.md).

The files spell Greek in Robinson's Latin-letter transliteration, unaccented and without punctuation. Each letter is
turned into the one Greek letter it stands for (LETTERS below), and nothing else changes. Kept as the source has them,
as words of their own: the bars of "| A | B |" (two readings) and the "(13:12)" markers of the other verse number.
Brackets stay on their words. A second number above G5624 is Strong's tense-voice-mood code, not a lexicon entry; it
is left out of the tags (the parsing code says the same), as is the number 0. Verse numbers are the files' own.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinned  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "textus-receptus"
OUT = ROOT / "content" / "original" / "tr"
URL = "https://github.com/byztxt/greektext-textus-receptus.git"
COMMIT = "33af6e9361f8db0afd353714d05c75f44e5555b9"  # to take a newer one, read what changed upstream, then change this
BOOKS = dict(zip("Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split(),
                 "MT MR LU JOH AC RO 1CO 2CO GA EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JO 2JO 3JO JUDE RE".split()))
LETTERS = str.maketrans("abgdezhqiklmnxoprsvtufcyw", "αβγδεζηθικλμνξοπρσςτυφχψω")
LAST_STRONGS = 5624
TOKEN = re.compile(r"\{[^{}]*\}|\S+")
WORD = re.compile(r"\[?[abgdezhqiklmnxoprsvtufcyw]+\]?")


def fetch():
    with tempfile.TemporaryDirectory() as t:
        pinned.clone(URL, COMMIT, t)
        (RAW / "parsed").mkdir(parents=True, exist_ok=True)
        for name in ["README.md", *(f"parsed/{code}.UTR" for code in BOOKS.values())]:
            if (Path(t) / name).is_symlink():
                sys.exit(f"{name} is a symbolic link")
            shutil.copyfile(Path(t) / name, RAW / name)
        (RAW / "COMMIT").write_text(COMMIT + "\n")


def verses(path):
    """{(chapter, verse): [token]} of one file. A verse starts where a line begins "c:v"; lines wrap anywhere."""
    out, cur = {}, None
    for line in path.read_text(encoding="ascii").splitlines():
        m = re.match(r"(\d+):(\d+)(?=\s|$)", line)
        if m:
            cur = (int(m[1]), int(m[2]))
            if cur in out:
                raise ValueError(f"{path.name}: verse {cur} twice")
            out[cur], line = [], line[m.end():]
        if cur:
            out[cur] += TOKEN.findall(line)
        elif line.strip():
            raise ValueError(f"{path.name}: text before the first verse")
    return out


def words(tokens):
    """[[word, post, "G1 G2", "morph morph"]]. A word inside a reading that has no parsing of its own takes the number
    and parsing printed after the closing bar. Where the two readings differ in the parsing alone ("| {N-GSM} |
    {N-DSM} |"), the word before carries both, first reading first."""
    out, bars, variant, pending, parsed = [], 0, [], [], set()
    for t in tokens:
        if t == "|":
            bars += 1
            if bars % 3 == 1:
                variant, start = [], len(out)
            out.append(["|", "", [], []])
            if bars % 3 == 0:
                if not variant:  # nothing but tags inside the bars
                    del out[start:]
                pending = [i for i in variant if i not in parsed]
        elif t.isdigit() or t.startswith("{"):
            if bars % 3:  # inside a reading: its last word, or the word before the bars
                at = [variant[-1] if variant and out[-1][0] != "|" else start - 1]
            else:
                at = pending or [len(out) - 1]
            for i in at:
                if t.startswith("{"):
                    out[i][3].append(t[1:-1])
                    parsed.add(i)
                elif 0 < int(t) <= LAST_STRONGS:
                    out[i][2].append("G" + t)
        elif re.fullmatch(r"\(\d+:\d+\)", t):
            out.append([t, "", [], []])
        elif WORD.fullmatch(t):
            pending = []
            out.append([t.translate(LETTERS), "", [], []])
            if bars % 3:
                variant.append(len(out) - 1)
        else:
            raise ValueError(f"unknown token {t!r}")
    if bars % 3:
        raise ValueError("unpaired bars")
    return [[w, post, " ".join(ids), " ".join(morph)] if ids or morph else [w, post] for w, post, ids, morph in out]


def convert():
    books, total = [], 0
    for osis, code in BOOKS.items():
        chapters = {}
        for (c, v), tokens in verses(RAW / "parsed" / f"{code}.UTR").items():
            chapters.setdefault(c, []).append({"n": v, "w": words(tokens)})
            total += 1
        books.append({"osisID": osis, "chapters": [{"n": c, "verses": sorted(vs, key=lambda x: x["n"])} for c, vs in sorted(chapters.items())]})
    commit = (RAW / "COMMIT").read_text().strip()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "text.json").write_text(json.dumps({"format": "tagged-1", "books": books}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "tr", "type": "original", "name": "Greek New Testament (Textus Receptus)", "short": "TR", "lang": "grc", "order": 5,
        "license": "Public domain", "license_url": f"https://github.com/byztxt/greektext-textus-receptus/blob/{commit}/README.md",
        "attribution": "Textus Receptus with Strong's numbers and parsing by Dr. Maurice A. Robinson, maintained by Dr. Ulrik Sandborg-Petersen. Public domain.",
        "description": "Textus Receptus with Strong's numbers and parsing, from M. A. Robinson's files. No accents or punctuation.",
        "tagging": "source", "source": "byztxt/greektext-textus-receptus parsed/",
        "source_url": f"https://github.com/byztxt/greektext-textus-receptus/tree/{commit}/parsed",
        "repo_url": "https://github.com/byztxt/greektext-textus-receptus", "commit": commit,
        "coverage": "New Testament only (27 books)", "partial": False, "file": "text.json",
        "note": ("Two readings are shown as | A | B |. The source files do not name their editions; its README says they appear to be "
                 "Stephanus 1550 (A) and Scrivener 1894 (B). (13:12) marks another verse numbering. Greek letters are converted from the "
                 "source's Latin transliteration."),
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{total} verses")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1] if len(sys.argv) > 1 else "import"]()
