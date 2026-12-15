#!/usr/bin/env python3
"""Import the Updated Brenton English Septuagint (Brenton 1851, spelling and formatting update by Adam Boyd, 2020).

  python3 scripts/import_brenton.py fetch     copy the USFM files into sources/brenton/
  python3 scripts/import_brenton.py import    write content/bible/brenton/ from sources/ (no network)

Upstream: https://ebible.org/englxxup/ (public domain; CC0 dedication on the 2020 updates). The USFM files were taken
from github.com/curran-gehring/modern-brenton-septuagint (data/source/usfm), which bundles them unchanged; the
"modern" (thee-to-you) text of that repository is NOT used.

The Septuagint numbers some books differently from English Bibles (Psalms, Jeremiah, Daniel, Esther, Ezra-Nehemiah, ...).
The LXX table in sources/versification/lxx.json (Copenhagen Alliance, CC BY-SA 4.0) moves each verse to the English
number so that it lines up with the other texts. Verses with letters (4a, 4b) are joined into verse 4.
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
OWN = {"DAG": "DAG"}  # Greek Daniel keeps its own id: the table maps it onto Daniel


def fetch():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "clone", "-q", "--depth", "1", URL, t], check=True)
        commit = subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        RAW.mkdir(parents=True, exist_ok=True)
        for f in (Path(t) / "data" / "source" / "usfm").glob("*"):
            shutil.copyfile(f, RAW / f.name)
        (RAW / "COMMIT").write_text(commit + "\n")


def parse(path):
    """-> (usfm id, {(chapter, verse): text})"""
    book, out, cur = None, {}, None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"\\id (\w+)", line)
        if m:
            book = m[1]
            continue
        m = re.match(r"\\c (\d+)", line)
        if m:
            chap, cur = int(m[1]), None
            continue
        m = re.match(r"\\v (\d+)[a-z]?(?:-\d+)?\s*(.*)", line)
        if m:
            cur = (chap, int(m[1]))
            out[cur] = (out.get(cur, "") + " " + m[2]).strip()
            continue
        if cur and re.match(r"\\(q\d|p|m|nb|d)\b", line):
            out[cur] = (out[cur] + " " + re.sub(r"^\\\w+\s*", "", line)).strip()
    clean = lambda s: re.sub(r"\s+", " ", re.sub(r"\\[a-z0-9]+\*?", "", s)).strip()  # noqa: E731
    return book, {k: clean(v) for k, v in out.items() if clean(v)}


def convert():
    moves = versify.table("lxx")
    new = {}
    for f in sorted(RAW.glob("*.usfm")):
        usfm, verses = parse(f)
        if usfm == "INT":
            continue
        book = OWN.get(usfm) or USFM_TO_OSIS.get(usfm)
        if not book:
            print("skipped", usfm)
            continue
        for (c, v), text in verses.items():
            if book == "Ps" and c == 151:
                b2, c2, v2 = "Ps151", 1, v
            elif book in ("Sus", "Bel", "EpJer"):  # the table folds these into Daniel and Baruch; kept as books of their own
                b2, c2, v2 = book, c, v
            else:
                b2, c2, v2 = moves.get((book, c, v), (book, c, v))
            if b2 == "DAG":
                b2 = "Dan"
            v2 = max(v2, 1)
            slot = new.setdefault(b2, {}).setdefault(c2, {})
            slot[v2] = (slot.get(v2, "") + " " + text).strip() if v2 in slot else text
    books = []
    for b, chs in new.items():
        books.append({"osisID": b, "chapters": [
            {"n": c, "verses": [{"n": v, "t": t} for v, t in sorted(vs.items())]} for c, vs in sorted(chs.items())]})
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
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({b["osisID"]: len(b["chapters"]) for b in books})


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1] if len(sys.argv) > 1 else "import"]()
