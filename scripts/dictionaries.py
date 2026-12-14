#!/usr/bin/env python3
"""Word dictionaries for languages other than English. Standard library only.

    python3 scripts/dictionaries.py fetch    # download into sources/dictionaries/, pinned by SHA-256
    python3 scripts/dictionaries.py import   # convert into content/lexicon/<id>/

Each dictionary is content/lexicon/<id>/dictionary.json.gz: a list of [headword, text, part of speech]. In the text,
*words* are emphasis. A reverse dictionary (Tagalog) is made by turning a dictionary inside out. Reports how much of the
Bible text of its language each one covers when built (scripts/build.py).
"""
import gzip
import json
import re
import struct
import sys
import zipfile
import zlib
import io
from pathlib import Path

import dictfetch
from lang_rules import PT_CLOSED, fold, final_form

ROOT = Path(__file__).resolve().parent.parent
LEXICON = ROOT / "content" / "lexicon"


def paragraphs(text):
    """Join lines that a plain-text file wrapped, keeping the breaks that end a sense."""
    out = []
    for line in (x.strip() for x in text.split("\n")):
        if line == "*":  # Figueiredo marks a further sense with a lone asterisk
            out.append("•")
        elif line and out and not out[-1].endswith((".", ":", "•", ")")):
            out[-1] += " " + line
        elif line and out and out[-1] == "•":
            out[-1] += " " + line
        elif line:
            out.append(line)
    return "\n".join(out)


def figueiredo():
    text = dictfetch.read("figueiredo.txt").decode("utf-8-sig").replace("\r", "")
    text = text[text.index("\n*A*,^1"):text.index("\nNotas:\n")]
    heads = list(re.finditer(r"(?m)^(?:\* )?\*([^*\n]+)\*,(?:\^\d+)?", text))
    for m, after in zip(heads, heads[1:] + [None]):
        body = text[m.end(): after.start() if after else len(text)]
        body = re.sub(r"_([^_]+)_", lambda g: "*" + " ".join(g.group(1).split()) + "*", body).strip(" \n")
        body = paragraphs(body)
        pos = "v" if re.search(r"\*v\.", body[:80]) else ""
        yield m.group(1).strip(), body, pos


def calderon():
    """English -> [Spanish, Tagalog] entries of Calderón's dictionary."""
    text = dictfetch.read("calderon.txt").decode("iso-8859-1").replace("\r", "")
    heads = list(re.finditer(r"(?m)^([A-Z][A-Za-z' -]*?), ((?:[a-z]+\.[ ,&]*)+)\s*\[[^\]\n]*\]\s*$", text))
    for m, after in zip(heads, heads[1:] + [None]):
        block = text[m.end(): after.start() if after else len(text)].split("\n\n\n")[0]
        lines = paragraphs(block.strip()).split("\n")
        if len(lines) >= 2:
            yield m.group(1).strip(), m.group(2).strip(" ,&"), " ".join(lines[1:])


# words that join a gloss together and translate nothing by themselves
TL_STOP = set("ang ng sa na at ay mga o ó si ni kay may mag nang pag ka pa din rin lang ito iyon isang isa hindi di ukol "
              "nauukol bagay tao gaya para kung kahit tulad wala mayroon".split())


def reverse(entries):
    """Calderón inside out: for each Tagalog word, the English words it is used to translate. An English word whose
    Tagalog gloss is that word alone comes first; then those where it is only part of a longer gloss."""
    index, shown = {}, {}
    for english, pos, tagalog in entries:
        line = f"*{english}* ({pos}) {tagalog}"
        for phrase in re.split(r"[;,.:!?]", re.sub(r"\([^)]*\)", " ", tagalog)):
            words = phrase.split()
            for word in words:
                key = fold(word, "tl")
                if len(key) < 3 or key in TL_STOP or not any(c.isalpha() for c in key):
                    continue
                shown.setdefault(key, word.strip("\"'").lower())
                rank = 0 if len(words) == 1 else 1
                found = index.setdefault(key, {})
                found[line] = min(rank, found.get(line, rank))
    for key, found in index.items():
        lines = sorted(found, key=found.get)
        exact = [x for x in lines if found[x] == 0]
        keep = (exact or lines)[:12]
        head = ("English words that this word translates:" if exact else
                "English words whose translation uses this word among others:")
        yield shown[key], "\n".join([head, *keep]), ""


def zld(path):
    """A SWORD zLD module: [(headword, markup)] and the number of entries that would not decompress."""
    z = zipfile.ZipFile(io.BytesIO(path))
    part = lambda end: z.read(next(n for n in z.namelist() if n.endswith(end)))
    idx, dat, zdx, zdt = part(".idx"), part(".dat"), part(".zdx"), part(".zdt")
    blocks = list(struct.iter_unpack("<II", zdx))
    cache, out, lost = {}, [], 0
    for offset, size in struct.iter_unpack("<II", idx):
        key, _, rest = dat[offset:offset + size].partition(b"\r\n")
        block, entry = struct.unpack("<II", rest[:8])
        try:
            if block not in cache:
                o, n = blocks[block]
                cache[block] = zlib.decompress(zdt[o:o + n])
            data = cache[block]
            o, n = struct.unpack_from("<II", data, 4 + 8 * entry)
            out.append((key.decode("utf-8"), data[o:o + n].rstrip(b"\0").decode("utf-8", "replace")))
        except (zlib.error, IndexError, struct.error):
            lost += 1
    return out, lost


def swedish():
    entries, lost = zld(dictfetch.read("Swe1917Of.zip"))
    if lost:
        print(f"  swedish: {lost} entries cannot be read from the module")
    for word, markup in entries:
        body = re.sub(r'<hi type="italic">(.*?)</hi>', r"*\1*", markup, flags=re.S)
        body = re.sub(r"<lb\s*/?>|</p>", "\n", body)
        body = "\n".join(x for x in (" ".join(l.split()) for l in re.sub(r"<[^>]+>", "", body).split("\n")) if x)
        head = word if word != word.upper() else word.capitalize()
        if body and re.search(r"[^\W\d]", head):
            yield head, body.replace("&quot;", '"').replace("&amp;", "&"), ""


def radak():
    for line in dictfetch.read("radak.jsonl").decode("utf-8").splitlines():
        title, text = json.loads(line)
        parts = []

        def walk(x):
            if isinstance(x, list):
                for y in x:
                    walk(y)
            elif x:
                parts.append(x)

        walk(text)
        body = re.sub(r"<br\s*/?>|</p>", "\n", "\n".join(parts))
        body = re.sub(r"<[^>]+>", "", body).replace("&nbsp;", " ").replace("&quot;", '"').replace("*", "∗")
        body = "\n".join(x for x in (" ".join(l.split()) for l in body.split("\n")) if x)
        head = re.sub(r"\s+[IVX׳״'\" ]+$", "", title).strip()
        if body:
            yield final_form(head), body, ""


WORKS = {
    "figueiredo": (figueiredo, {
        "name": "Figueiredo: Novo Diccionário da Língua Portuguesa (1913)", "short": "Figueiredo", "lang": "pt", "gloss_lang": "pt",
        "order": 10, "description": "Portuguese dictionary by Cândido de Figueiredo, in the spelling of its day.",
        "attribution": "Cândido de Figueiredo, Novo Diccionário da Língua Portuguesa (1913)."}),
    "calderon": (lambda: reverse(calderon()), {
        "name": "Calderón: Tagalog to English (reverse lookup, 1915)", "short": "Calderón", "lang": "tl", "gloss_lang": "en",
        "order": 11, "description": "Made by turning Sofronio Calderón's English-Spanish-Tagalog dictionary inside out: it shows "
                                    "the English words a Tagalog word was used to translate, not a definition.",
        "attribution": "Sofronio G. Calderón, Diccionario Inglés-Español-Tagalog (Manila, 1915), reversed."}),
    "radak": (radak, {
        "name": "Radak: Sefer HaShorashim (Hebrew roots)", "short": "Radak", "lang": "he", "gloss_lang": "he",
        "order": 12, "description": "David Kimhi's medieval Hebrew dictionary of biblical roots, in Hebrew. A rabbinic "
                                    "work of Jewish scholarship, used here for the meaning of words.",
        "attribution": "David Kimhi, Sefer HaShorashim (Berlin 1847). Digital text: Sefaria (Public Domain)."}),
    "swe1917": (swedish, {
        "name": "Ordförklaringar till 1917 års Bibel", "short": "1917 ordlista", "lang": "sv", "gloss_lang": "sv",
        "order": 13, "description": "Explanations of Bible words and subjects, made for the Swedish 1917 translation.",
        "attribution": "Ordförklaringar och sakupplysningar (Swedish Bible, 1917). CrossWire module Swe1917Of."}),
}


def build(name):
    convert, meta = WORKS[name]
    entries = [[w, d, pos] for w, d, pos in convert() if w and d]
    d = LEXICON / name
    d.mkdir(parents=True, exist_ok=True)
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (d / "dictionary.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))
    if name == "figueiredo":  # this transcription lacks some of the commonest words; say so, do not guess at them
        have = {e[0].lower() for e in entries}
        meta = {**meta, "absent": sorted((PT_CLOSED | {"filho", "filhos", "dia", "dias", "pai", "pais"}) - have)}
        print(f"  {name}: no entry in the source for {len(meta['absent'])} basic words, e.g. filho, de, para")
    meta = {"id": name, "type": "lexicon", "kind": "dictionary", "license": "Public domain", **meta,
            "source": "scripts/dictionaries.py", "managed": "dictionaries", "file": "dictionary.json.gz"}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  {name}: {len(entries)} entries, {(d / 'dictionary.json.gz').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    cmd, names = (sys.argv[1:2] or ["import"])[0], sys.argv[2:]
    if cmd == "fetch":
        dictfetch.fetch(names)
    elif cmd == "import":
        for n in names or WORKS:
            build(n)
    else:
        sys.exit(__doc__)
