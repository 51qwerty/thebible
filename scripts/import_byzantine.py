#!/usr/bin/env python3
"""Import the Robinson-Pierpont Byzantine Majority Text (2018 edition with the 2023 adjustments), Strong's tagged.

  python3 scripts/import_byzantine.py fetch     copy the needed CSV files from ByzTxt/byzantine-majority-text into sources/byzantine/
  python3 scripts/import_byzantine.py import    write content/original/byz/ from sources/ (no network)

Source: https://github.com/byztxt/byzantine-majority-text (public domain). The accented text (with punctuation) and the
unaccented Strong's/parsing text are separate files; they are joined word by word per verse. A verse whose word
counts still differ after joining is kept as untagged words rather than guessed.
"""
import csv
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinned  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "byzantine"
OUT = ROOT / "content" / "original" / "byz"
URL = "https://github.com/byztxt/byzantine-majority-text.git"
COMMIT = "ec71074459e13b7ef9c3831fcc804d5e364f2dfc"  # to take a newer one, read what changed upstream, then change this
ED = "editions/rp2018-2023/csv"
BOOKS = dict(zip("Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split(),
                 "MAT MAR LUK JOH ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAM 1PE 2PE 1JO 2JO 3JO JUD REV".split()))
PUNCT = re.compile(r"^(.*?)([,.;:··;!?’‘\"“”()\[\]—–\-]+)$", re.S)


def fetch():
    with tempfile.TemporaryDirectory() as t:
        pinned.clone(URL, COMMIT, t)
        for sub in ("accented/no-variants", "strongs/with-parsing"):
            (RAW / sub).mkdir(parents=True, exist_ok=True)
            for code in BOOKS.values():
                shutil.copyfile(Path(t) / ED / sub / f"{code}.csv", RAW / sub / f"{code}.csv")
        shutil.copyfile(Path(t) / "LICENSE", RAW / "LICENSE")
        (RAW / "COMMIT").write_text(COMMIT + "\n")


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {(int(r["chapter"]), int(r["verse"])): r["text"] for r in csv.DictReader(f)}


def tagged(text):
    """[(unaccented word or None, 'G123', morph)], a number with no word of its own joining the word before it."""
    out = []
    for m in re.finditer(r"(?:(\S+) )?(\d+) \{([^}]*)\}", text):
        w, n, mo = m.groups()
        if w is None and out:
            out[-1][1].append("G" + n)
            out[-1][2].append(mo)
        else:
            out.append([w, ["G" + n], [mo]])
    return out


def convert():
    books, untagged, total = [], 0, 0
    for osis, code in BOOKS.items():
        acc, tag = rows(RAW / "accented/no-variants" / f"{code}.csv"), rows(RAW / "strongs/with-parsing" / f"{code}.csv")
        chapters = {}
        for (c, v), text in sorted(acc.items()):
            words, tg = text.split(), tagged(tag.get((c, v), ""))
            total += 1
            toks = []
            ok = len(tg) == len(words)
            untagged += not ok
            for i, w in enumerate(words):
                m = PUNCT.match(w)
                word, post = (m[1], m[2]) if m and m[1] else (w, "")
                tok = [word, post]
                if ok:
                    tok += [" ".join(tg[i][1]), " ".join(tg[i][2])]
                toks.append(tok)
            chapters.setdefault(c, []).append({"n": v, "w": toks})
        books.append({"osisID": osis, "chapters": [{"n": c, "verses": vs} for c, vs in sorted(chapters.items())]})
    commit = (RAW / "COMMIT").read_text().strip()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "text.json").write_text(json.dumps({"format": "tagged-1", "books": books}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "byz", "type": "original", "name": "Greek New Testament (Byzantine Majority, Robinson-Pierpont)", "short": "Byzantine", "lang": "grc", "order": 3,
        "year": 2018, "license": "Public domain", "license_url": "https://github.com/byztxt/byzantine-majority-text/blob/" + commit + "/LICENSE",
        "attribution": "The New Testament in the Original Greek: Byzantine Textform, Maurice A. Robinson and William G. Pierpont (2018 edition, 2023 adjustments), dedicated to the public domain.",
        "description": "The Byzantine (Majority) Greek text with Strong's numbers and morphology on each word, for comparing with the Nestle 1904 and SBLGNT texts.",
        "tagging": "source", "versification": "org", "source": "byztxt/byzantine-majority-text editions/rp2018-2023",
        "source_url": f"https://github.com/byztxt/byzantine-majority-text/tree/{commit}/{ED}", "repo_url": "https://github.com/byztxt/byzantine-majority-text",
        "commit": commit, "coverage": "New Testament only (27 books)", "partial": False, "file": "text.json",
        "note": "Strong's numbers and parsing are the edition's own. John 7:53-8:11 is included in John.",
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{total} verses, {untagged} left untagged")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1] if len(sys.argv) > 1 else "import"]()
