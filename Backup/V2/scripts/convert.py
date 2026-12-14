"""Converters that turn common upstream formats into this project's source formats.

Tagged text ("tagged-1") is what the site reads for word-level data:
    {"format": "tagged-1", "books": [{"osisID": "Gen", "chapters": [
        {"n": 1, "verses": [{"n": 1, "w": [[text, post, strongs, morph, lemma], ...]}, {"n": 2, "t": "plain text"}]}]}]}
A token is [text, post, strongs, morph, lemma]; trailing empty items are dropped. `post` is punctuation attached
after the word. `strongs` is a space-separated list such as "H430" or "G976".
"""
import csv
import re
import xml.etree.ElementTree as ET

from canon import ORDER, osis_id

STRONG = re.compile(r"strong:([HG])0*(\d+)", re.I)
MAQAF = "\u05be"
OPENERS = set("“‘([«¿¡")
SKIP = {"note", "rdg"}


def _ids(lemma):
    out = []
    for letter, n in STRONG.findall(lemma or ""):
        letter, n = letter.upper(), int(n)
        # H8674+ / G5624+ in some modules are grammar codes, not lexicon entries
        if 0 < n <= (8674 if letter == "H" else 5624):
            out.append(f"{letter}{n}")
    return out


def _trim(tok):
    while len(tok) > 1 and not tok[-1]:
        tok.pop()
    return tok


def render(tokens):
    """Plain text of a token list."""
    return "".join(t[0] + (t[1] if len(t) > 1 else "") + ("" if len(t) > 1 and t[1].endswith(MAQAF) else " ")
                   for t in tokens).strip()


def _verse_tokens(verse):
    toks, pend = [], [""]

    def add_text(s):
        for piece in (s or "").split():
            if not any(c.isalnum() for c in piece):
                if piece in OPENERS or not toks:
                    pend[0] += piece
                else:
                    toks[-1][1] += piece
            else:
                toks.append([pend[0] + piece, "", "", "", ""])
                pend[0] = ""

    def walk(e):
        add_text(e.text)
        for c in e:
            tag = c.tag.split("}")[-1]
            if tag == "w":
                word = "".join(c.itertext()).strip()
                if word:
                    toks.append([pend[0] + word, "", " ".join(_ids(c.get("lemma"))), c.get("morph", ""), ""])
                    pend[0] = ""
            elif tag not in SKIP:
                walk(c)
            add_text(c.tail)

    walk(verse)
    return [_trim(t) for t in toks]


def osis_xml_to_tagged(path):
    """OSIS XML with container-style <verse osisID="Gen.1.1">...</verse> elements (as produced by ZefToOsis).
    Word-level <w lemma="strong:H430"> tags become tokens; untagged text becomes plain verse text."""
    root = ET.parse(path).getroot()
    books = {}
    for v in root.iter():
        if v.tag.split("}")[-1] != "verse" or not v.get("osisID"):
            continue
        b, c, n = (v.get("osisID").split()[0].split(".") + ["", ""])[:3]
        if not (b and c.isdigit() and n.isdigit()):
            continue
        toks = _verse_tokens(v)
        if toks:
            books.setdefault(b, {}).setdefault(int(c), {})[int(n)] = toks
    if not books:
        raise ValueError("No <verse osisID=...> containers found. Milestone-style OSIS (sID/eID) is not supported yet.")
    return _pack(books)


def _pack(books):
    out = []
    for b in sorted(books, key=lambda x: ORDER.index(x) if x in ORDER else 999):
        chapters = []
        for c in sorted(books[b]):
            verses = []
            for n in sorted(books[b][c]):
                toks = books[b][c][n]
                if any(len(t) > 2 and t[2] for t in toks):
                    verses.append({"n": n, "w": toks})
                else:
                    verses.append({"n": n, "t": render(toks)})
            chapters.append({"n": c, "verses": verses})
        out.append({"osisID": b, "chapters": chapters})
    return {"format": "tagged-1", "books": out}


def nestle_csv_to_tagged(path):
    """Nestle 1904 style TSV: BCV, text, func_morph, form_morph, strongs, lemma, normalized."""
    books = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        head = [h.strip().lower() for h in next(rows)]
        col = {h: i for i, h in enumerate(head)}
        for r in rows:
            if len(r) < 2:
                continue
            m = re.match(r"(.+?)\s+(\d+):(\d+)", r[col.get("bcv", 0)])
            b = osis_id(m.group(1)) if m else None
            if not b:
                continue
            strongs = " ".join("G" + str(int(n)) for n in re.findall(r"\d+", r[col["strongs"]])) if "strongs" in col and len(r) > col["strongs"] else ""
            morph = r[col["func_morph"]] if "func_morph" in col and len(r) > col["func_morph"] else ""
            lemma = r[col["lemma"]] if "lemma" in col and len(r) > col["lemma"] else ""
            tok = _trim([r[col.get("text", 1)].strip(), "", strongs, morph, lemma])
            books.setdefault(b, {}).setdefault(int(m.group(2)), {}).setdefault(int(m.group(3)), []).append(tok)
    if not books:
        raise ValueError("No rows recognised. Expected tab-separated columns: BCV, text, ..., strongs, lemma.")
    return _pack(books)


def openbible_to_xrefs(path, top=15):
    """openbible.info cross-references.txt: 'From Verse<TAB>To Verse<TAB>Votes' with OSIS-style refs."""
    best = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 3 or not p[2].lstrip("-").isdigit() or p[0].lower().startswith("from"):
                continue
            if int(p[2]) > 0:
                best.setdefault(p[0], []).append((int(p[2]), p[1]))
    return {k: [t for _, t in sorted(v, key=lambda x: -x[0])[:top]] for k, v in best.items()}
