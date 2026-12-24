#!/usr/bin/env python3
"""Import CNTR's transcriptions of the early Greek New Testament manuscripts (class 1: continuous text).

  python3 scripts/cntr.py fetch     copy the "class 1" files of CNTR's repository into sources/cntr/
  python3 scripts/cntr.py import    write content/manuscript/cntr-transcriptions/ from sources/cntr/ (no network)

Source: https://github.com/Center-for-New-Testament-Restoration/transcriptions, licence CC BY-SA 4.0.
The markup (Manuscript Encoding Specification) is described in https://greekcntr.org/resources/technical.pdf 1.2.1.
It is shown with the usual editorial signs. No letter is added, dropped or changed; page, column and line breaks
are not shown.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import ORDER  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "cntr"
OUT = ROOT / "content" / "manuscript" / "cntr-transcriptions"
URL = "https://github.com/Center-for-New-Testament-Restoration/transcriptions"

LETTERS = "\u03b1-\u03c9\u00af\u03d7\u03db\u03df\u2ce8\u0375\ufffd\ue001"
MOU = "\ue001"  # CNTR's private-use sign for the ligature of mu, omicron, upsilon; no ordinary font has it
WORD = re.compile(rf"(⋯*)([+\-~=$]*)((?:[{LETTERS}][%^]*|[⋯])+)")
EDIT = re.compile(r"([xabc]?)\{([^}]*)\}")
HANDS = {"x": "first hand", "": "corrected", "a": "second hand", "b": "third hand", "c": "fourth hand"}
DOT, BAR = "\u0323", "\u0305"


def word(token):
    """One word of the transcription as it is shown."""
    m = WORD.fullmatch(token)
    if not m:
        raise ValueError(f"unreadable word {token!r}")
    gap, marks, body = m.groups()
    bar = BAR if "=" in marks or "$" in marks else ""  # nomen sacrum or numeral: the scribe's line over it
    glyphs = [(g[0], g[1:]) for g in re.findall(r".[%^]*", body)]
    whole = ("~" in marks or "+" in marks) and not any(f for _, f in glyphs)  # a word supplied as a whole
    out, inside = [], False
    for ch, flags in glyphs:
        missing = "^" in flags or (whole and ch != "⋯")
        if missing != inside:
            out.append("[" if missing else "]")
            inside = missing
        out.append(("μου" if ch == MOU else ch) + (DOT if "%" in flags else "") + (bar if ch != "⋯" else ""))
    return gap + "".join(out) + ("]" if inside else "")


def words(text):
    return " ".join(word(t) for t in text.split())


def reading(text):
    """The part of a source line after the reference."""
    text = re.sub(r"⋄\d*", "", text)  # alternate verse division
    text = re.sub(r"[\\|/]\d*", "", text)  # page, column and line breaks
    text = re.sub(r"[&*]\d*", "⋯", text)  # letters or words lost in a gap
    bare = text.strip()
    if re.fullmatch(r"[+\-]~?", bare):  # a verse with no letters: present, or left out
        return "(verse left out)" if bare[0] == "-" else "(verse present, no letters recorded)"
    out, last = [], 0
    edits = list(EDIT.finditer(text))
    i = 0
    while i < len(edits):
        group = [edits[i]]
        while i + 1 < len(edits) and not text[edits[i].end():edits[i + 1].start()].strip() and edits[i + 1][1] != "x":
            i += 1
            group.append(edits[i])
        out.append(words(text[last:group[0].start()]))
        out.append("⟨" + "; ".join(f"{HANDS[e[1]]}: {words(e[2]) or 'nothing'}" for e in group) + "⟩")
        last = group[-1].end()
        i += 1
    out.append(words(text[last:]))
    return " ".join(p for p in out if p)


def order(siglum):
    return (0 if siglum[0] == "P" else 1 if siglum[0] == "0" else 2, int(re.sub(r"\D", "", siglum)))


def fetch():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "clone", "-q", "--depth", "1", URL, t], check=True)
        commit = subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        (RAW / "class1").mkdir(parents=True, exist_ok=True)
        for f in (Path(t) / "class 1").glob("*.txt"):
            shutil.copyfile(f, RAW / "class1" / f.name)
        for name in ("LICENSE.md", "README.md"):
            shutil.copyfile(Path(t) / name, RAW / name)
        (RAW / "COMMIT").write_text(commit + "\n")


def convert():
    commit = (RAW / "COMMIT").read_text().strip()
    books, count, sigla = {}, 0, set()
    for f in sorted((RAW / "class1").glob("*.txt"), key=lambda f: order(f.stem)):
        sigla.add(f.stem)
        for n, line in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            ref, _, text = line.partition(" ")
            book, c, v = ORDER[int(ref[:2]) - 1], int(ref[2:5]), int(ref[5:8])
            try:
                shown = reading(text)
            except (ValueError, KeyError) as e:
                raise SystemExit(f"{f.name}:{n}: {e}")
            books.setdefault(book, {}).setdefault((c, v), []).append([f.stem, shown])
            count += 1
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "readings").mkdir(parents=True)
    for book, verses in books.items():
        data = {f"{c}.{v}": verses[c, v] for c, v in sorted(verses)}
        (OUT / "readings" / f"{book}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "cntr-transcriptions", "type": "manuscript", "lang": "grc", "name": "Early Greek manuscripts, verse by verse (CNTR)",
        "short": "Early mss", "order": -1,
        "description": f"What {len(sigla)} early Greek New Testament manuscripts read, as transcribed by the Center for New Testament Restoration. "
                       "P numbers are papyri; numbers beginning with 0 are uncials.",
        "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/", "share_alike": True,
        "attribution": "Transcriptions © Alan Bunning, Center for New Testament Restoration, CC BY-SA 4.0. Changed here: the transcription "
                       "codes are shown as editorial signs, the rare ligature for μου is spelled out, and page, column and line breaks are left out.",
        "source_url": URL, "commit": commit,
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(sigla)} manuscripts, {len(books)} books, {sum(map(len, books.values()))} verses, {count} readings")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
