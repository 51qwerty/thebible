#!/usr/bin/env python3
"""The KJV, ASV, WEB, YLT and Darby texts, Strong's lexicons and Webster's dictionary, made from their originals.

    python3 scripts/originals.py import   # write the content files from sources/
    python3 scripts/originals.py check    # fail if a content file differs from what the originals give

scripts/build.py runs the check. The originals are kept, compressed, in sources/osis-bibles/, sources/strongs/ and
sources/webster/ (see the README.md in each), with the SHA-256 of their uncompressed bytes in config/originals.json.
The same file lists, by name, every place where the content deliberately differs from an original.
Standard library only; no network.
"""
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import errata as corrections  # noqa: E402
import limits  # noqa: E402
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources"
CONTENT = ROOT / "content"
CONFIG = ROOT / "config" / "originals.json"
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
# text these sources hold where a verse is missing; it is never Scripture, so the verse is left out
PLACEHOLDERS = {"dummy verses inserted by amos", "empty verses content detected by amos"}
# Darby's source numbers some verses as the Hebrew and Greek do and leaves empty slots: number them as the KJV does
RENUMBER = {"darby"}


@lru_cache(maxsize=None)
def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def read(name):
    """A file under sources/, uncompressed and checked against its pin."""
    data = limits.inflate((RAW / name).read_bytes(), name, wbits=31)
    if hashlib.sha256(data).hexdigest() != config()["sha256"].get(name):
        raise ValueError(f"sources/{name} differs from the SHA-256 in config/originals.json")
    return data


def words(text):
    return " ".join(text.split())


# ---- Bibles (OSIS) -> the verse JSON in content/bible/<id>/text.json -----------------------------------------------
def bible(item):
    root = ET.fromstring(read(f"osis-bibles/en/{item}.xml.gz"))
    text_el = root.find(OSIS + "osisText")
    head = text_el.find(f"{OSIS}header/{OSIS}work")
    field = lambda tag: words(head.findtext(OSIS + tag, ""))  # noqa: E731
    work = {"osisID": head.get("osisWork"), "type": field("type"), "title": field("title"),
            "creators": [words(e.text) for e in head.findall(OSIS + "creator") if e.text],
            **{k: field(k) for k in ("date", "description", "publisher", "identifier", "source", "language", "rights")}}
    errata, books = corrections.verses("text/" + item), []
    for div in text_el.findall(OSIS + "div"):
        chapters = []
        for chapter in div.findall(OSIS + "chapter"):
            cid, content, n = chapter.get("osisID"), [], 0
            for e in chapter:
                if e.tag == OSIS + "title":
                    content.append({"type": "title", "text": words("".join(e.itertext()))})
                    continue
                if e.tag != OSIS + "verse":
                    raise ValueError(f"{item}: unexpected <{e.tag}> in {cid}")
                ref, text = e.get("osisID"), words("".join(e.itertext()))
                text = errata.pop(ref, text)
                if item in RENUMBER:
                    if not text:
                        continue
                    n += 1
                    ref = f"{cid}.{n}"
                if text in PLACEHOLDERS:
                    continue
                if not text:
                    raise ValueError(f"{item}: {ref} is empty in the source")
                content.append({"type": "verse", "osisID": ref, "text": text})
            book, number = cid.split(".")
            if item in RENUMBER and n != kjv_counts()[(book, int(number))]:
                raise ValueError(f"{item}: {cid} has {n} verses, the KJV {kjv_counts()[(book, int(number))]}")
            chapters.append({"osisID": cid, "content": content})
        books.append({"osisID": div.get("osisID"), "chapters": chapters})
    if errata:
        raise ValueError(f"{item}: errata for verses the source does not have: {', '.join(errata)}")
    return json.dumps({"work": work, "books": books}, ensure_ascii=False, indent=2)


# ---- Strong's Hebrew: HebrewStrong.xml -> hebrew.json -------------------------------------------------------------
def hebrew():
    """The layout the site has always read: each part of an entry as the XML writes it."""
    xml = read("strongs/HebrewStrong.xml.gz").decode("utf-8").replace("\r\n", "\n")
    entries, mapping = {}, {}
    for key, body in re.findall(r'<entry id="(H\d+)">(.*?)</entry>', xml, re.S):
        w = re.search(r"<w\b([^>]*?)(?:/>|>(.*?)</w>)", body, re.S)
        attrs = dict(re.findall(r'([\w:]+)="([^"]*)"', w.group(1)))
        part = lambda tag: "".join(re.findall(rf"<{tag}(?:\s[^>]*)?(?:/>|>.*?</{tag}>)", body, re.S))  # noqa: E731
        entries[key] = {"w": {**{k: attrs.get(k, "") for k in ("pos", "pron", "xlit", "src")}, "w": w.group(2) or ""},
                        **{k: part(k) for k in ("source", "meaning", "usage", "note")}}
        mapping[w.group(2) or ""] = key
    # The content was made from an earlier revision of the XML; these keep it as it was
    for key, fields in config()["hebrew_older"].items():
        for field, value in fields.items():
            entries[key][field] = value
    return json.dumps({"dict": entries, "mapping": mapping}, separators=(",", ":")).replace("/", "\\/")


# ---- Strong's Greek: strongsgreek.xml, in the entry order of the published JavaScript -> greek.js -----------------
def greek():
    root = ET.fromstring(read("strongs/strongsgreek.xml.gz"))
    entries = [e for e in root.iter("entry") if e.find("greek") is not None]
    key = lambda e: f"G{int(e.get('strongs'))}"  # noqa: E731
    lemma = {key(e): e.find("greek").get("unicode") for e in entries}

    def text(el, greek_words):
        out = el.text or ""
        for c in el:
            if c.tag == "strongsref":
                if c.get("language") == "GREEK":
                    ref = f"G{int(c.get('strongs'))}"
                    out += ref + (f" ({lemma[ref]})" if ref in lemma else "")
                else:
                    out += "H" + c.get("strongs")
            elif c.tag == "greek":  # the published JavaScript lost these: "from (much) and (grief;"
                out += c.get("unicode") if greek_words else ""
            else:
                out += text(c, greek_words)
            out += c.tail or ""
        return unicodedata.normalize("NFC", re.sub(r"\s+", " ", out))

    js = read("strongs/strongs-greek-dictionary.js.gz").decode("utf-8")
    start = js.index("{", js.index("var strongsGreekDictionary"))
    end = js.rindex("}") + 1
    published = json.loads(js[start:end])
    for e in entries:
        for tag, field in (("strongs_derivation", "derivation"), ("strongs_def", "strongs_def")):
            el = e.find(tag)
            if el is None:
                continue
            if text(el, False) != published[key(e)][field]:
                raise ValueError(f"{key(e)}: {field} in the XML and the published JavaScript disagree")
            published[key(e)][field] = text(el, True)
    body = json.dumps(published, ensure_ascii=False, separators=(",", ":")).replace("},", "},\n")
    return js[:start] + body + js[end:]


# ---- Webster's: the Project Gutenberg text -> dictionary.json -----------------------------------------------------
WORD_LINE = re.compile(r"[A-Z\-; ]+")
# also a heading when it stands after a blank line: AARON'S ROD, A. F. OF L.
MARKED_LINE = re.compile(r"[A-Z\-;.,' ]*[A-Z][A-Z\-;.,' ]*")


def webster():
    """{headword: definitions}, by the rules of the tool that made the file the site had (main.swift of
    matthewreagan/WebstersEnglishDictionary), with its two faults mended: a heading holding an apostrophe, full stop,
    or comma was not seen, so its entry ran into the one before; and the last line was read twice."""
    lines = read("webster/WebstersEnglishDictionary.txt.gz").decode("utf-8-sig").split("\r\n")
    out, head, definition = {}, None, None

    def finish():
        if head is None or definition is None:
            return
        value = definition.strip()
        for name in head.split(";"):
            name = name.strip().lower()
            if name:
                out[name] = f"{out[name]}\n\n{value}" if name in out else value

    blank, wrapped = True, ""
    for i, line in enumerate(lines):
        line = line.lstrip()
        if not line:
            blank = True
            continue
        marked = blank and MARKED_LINE.fullmatch(line) and "  " not in line and i + 1 < len(lines) and lines[i + 1].strip()
        blank = False
        if marked and not WORD_LINE.fullmatch(line) and WORD_LINE.fullmatch(lines[i + 1]):
            wrapped = line + " "  # a heading too long for one line
        elif marked or WORD_LINE.fullmatch(line):
            finish()
            head, definition, wrapped = wrapped + line, None, ""
        else:
            if line.startswith("Defn: "):
                piece = line  # the label is the transcription's own, so it stays
            elif definition is not None or line.startswith(("1.", "(a)")):
                piece = line
            elif "]1. " in line:  # JEW'S-HARP: its first sense follows the etymology on the same line
                piece = line[line.index("]1. ") + 1:]
            else:
                continue
            if definition is None:
                definition = piece
            else:
                definition += ("" if definition.endswith(" ") else " ") + piece
    finish()
    # The build files "can't" with "cant": headings of letters only go first, so the plain word's meaning leads
    ordered = sorted(out, key=lambda name: not name.isalpha())
    return json.dumps({name: out[name] for name in ordered}, ensure_ascii=False, indent=0)


# ---- import and check ---------------------------------------------------------------------------------------------
OUTPUTS = {
    **{f"bible/{b}/text.json": (lambda b=b: bible(b)) for b in ("kjv", "asv", "web", "ylt", "darby")},
    "lexicon/strongs/hebrew.json": hebrew,
    "lexicon/strongs/greek.js": greek,
    "lexicon/webster1828/dictionary.json": webster,
}


def made():
    """(content file, bytes the originals give) for every item the site has."""
    for name, make in OUTPUTS.items():
        path = CONTENT / name
        if (path.parent / "meta.json").exists():  # an item removed with admin.py is not brought back
            yield path, make().encode("utf-8")


def drift():
    """Error messages for content that no longer matches its originals."""
    errors = []
    try:
        for path, data in made():
            if not path.exists() or path.read_bytes() != data:
                errors.append(f"{path.relative_to(ROOT).as_posix()} differs from its original in sources/ "
                              "(to restore it: python3 scripts/originals.py import)")
    except (OSError, ValueError, KeyError, ET.ParseError) as e:
        errors.append(f"cannot check content against its originals: {e}")
    return errors


def main(argv):
    if argv == ["import"]:
        for path, data in made():
            changed = not path.exists() or path.read_bytes() != data
            if changed:
                path.write_bytes(data)
            print(f"  {path.relative_to(ROOT).as_posix()}: {'written' if changed else 'unchanged'}")
    elif argv == ["check"]:
        errors = drift()
        for e in errors:
            print("ERROR:", e)
        if errors:
            sys.exit(1)
        print("Content matches its originals.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
