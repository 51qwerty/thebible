#!/usr/bin/env python3
"""Import the SBLGNT critical apparatus (the notes behind the signs in the SBLGNT text) as a commentary item.

  python3 scripts/import_sblgnt_apparatus.py fetch     copy LogosBible/SBLGNT data/sblgntapp/text into sources/sblgnt-apparatus/
  python3 scripts/import_sblgnt_apparatus.py import    write content/commentary/sblgnt-apparatus/ from sources/ (no network)

Source: https://github.com/LogosBible/SBLGNT, licence CC BY 4.0 (the apparatus is part of the SBLGNT edition).
Witness sigla: WH Westcott-Hort, Treg Tregelles, NA28 Nestle-Aland 28, RP Robinson-Pierpont Byzantine text.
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
RAW = ROOT / "sources" / "sblgnt-apparatus"
OUT = ROOT / "content" / "commentary" / "sblgnt-apparatus"
URL = "https://github.com/LogosBible/SBLGNT.git"
COMMIT = "1c804c41b98a92f4d3be04260d2e03e4cf7654fc"  # to take a newer one, read what changed upstream, then change this
HEAD = re.compile(r"^(?:\d )?[A-Za-z ]+? (\d+):(\d+)(?:[-–](\d+))?$")


def fetch():
    with tempfile.TemporaryDirectory() as t:
        pinned.clone(URL, COMMIT, t)
        RAW.mkdir(parents=True, exist_ok=True)
        for f in (Path(t) / "data" / "sblgntapp" / "text").glob("*.txt"):
            shutil.copyfile(f, RAW / f.name)
        shutil.copyfile(Path(t) / "LICENSE", RAW / "LICENSE")
        (RAW / "COMMIT").write_text(COMMIT + "\n")


def convert():
    commit = (RAW / "COMMIT").read_text().strip()
    data, notes = {}, 0
    for f in sorted(RAW.glob("*.txt")):
        book, cur = f.stem, None
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            m = HEAD.match(line)
            if m and line.split()[-1].count(":"):
                cur = {"c": m[1], "vs": int(m[2]), "ve": int(m[3] or m[2]), "n": []}
                data.setdefault(book, {}).setdefault(m[1], []).append(cur)
            elif cur and line:
                line = re.sub(r"^(?:\d+:\d+|\d+[a-z]?)\s+|^•\s*", "", line).strip()
                if line:
                    cur["n"].append(line)
                    notes += 1
    out = {}
    for b, chs in data.items():
        for c, entries in chs.items():
            out.setdefault(b, {})[c] = [{"vs": e["vs"], "ve": e["ve"], "title": "Variant readings", "text": "\n\n".join(e["n"])} for e in entries if e["n"]]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "commentary.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    meta = {
        "id": "sblgnt-apparatus", "type": "commentary", "lang": "grc", "name": "SBLGNT critical apparatus", "short": "SBLGNT notes", "order": 20,
        "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "The Greek New Testament: SBL Edition, Michael W. Holmes (ed.), 2010 Society of Biblical Literature and Logos Bible Software, apparatus (sblgnt.com).",
        "description": "The variant readings behind the signs in the SBLGNT text: where Westcott-Hort, Tregelles, Nestle-Aland 28 and the Robinson-Pierpont Byzantine text differ from it. Each note gives the SBLGNT reading, then ] and the other reading with its witnesses (WH, Treg, NA28, RP; + adds, - omits).",
        "source": "LogosBible/SBLGNT data/sblgntapp", "source_url": f"https://github.com/LogosBible/SBLGNT/tree/{commit}/data/sblgntapp",
        "repo_url": "https://github.com/LogosBible/SBLGNT", "commit": commit, "file": "commentary.json",
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(data)} books, {notes} notes")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "import"
    {"fetch": fetch, "import": convert}[cmd]()
