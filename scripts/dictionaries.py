#!/usr/bin/env python3
"""Word dictionaries for languages other than English. Standard library only.

    python3 scripts/dictionaries.py fetch    # download into sources/dictionaries/, pinned by SHA-256
    python3 scripts/dictionaries.py import   # convert into content/lexicon/<id>/

Each dictionary is content/lexicon/<id>/dictionary.json.gz: a list of [headword, text, part of speech]. In the text,
*words* are emphasis. A reverse dictionary (Tagalog) is made by turning a dictionary inside out. Reports how much of the
Bible text of its language each one covers when built (scripts/build.py).
"""
import bisect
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
import limits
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


def italics(text):
    return re.sub(r"_([^_]+)_", lambda g: "*" + " ".join(g.group(1).split()) + "*", text)


def front_matter(section):
    """A preface or the key to the signs: a paragraph is a run of lines up to a blank one, and a row of the table of
    abbreviations stays a line, an em space between its columns. The printed rules of asterisks are left out."""
    out = []
    for block in re.split(r"\n\s*\n", section):
        lines = [x.strip() for x in block.split("\n") if x.strip() and not re.fullmatch(r"[\s*]+", x)]
        if not lines:
            continue
        table = lines[0].startswith("_Abrev._")
        # "∗" for the printed asterisk, which would otherwise read as the start of italics
        rows = [italics(x).replace("* O asterisco", "\u2217 O asterisco") for x in (lines if table else [" ".join(lines)])]
        out += [re.sub(r" {2,}", "\u2003", x) if table else " ".join(x.split()) for x in rows]
    return "\n".join(out)


def figueiredo():
    text = dictfetch.read("figueiredo.txt").decode("utf-8-sig").replace("\r", "")
    key = text.index("\nCHAVE DE SINAES E ABREVIATURAS\n")
    letter_a = text.index("\n\nA\n\n", key)  # the heading under which the dictionary starts
    yield "CHAVE DE SINAES E ABREVIATURAS", front_matter(text[key:letter_a].split("\n", 2)[2]), ""
    text = text[letter_a + len("\n\nA\n\n"):text.index("\nNotas:\n")]
    appendix = text.index("\nAPPENSO GEOGRÁPHICO\n")  # its preface is an entry of its own; its list of names has entries
    heads = list(re.finditer(r"(?m)^(?:\* )?\*([^*\n]+)\*,(?:\^\d+)?", text))
    for m, after in zip(heads, heads[1:] + [None]):
        end = after.start() if after else len(text)
        if m.start() < appendix < end:
            preface = re.sub(r"\n+A\s*$", "", text[appendix:end].rstrip())  # less the letter heading of its names
            yield "APPENSO GEOGRÁPHICO", front_matter(preface.split("\n", 2)[2]), ""
            end = appendix
        body = italics(text[m.end():end]).strip(" \n")
        body = paragraphs(body)
        pos = "v" if re.search(r"\*v\.", body[:80]) else ""
        yield m.group(1).strip(), body, pos


def calderon():
    """English -> [Spanish, Tagalog] entries of Calderón's dictionary."""
    text = dictfetch.read("calderon.txt").decode("iso-8859-1").replace("\r", "")
    # "Word, n. [pronunciation]" after a blank line; the part of speech may lack its stop, or be missing ("Ma, [ma]")
    heads = list(re.finditer(r"(?m)^(?:([A-Z][A-Za-z' -]*?), ((?:[a-z]+\.[ ,&]*)+)"
                             r"|(?<=\n\n)([A-Z][^\[\]\n]{0,45}?),?[ \t]*((?:\b(?:adj|adv|and|conj|int|n|pl|prep|pron|v)\b"
                             r"[.:]?[ \t]*(?:(?:y|ó|&amp;)[ \t]*)?)*))[ \t]*\[[^\]\n]*\]\s*$", text))
    for m, after in zip(heads, heads[1:] + [None]):
        block = text[m.end(): after.start() if after else len(text)].split("\n\n\n")[0]
        lines = paragraphs(block.strip()).split("\n")
        if len(lines) >= 2:
            yield (m.group(1) or m.group(3)).strip(), (m.group(2) or m.group(4) or "").strip(" ,&"), " ".join(lines[1:])


# words that join a gloss together and translate nothing by themselves
TL_STOP = set("ang ng sa na at ay mga o ó si ni kay may mag nang pag ka pa din rin lang ito iyon isang isa hindi di ukol "
              "nauukol bagay tao gaya para kung kahit tulad wala mayroon".split())


def reverse(entries):
    """Calderón inside out: for each Tagalog word, the English words it is used to translate. An English word whose
    Tagalog gloss is that word alone comes first; then those where it is only part of a longer gloss."""
    index, shown = {}, {}
    for english, pos, tagalog in entries:
        line = f"*{english}* ({pos}) {tagalog}" if pos else f"*{english}* {tagalog}"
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
    part = lambda end: limits.member(z, next(n for n in z.namelist() if n.endswith(end)))
    idx, dat, zdx, zdt = part(".idx"), part(".dat"), part(".zdx"), part(".zdt")
    blocks = list(struct.iter_unpack("<II", zdx))
    cache, out, lost = {}, [], 0
    for offset, size in struct.iter_unpack("<II", idx):
        key, _, rest = dat[offset:offset + size].partition(b"\r\n")
        block, entry = struct.unpack("<II", rest[:8])
        try:
            if block not in cache:
                o, n = blocks[block]
                cache[block] = limits.inflate(zdt[o:o + n])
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


# ---- Real Academia Española 1914 (OCR) -----------------------------------------------------------------------
RAE_HEAD = re.compile(
    r"(?m)^(?:[*»•■♦'|‘’¡“”«_·$~+.0-9-]|[A-ZÍ] (?=[A-ZÁÉÍÓÚÑ][a-z])| ){0,4}([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñü]*)((?:,\s*[a-záéíóúñA-ZÁÉÍÓÚÑ]{1,8}){0,4})"
    r"(?:(?P<sure>[.,!](?=\s*\(|\s+(?:adj|adv|amb|art|com|conj|expr|interj|prep|pron|[mfanr]|p\. ?[ap])\s?\.))"
    r"|\.(?=\s+[A-ZÁÉÍÓÚÑ]|\s*$))")
# abbreviations that open a line inside an entry and could pass for a headword
RAE_ABBR = set("Anat Ant Arq Astrol Astron Bot Carp Cir Com Del Dep Fam Farm Fig Fil For Fort Fís Geod Geog Geol Geom Germ Gram "
               "Impr Mar Mat Med Met Mil Min Mit Mont Mús Persp Pint Poét Quím Ret Teol Topogr Usáb Zool Ú".split())
# "||" parts two senses; the OCR also reads it as [| |] 1] Il and the like
RAE_SENSE = re.compile(r"\s*(?:[\[\]¡!1{(]?\|[|\]\)¡!}]?|1\]|\[\]|(?<=[.:]) (?:Il|ll|li|Ii)(?= ))\s*")


def spanish_order(word):
    """The alphabet of 1914: ch and ll are letters of their own, after c and l; ñ follows n."""
    return fold(word, "es").replace("ch", "c{").replace("ll", "l{").replace("ñ", "n{")


def in_order(keys):
    """Indexes of a longest run (not necessarily unbroken) that is in alphabetical order."""
    tails, at, back = [], [], []
    for i, key in enumerate(keys):
        n = bisect.bisect_right(tails, key)
        tails[n:n + 1] = [key]
        at[n:n + 1] = [i]
        back.append(at[n - 1] if n else None)
    out, i = set(), at[-1] if at else None
    while i is not None:
        out.add(i)
        i = back[i]
    return out


# letters the OCR takes for one another in the bold type of the headwords: (what it read, what is printed)
RAE_MISREAD = ((r"atf$", "ar"), (r"(?<=[aei])f$", "r"), (r"tf", "f"), (r"[tñí]", "f"), (r"(?<=[aeiouil])[ií](?![aeiouáéíóú])", "l"), (r"ii", "u"), (r"rn", "m"))


def repair(word, low, high):
    """A headword that is out of alphabetical order, with one misread letter put right if that puts it between its
    neighbours; otherwise unchanged."""
    for read, printed in RAE_MISREAD:
        for m in re.finditer(read, word, re.I):
            new = word[:m.start()] + (printed if m.start() else printed.upper()) + word[m.end():]
            if low <= spanish_order(new) <= high:
                return new
    return word


def rae_heads(part):
    """[(match, headword)] of the entries in one alphabet."""
    heads = list(RAE_HEAD.finditer(part))
    keys = [spanish_order(m.group(1)) for m in heads]
    good = in_order(keys)
    high, after = [None] * len(heads), "}"
    for i in reversed(range(len(heads))):
        high[i] = after
        after = keys[i] if i in good else after
    out, low = [], ""
    for i, m in enumerate(heads):
        word = m.group(1)
        word = word[0] + word[1:].lower()  # the OCR mixes capitals in: AñO
        # a line that certainly opens an entry starts one even out of order (a misread headword, a scrambled column),
        # so that its text is not added to the entry before it
        if i in good:
            low = keys[i]
            # an abbreviation is the word of that spelling only where an etymology or its own heading follows
            if word not in RAE_ABBR or m.group("sure") and (word == "Del" or part[m.end():].lstrip().startswith("(")):
                out.append((m, word))
        elif m.group("sure") and word not in RAE_ABBR and word != "Ú":
            out.append((m, repair(word, low, high[i])))
    return out


def rae_clean(text):
    text = re.sub(r"(?m)^[ \t]*(?:[A-ZÁÉÍÓÚÑ]{2,4}|\d{1,4})[ \t.]*$", "", text)  # running heads and page numbers
    text = re.sub(r"(?<=[a-záéíóúñü])-[ \t]*\n\s*(?=[a-záéíóúñü])", "", text)
    text = " ".join(text.split()).translate(str.maketrans("{}*", "()'"))
    junk = r"""^(?:[\s'’‘"»«•■♦►^°>)\]\[\\<.,;:?+*|0-9-]|¡(?=[\s0-9]))+"""  # what is left of a sense number
    senses = (re.sub(junk, "", x) for x in RAE_SENSE.split(text))
    return "\n".join(x for x in senses if x)


def fixes(name):
    """Hand corrections of misread headwords, kept beside the dictionary so that a new import keeps them."""
    path = LEXICON / name / "fixes.tsv"
    rows = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return dict(row.split("\t") for row in rows if row and not row.startswith("#"))


def rae():
    text = dictfetch.read("rae1914.txt").decode("utf-8").replace("\r", "")
    text = text[re.search(r"(?m)^A\.\s+f\.\s", text).start():  # past the title pages
                text.index("\nREGLAS PARA LA FORMACIÓN")]  # before the rules and errata at the back
    cut = re.search(r"\n\s*Acechanza\. f\.", text).start()  # the supplement starts its own alphabet
    fixed = fixes("rae1914")
    for part in (text[:cut], text[cut:]):
        heads = [(m, fixed.get(word, word)) for m, word in rae_heads(part)]
        for (m, word), after in zip(heads, heads[1:] + [None]):
            fem = " ".join(m.group(2).lstrip(",").split()).lower()  # Bueno, na; Nuestro, tra, tros, tras
            body = rae_clean(part[m.end(): after[0].start() if after else len(part)])
            if not body or not re.search("[a-záéíóúñ]", word) and len(word) > 1:
                continue
            what = re.sub(r"^\([^)]{0,200}\)\s*", "", body)
            verb = re.search(r"(?:[aeií]r)(?:se)?$", word.lower()) and not re.match(r"(?:m|f|adj|adv)\s?\.", what)
            yield word, (f"*{word}, {fem}.* " if fem else "") + body, "v" if verb else ""


WORKS = {
    "rae1914": (rae, {
        "name": "Real Academia Española: Diccionario de la lengua castellana (1914)", "short": "RAE 1914", "lang": "es",
        "gloss_lang": "es", "order": 9,
        "description": "Spanish dictionary of the Royal Spanish Academy, 14th edition. Read by machine from a scan and not "
                       "proofread: expect misread letters, above all in etymologies and abbreviations.",
        "attribution": "Real Academia Española, Diccionario de la lengua castellana, 14th edition (Madrid, 1914). "
                       "Uncorrected OCR of the Internet Archive's scan of the 1914 printing."}),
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


# The page a reader is sent to for each original: the pinned file in dictfetch.FILES, or the work's own page
SOURCE_URL = {
    "rae1914": "https://archive.org/details/diccionariodelal0000unse_q9u2",
    "figueiredo": dictfetch.FILES["figueiredo.txt"],
    "calderon": dictfetch.FILES["calderon.txt"],
    "radak": "https://www.sefaria.org/Sefer_HaShorashim",
    "swe1917": dictfetch.FILES["Swe1917Of.zip"],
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
            "source_url": SOURCE_URL[name], "managed": "dictionaries", "file": "dictionary.json.gz"}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  {name}: {len(entries)} entries, {(d / 'dictionary.json.gz').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    cmd, names = (sys.argv[1:2] or ["import"])[0], sys.argv[2:]
    if cmd == "fetch":
        dictfetch.fetch([n for n in names if n != "--accept"], "--accept" in names)
    elif cmd == "import":
        for n in names or WORKS:
            build(n)
    else:
        sys.exit(__doc__)
