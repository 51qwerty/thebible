#!/usr/bin/env python3
"""Liddell-Scott-Jones, A Greek-English Lexicon (9th ed., 1940), Perseus digital edition. Standard library only.

    python3 scripts/lsj.py fetch [--accept]   # download the 27 XML files into sources/lsj/, pinned by SHA-256
    python3 scripts/lsj.py import             # write content/lexicon/lsj/ from sources/lsj/

The Perseus files write the Greek in beta code; `beta()` turns it into Unicode, nothing else in the text is changed.
Each <entryFree> becomes one entry [headword, text, ""] in content/lexicon/lsj/dictionary.json.gz. In the text, *words*
are emphasis (the translations); a new line starts each numbered sense.
"""
import gzip
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dictfetch  # noqa: E402
import limits  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "lsj"
PINS = ROOT / "config" / "lsj.json"
OUT = ROOT / "content" / "lexicon" / "lsj"
COMMIT = "1c34cdf756c63cf37db61bd366d733431dbd7aa0"  # PerseusDL/lexica, master on 2026-12-22
BASE = f"https://raw.githubusercontent.com/PerseusDL/lexica/{COMMIT}/"
FOLDER = "CTS_XML_TEI/perseus/pdllex/grc/lsj/"
XML = [f"grc.lsj.perseus-eng{n}.xml" for n in range(1, 28)]
# not text of the lexicon, but the licence and the Perseus statement of reuse, kept beside it
NOTES = {"README.md": "README.md", "license.md": "license.md", "lsj-README.md": FOLDER + "README.md"}
FILES = {**{n: FOLDER + n for n in XML}, **NOTES}


# ---- fetch -----------------------------------------------------------------------------------------------------
def fetch(accept=False):
    RAW.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for name, path in FILES.items():
        target = RAW / (name + ".gz" if name.endswith(".xml") else name)
        if target.exists():
            print(f"{name}: already here")
            continue
        data = dictfetch.get(BASE + path)
        digest = hashlib.sha256(data).hexdigest()
        if name not in pins and not accept:
            sys.exit(f"{name}: no SHA-256 pinned in config/lsj.json. Review the file, then run with --accept.")
        if pins.setdefault(name, digest) != digest:
            sys.exit(f"{name}: the download differs from the pinned SHA-256")
        target.write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".xml") else data)
        PINS.write_text(json.dumps({"commit": COMMIT, **{k: v for k, v in pins.items() if k != "commit"}}, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")
        print(f"{name}: {len(data) / 1e6:.1f} MB")


def read(name):
    """The original bytes of a file, refused if they are not the pinned ones."""
    stored = RAW / (name + ".gz" if name.endswith(".xml") else name)
    data = limits.inflate(stored.read_bytes(), name, wbits=31) if name.endswith(".xml") else stored.read_bytes()
    if hashlib.sha256(data).hexdigest() != json.loads(PINS.read_text(encoding="utf-8"))[name]:
        sys.exit(f"{stored} differs from the SHA-256 in config/lsj.json")
    return data


# ---- beta code -------------------------------------------------------------------------------------------------
LETTERS = dict(zip("abgdezhqiklmncoprstufxyw", "αβγδεζηθικλμνξοπρστυφχψω"), v="ϝ")
MARKS = {")": "̓", "(": "̔", "/": "́", "\\": "̀", "=": "͂", "+": "̈", "|": "ͅ", "_": "̄", "^": "̆"}
ORDER = "+)(/\\=_^|"  # diaeresis, breathing, accent, length mark, iota subscript


def beta(text):
    """Perseus beta code -> Unicode (NFC). Letters are a-z; `*` before a letter makes it a capital, and the marks may stand
    before or after the letter. A sigma not followed by a letter is final, unless written s1 (medial), s2 (final) or s3
    (lunate). Anything that is not beta code (punctuation, numerals, accented Latin letters) is passed through."""
    out, i, n = [], 0, len(text)
    while i < n:
        j, capital, marks = i, text[i] == "*", ""
        if capital:
            j += 1
            while j < n and text[j] in MARKS:
                marks += text[j]
                j += 1
        if j < n and text[j] in LETTERS:
            letter = text[j]
            j += 1
            while j < n and text[j] in MARKS:
                marks += text[j]
                j += 1
            if letter == "s":
                digit = text[j] if j < n and text[j] in "123" else ""
                j += bool(digit)
                nxt = text[j] if j < n else ""
                greek = {"1": "σ", "2": "ς", "3": "ϲ"}.get(digit) or ("σ" if nxt.isascii() and (nxt.islower() or nxt == "*") else "ς")
            else:
                greek = LETTERS[letter]
            out.append((greek.upper() if capital else greek) + "".join(MARKS[m] for m in sorted(set(marks), key=ORDER.index)))
            i = j
        else:
            out.append(text[i])
            i += 1
    return unicodedata.normalize("NFC", "".join(out).replace("'", "’"))


# ---- the entries -----------------------------------------------------------------------------------------------
def clean(s):
    """Source text must not be read as markup."""
    return (s or "").replace("*", "∗").replace("{", "(").replace("}", ")")


BREAK = "\x00"  # where a numbered sense starts; the source's own line breaks are only layout


def lines(s):
    return "\n".join(x for x in (" ".join(line.split()) for line in s.split(BREAK)) if x)


def render(e, greek=False):
    """The text of an element, its Greek (lang="greek") turned into Unicode."""
    greek = greek or e.get("lang") == "greek"
    piece = lambda t: clean(beta(t or "") if greek else t)  # noqa: E731  (the site's markup characters are made harmless last)
    out = [piece(e.text)]
    for child in e:
        tag = child.tag
        inner = render(child, greek)
        if tag == "pb":
            pass
        elif tag == "sense":
            n = child.get("n", "")
            out.append(f"{BREAK}{n}. {inner}" if n else f"{BREAK}{inner}")
        elif tag in ("tr", "hi") and inner.strip() and "*" not in inner:
            stripped = inner.strip()
            out.append(inner.replace(stripped, f"*{stripped}*", 1))
        else:
            out.append(inner)
        out.append(piece(child.tail))
    return "".join(out)


def entries():
    """[(headword, text)] of every <entryFree>, in file order, with the number of entries each file holds."""
    out, per_file = [], {}
    for name in XML:
        root = ET.fromstring(read(name))
        found = 0
        for e in root.iter("entryFree"):
            found += 1
            head = re.sub(r"\d+$", "", e.get("key", ""))  # key "a)gaqo/s" ; a trailing number only tells homographs apart
            head = beta(head)
            out.append((head, lines(render(e))))
        per_file[name] = found
        root.clear()
    return out, per_file


META = {
    "id": "lsj", "type": "lexicon", "kind": "dictionary", "lang": "grc", "gloss_lang": "en", "order": 3,
    "name": "Liddell-Scott-Jones: A Greek-English Lexicon (Perseus)", "short": "LSJ",
    "description": "The standard lexicon of classical and later Greek (9th edition, 1940), in the Perseus digital edition. "
                   "Covers Homer to the Church Fathers, so it answers for Josephus and the Apostolic Fathers.",
    "license": "CC BY-SA 4.0", "share_alike": True, "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    "attribution": "Henry George Liddell and Robert Scott, A Greek-English Lexicon, revised and augmented throughout by Sir Henry "
                   "Stuart Jones with the assistance of Roderick McKenzie (Oxford: Clarendon Press, 1940). Digital edition: "
                   "Perseus Digital Library, Tufts University (http://www.perseus.tufts.edu/), CC BY-SA 4.0, source files at "
                   "https://github.com/PerseusDL/lexica. Changes: the Greek, written in beta code in the source, is converted to "
                   "Unicode; the markup is reduced to plain text with italics; the citation links are not kept.",
    "source_url": "https://github.com/PerseusDL/lexica", "commit": COMMIT,
    "source": "scripts/lsj.py", "managed": "dictionaries", "file": "dictionary.json.gz",
}


def build():
    found, per_file = entries()
    rows = [[h, t, ""] for h, t in found if h and t]
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (OUT / "dictionary.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))
    (OUT / "meta.json").write_text(json.dumps(META, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"lsj: {len(rows)} entries of {sum(per_file.values())} in the source, {len(data) / 1e6:.1f} MB, "
          f"{(OUT / 'dictionary.json.gz').stat().st_size / 1e6:.1f} MB packed")


if __name__ == "__main__":
    cmd = (sys.argv[1:2] or [""])[0]
    if cmd == "fetch":
        fetch("--accept" in sys.argv)
    elif cmd == "import":
        build()
    else:
        sys.exit(__doc__)
