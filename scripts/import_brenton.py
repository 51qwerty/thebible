#!/usr/bin/env python3
"""Import the Updated Brenton English Septuagint (Brenton 1851, spelling and formatting update by Adam Boyd, 2020).

  python3 scripts/import_brenton.py fetch     copy the USFM files into sources/brenton/
  python3 scripts/import_brenton.py import    write content/bible/brenton/ from sources/ (no network)

Upstream: https://ebible.org/englxxup/ (public domain; CC0 dedication on the 2020 updates). The USFM files were taken
from github.com/curran-gehring/modern-brenton-septuagint (data/source/usfm), which bundles them unchanged; the
"modern" (thee-to-you) text of that repository is NOT used.

The Septuagint numbers some books differently from English Bibles (Psalms, Jeremiah, Daniel, Esther, Ezra-Nehemiah, ...).
The LXX table in sources/versification/lxx.json (Copenhagen Alliance, CC BY-SA 4.0) moves each verse to the English
number so that it lines up with the other texts. Verses with letters (4a, 4b) are joined into verse 4, with one exception:
the Prologue of Sirach (the translator's foreword, raw verses 1 to 1g of chapter 1) is chapter 0 of Sirach, its verses numbered
0:1, 0:2 ... in the source's own order (owner decision, 2026-12-22); the poem begins at 1h = Sirach 1:1.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import versify  # noqa: E402
from canon import USFM_TO_OSIS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "brenton"
OUT = ROOT / "content" / "bible" / "brenton"
URL = "https://github.com/curran-gehring/modern-brenton-septuagint.git"


def fetch():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "clone", "-q", "--depth", "1", URL, t], check=True)
        commit = subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        RAW.mkdir(parents=True, exist_ok=True)
        for f in (Path(t) / "data" / "source" / "usfm").glob("*"):
            shutil.copyfile(f, RAW / f.name)
        (RAW / "COMMIT").write_text(commit + "\n")


def parse(path):
    """-> (usfm id, [(chapter, own label, text)]) in file order. The label is the verse marker as printed ("72b", "3-4").

    Text on a line of its own after a verse marker (poetry lines, \\p, \\m, \\d titles inside a verse) belongs to that
    verse. Text before the first verse of a chapter that is not a heading is kept and put in front of that verse
    (Lamentations 1: "And it came to pass, after Israel was taken captive ..." is the opening of verse 1 in the Greek);
    \\d lines before the first verse are titles of the chapter and are not kept (sources/brenton: Sirach 1 only)."""
    book, out, cur, chap, lead = None, [], None, 0, []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"\\id (\w+)", line)
        if m:
            book = m[1]
            continue
        m = re.match(r"\\c (\d+)", line)
        if m:
            chap, cur, lead = int(m[1]), None, []
            continue
        m = re.match(r"\\v (\d+[a-z]?(?:-\d+[a-z]?)?)\s*(.*)", line)
        if m:
            cur = [chap, m[1], " ".join([*lead, m[2]]) if not out or out[-1][0] != chap else m[2]]
            lead = []
            out.append(cur)
            continue
        m = re.match(r"\\(q\d|p|m|nb|d)\b\s*(.*)", line)
        if m and m[2].strip():
            if cur:
                cur[2] += " " + m[2]
            elif m[1] != "d" and book not in ("INT", None):
                lead.append(m[2])
    clean = lambda s: re.sub(r"\s+", " ", re.sub(r"\\[a-z0-9]+\*?", "", s)).strip()  # noqa: E731
    return book, [(c, lab, clean(t)) for c, lab, t in out if clean(t)]


# Greek Daniel is "DanGr" in the tables. These Brenton verses are numbered as in the KJV and the Hebrew table's own entry
# ("DAG 4:1-2 -> DAN 4:4-5") would move them: the text of Brenton Daniel 4:1-2 is the king's greeting, KJV Daniel 4:1-2.
OVERRIDES = {("DanGr", 4, 1): ("Dan", 4, 1), ("DanGr", 4, 2): ("Dan", 4, 2)}


# Chapters where the table of sources/versification/lxx.json (made for Rahlfs' numbering) does not describe Brenton's own
# numbers. Each is placed under another chapter (or the same one) with its verse numbers unchanged. The evidence for each is
# a verse-by-verse comparison with the KJV, run by scripts/verify/brenton.py (check "placement") and written in
# config/verify/brenton.json: the verses placed this way share many more words with the KJV verse of the same number than
# with the verse the table would choose.
#   Deuteronomy 5:17-18: Brenton prints murder at 17 and adultery at 18, as the KJV does; the table swaps them (for the
#       Vaticanus order, which Exodus 20 does follow: 20:13 adultery, 14 steal, 15 kill).
#   Deuteronomy 29: Brenton's 29:1 is "These are the words of the covenant", the KJV 29:1; the table shifts all by one.
#   Psalm 12 (English 13): Brenton prints the title in verse 1 with "How long, O Lord"; the table treats the title as a verse
#       of its own and moves every verse down, so two verses fell into one.
#   Ezra 17 (English Nehemiah 7): the table covers verses 1-72 and moves them one down at the end, leaving verse 73 in a
#       chapter "Ezra 17"; Brenton's 17:69-73 are the KJV's Nehemiah 7:69-73 verse for verse.
CHAPTER_IDENTITY = {("Deut", 29): ("Deut", 29), ("Ps", 12): ("Ps", 13), ("Ezra", 17): ("Neh", 7)}
VERSE_IDENTITY = {("Deut", 5, 17), ("Deut", 5, 18)}


# The Prologue of Sirach. The USFM prints the foreword as verses 1, 1a ... 1g of chapter 1 and the first verse of the poem as 1h
# (sources/brenton/SIRenglxxup.usfm). The verses of the chapter up to and including `last` become chapter 0 of the book,
# numbered 1, 2 ... in file order; the label (labels.json) keeps the source's number ("1:1a").
PROLOGUE = {"SIR": {"chapter": 1, "last": "1g"}}


def prologue(usfm, verses):
    """{(chapter, label): number in chapter 0} for the raw verses [(chapter, label), ...] of one file, in file order."""
    rule = PROLOGUE.get(usfm)
    if not rule:
        return {}
    out = {}
    for c, lab in verses:
        if c != rule["chapter"]:
            continue
        out[(c, lab)] = len(out) + 1
        if lab == rule["last"]:
            return out
    raise ValueError(f"{usfm}: no verse {rule['last']} in chapter {rule['chapter']}")


def place(moves, usfm, book, c, v, zero=None):
    """English (book, chapter, verse) of a Brenton verse. `zero` is its number in chapter 0 if it is part of a prologue."""
    if zero:
        return book, 0, zero
    if (book, c) in CHAPTER_IDENTITY and usfm != "DAG":
        return (*CHAPTER_IDENTITY[(book, c)], v)
    if (book, c, v) in VERSE_IDENTITY:
        return book, c, v
    if book == "Ps" and c == 151:
        return "Ps151", 1, v
    if book in ("Sus", "Bel", "EpJer"):  # the table folds these into Daniel and Baruch; kept as books of their own
        return book, c, v
    key = ("DanGr" if usfm == "DAG" else book, c, v)
    b2, c2, v2 = OVERRIDES.get(key) or moves.get(key, key)
    return ("Dan" if b2 == "DanGr" else b2), c2, max(v2, 1)


def assemble(parsed):
    """(books in tagged-1 form, labels) for [(usfm id, [(chapter, label, text)]), ...] in file order, each verse placed by `place`.
    Shared with scripts/lxx_greek.py, which places Brenton's Greek text the same way."""
    moves = versify.table("lxx")
    new, own = {}, {}
    for usfm, verses in parsed:
        if usfm == "INT":
            continue
        book = USFM_TO_OSIS.get(usfm)
        if not book:
            print("skipped", usfm)
            continue
        pro = prologue(usfm, [(c, lab) for c, lab, _ in verses])
        for c, lab, text in verses:
            b2, c2, v2 = place(moves, usfm, book, c, int(re.match(r"\d+", lab)[0]), pro.get((c, lab)))
            slot = new.setdefault(b2, {}).setdefault(c2, {})
            slot[v2] = (slot.get(v2, "") + " " + text).strip() if v2 in slot else text
            own.setdefault((b2, c2, v2), []).append((c, lab))
    labels = {}  # the Greek verse number, where it is not the English one: "Ps.51.1": "50:1-2"
    for (b, c, v), refs in own.items():
        nums = [(rc, int(re.match(r"\d+", rl)[0])) for rc, rl in refs]
        # also where lettered verses (1b, 1c ...) were joined to the numbered verse (Esther's Additions), and the Prologue of Sirach
        if set(nums) != {(c, v)} or any(rl != str(v) for _, rl in refs):
            f, z = refs[0], refs[-1]
            lab = f"{f[0]}:{f[1]}"
            if z != f:
                lab += f"–{z[1]}" if z[0] == f[0] else f"–{z[0]}:{z[1]}"
            labels[f"{b}.{c}.{v}"] = lab
    books = []
    for b, chs in new.items():
        books.append({"osisID": b, "chapters": [
            {"n": c, "verses": [{"n": v, "t": t} for v, t in sorted(vs.items())]} for c, vs in sorted(chs.items())]})
    return books, labels


def convert():
    books, labels = assemble(parse(f) for f in sorted(RAW.glob("*.usfm")))
    commit = (RAW / "COMMIT").read_text().strip()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "text.json").write_text(json.dumps({"format": "tagged-1", "books": books}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "brenton", "type": "bible", "name": "Brenton Septuagint (English, updated spelling)", "short": "Brenton", "lang": "en", "year": 1851,
        "license": "Public domain; CC0 for the 2020 spelling and formatting update", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": "Sir Lancelot C. L. Brenton, The Septuagint Version of the Old Testament (1851); spelling and formatting update by Adam Boyd (2020), via eBible.org.",
        "description": "Brenton's English translation of the Greek Old Testament (Septuagint), including the Apocrypha. Psalms, Jeremiah, Daniel, Esther and Ezra-Nehemiah are renumbered to the English verse numbers so they line up with other texts.",
        "source": "ebible.org englxxup (USFM)", "source_url": "https://ebible.org/englxxup/",
        "repo_url": "https://github.com/curran-gehring/modern-brenton-septuagint", "commit": commit, "path": "data/source/usfm",
        "coverage": "Old Testament and Apocrypha", "partial": False, "file": "text.json", "order": 60,
        "note": "The Septuagint translates a Greek text that differs from the Hebrew in many places; readings here can differ from every English Bible translated from the Hebrew.",
    }
    (OUT / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=0, sort_keys=False) + "\n", encoding="utf-8")
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({b["osisID"]: len(b["chapters"]) for b in books})


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1] if len(sys.argv) > 1 else "import"]()
