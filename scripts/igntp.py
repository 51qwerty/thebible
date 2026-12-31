#!/usr/bin/env python3
"""Import the University of Birmingham's transcriptions of Greek manuscripts of Galatians, Ephesians and
2 Thessalonians (International Greek New Testament Project and others).

  python3 scripts/igntp.py fetch     download the datasets and pack their XML files into sources/igntp/
  python3 scripts/igntp.py import    write content/manuscript/igntp-transcriptions/ from it (no network)

Source: research data on https://edata.bham.ac.uk, each record marked CC BY 4.0. A file whose own header asks for
non-commercial use only is left out, as is a manuscript that scripts/cntr.py already shows for that book, and the
printed base text each set was compared against.

What is shown is the text of each verse with the usual editorial signs. No letter is added, dropped or changed. Manuscripts that
read a verse exactly alike share one line, with all their numbers on it.

Romans (record 1111) is not imported: its file is larger than the site's size limit (scripts/build.py) as long as the
reader loads a book's readings in one file.
Left out: page, column and line breaks, titles and closing lines, running heads, chapter numbers, marks in the margin,
commentary and the transcribers' notes.
"""
import hashlib
import io
import json
import lzma
import re
import shutil
import sys
import tarfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "igntp"
OUT = ROOT / "content" / "manuscript" / "igntp-transcriptions"
CNTR = ROOT / "content" / "manuscript" / "cntr-transcriptions" / "readings"
SITE = "https://edata.bham.ac.uk"
# book: (record, file in the record)
SETS = {
    "Gal": (1107, "1107/7/Galatians-transcriptions.zip"),
    "Eph": (1109, "1109/7/Ephesians-transcriptions.zip"),
    "2Thess": (510, "510/1/transcriptions.zip"),
}
T = "{http://www.tei-c.org/ns/1.0}"
DOT, BAR = "\u0323", "\u0305"
SKIP = {"note", "pb", "cb", "lb", "fw", "num", "handShift", "space"}
HANDS = {"firsthand": "first hand", "corrector": "corrector", "corrector1": "first corrector", "corrector2": "second corrector",
         "corrector3": "third corrector"}
ALT = {"alt": "or", "comm": "in the commentary"}


def marked(text, marks):
    """The letters of `text`, without the file's layout white space, each followed by the marks in force."""
    return "".join(ch + marks for ch in text or "" if not ch.isspace())


def letters(e, marks=""):
    """The inside of one word (or of an element within it): no white space."""
    out = [marked(e.text, marks)]
    for c in e:
        out.append(part(c, marks))
        out.append(marked(c.tail, marks))
    return "".join(out)


def part(e, marks):
    tag = e.tag.removeprefix(T)
    if tag in SKIP:
        return ""
    if tag == "gap":
        return "⋯"
    if tag == "supplied":
        return f"[{letters(e, marks)}]"
    if tag == "unclear":
        return letters(e, marks + DOT)
    if tag == "hi":
        return letters(e, marks + BAR if e.get("rend") == "overline" else marks)
    if tag == "ex":
        rend = (e.get("rend") or "").strip()
        if rend in ("¯", "‾", BAR):  # the line the scribe wrote, standing for the letter nu
            return "¯"
        if rend == "ϗ":
            return rend
        if rend:
            raise ValueError(f"unknown abbreviation {rend!r}")
        return f"({letters(e, marks)})"
    if tag in ("w", "pc", "abbr", "c", "seg"):
        return letters(e, marks)
    raise ValueError(f"unknown element <{tag}> in a word")


def loose(text):
    """Letters or a mark that the file has between two words, outside any <w>: they are part of the transcription."""
    return (text or "").split()


def pieces(e, in_reading=False, margin=False):
    """The words, marks and signs of a verse (or of one hand's reading), in order."""
    out = loose(e.text)
    for c in e:
        tag = c.tag.removeprefix(T)
        if tag in SKIP:
            pass
        elif tag == "w":
            out.append(letters(c))
        elif tag == "pc":
            if not margin:  # a mark in the margin, outside any correction, is not part of the text
                out.append(letters(c))
        elif tag == "gap":
            out.append("⋯")
        elif tag == "seg":
            out += pieces(c, in_reading, margin or (not in_reading and c.get("type") == "margin"))
        elif tag == "surplus":  # written in the manuscript, and marked by the transcriber as not belonging
            out.append("{" + " ".join(p for p in pieces(c, in_reading, margin) if p) + "}")
        elif tag == "supplied":
            out.append("[" + " ".join(p for p in pieces(c, in_reading, margin) if p) + "]")
        elif tag in ("hi", "unclear", "ex", "abbr", "c"):
            out.append(part(c, ""))
        elif tag == "app":
            readings = []
            for r in c:
                if r.tag != T + "rdg":
                    raise ValueError("something other than <rdg> inside <app>")
                hand = HANDS.get(r.get("hand"), r.get("hand"))
                if r.get("type") in ALT:
                    hand = f"{ALT[r.get('type')]}, {hand}"
                readings.append(f"{hand}: {' '.join(p for p in pieces(r, True) if p) or 'nothing'}")
            out.append(f"⟨{'; '.join(readings)}⟩")
        else:
            raise ValueError(f"unknown element <{tag}>")
        out += loose(c.tail)
    return out


def verse(ab):
    text = " ".join(p for p in pieces(ab) if p)
    return text if re.sub(r"[⋯\s{}\[\]]", "", text) else ""  # a verse of which only the gap is recorded is not listed


def reference(n):
    """(chapter, verse) of an <ab n=...>, or None for a title or closing line."""
    m = re.fullmatch(r"(?:\w+\.|B\d+K)(\d+)[.V](\d+)", n or "")
    return (int(m[1]), int(m[2])) if m else None


def siglum(name):
    m = re.fullmatch(r"(?:NT_GRC_|14_)([0-9PL]+S?\d?)(?:_\w+)?\.xml", name)
    return m[1] if m else None


def order(s):
    kind = {"P": 0, "L": 3}.get(s[0], 1 if s[0] == "0" else 2)
    return (kind, int(re.search(r"\d+", s)[0]), s)


def noncommercial(root):
    a = root.find(f".//{T}availability")
    return a is not None and re.search(r"non-?commercial|by-nc", " ".join(a.itertext()), re.I) is not None


def cntr_sigla(book):
    f = CNTR / f"{book}.json"
    return {s for rows in json.loads(f.read_text(encoding="utf-8")).values() for s, _ in rows} if f.exists() else set()


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    record = {}
    for book, (number, path) in SETS.items():
        with urllib.request.urlopen(f"{SITE}/{path}", timeout=600) as r:
            data = r.read()
        record[book] = {"url": f"{SITE}/{path}", "sha256": hashlib.sha256(data).hexdigest()}
        buffer = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as z, tarfile.open(fileobj=buffer, mode="w") as t:
            for name in sorted(z.namelist(), key=lambda n: n.split("/")[-1]):
                base = name.split("/")[-1]
                if "__MACOSX" in name or not base.endswith(".xml"):
                    continue
                body = z.read(name)
                info = tarfile.TarInfo(base)
                info.size = len(body)
                t.addfile(info, io.BytesIO(body))
        (RAW / f"{book}.tar.xz").write_bytes(lzma.compress(buffer.getvalue(), preset=9))
    (RAW / "DOWNLOADS.json").write_text(json.dumps(record, indent=1) + "\n")


def files(book):
    with tarfile.open(RAW / f"{book}.tar.xz") as t:
        for member in t:
            yield member.name, t.extractfile(member).read()


def read(book):
    """({(chapter, verse): [[siglum, text]]}, counts) for one book."""
    have, found, counts = cntr_sigla(book), {}, {"shown": 0, "in CNTR": [], "non-commercial": []}
    for name, body in files(book):
        sig = siglum(name)
        if sig is None:
            if "basetext" in name:
                continue
            raise ValueError(f"{book}: unexpected file {name}")
        if sig in have:
            counts["in CNTR"].append(sig)
            continue
        root = ET.fromstring(body)
        if noncommercial(root):
            counts["non-commercial"].append(sig)
            continue
        verses = []
        for ab in root.find(f"{T}text").iter(f"{T}ab"):
            ref = reference(ab.get("n"))
            if ref is None:
                continue
            try:
                text = verse(ab)
            except ValueError as e:
                raise ValueError(f"{name} {ab.get('n')}: {e}")
            if text:
                verses.append((ref, ab.get("part"), text))
        previous = None
        for ref, part_, text in verses:
            if part_ == "F" and previous == ref:  # the second half of a verse given in two pieces
                found[ref][-1][1] += " " + text
            else:
                found.setdefault(ref, []).append([sig, text])
            previous = ref
        counts["shown"] += 1
    for rows in found.values():
        rows.sort(key=lambda r: order(r[0]))  # stable: two readings of one manuscript stay in its order
    return found, counts


def group(rows):
    """[[sigla, text]]: one line for each different reading, in the order of the first manuscript that has it. A
    manuscript that has the verse more than once (lectionaries) keeps lines of its own, so they stay in its order."""
    seen, twice = set(), set()
    for sig, _ in rows:
        (twice if sig in seen else seen).add(sig)
    same = {}
    for i, (sig, text) in enumerate(rows):
        same.setdefault((text, i if sig in twice else None), []).append(sig)
    return [[", ".join(s), text] for (text, _), s in same.items()]


def convert():
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "readings").mkdir(parents=True)
    sigla, total = set(), 0
    for book in SETS:
        found, counts = read(book)
        data = {f"{c}.{v}": group(found[c, v]) for c, v in sorted(found)}
        (OUT / "readings" / f"{book}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        sigla |= {s for rows in found.values() for s, _ in rows}
        n = sum(map(len, found.values()))
        total += n
        print(f"{book}: {counts['shown']} manuscripts, {len(data)} verses, {n} readings; left out: already from CNTR "
              f"{' '.join(counts['in CNTR']) or 'none'}; non-commercial {' '.join(counts['non-commercial']) or 'none'}")
    meta = {
        "id": "igntp-transcriptions", "type": "manuscript", "lang": "grc",
        "name": "Greek manuscripts of Galatians, Ephesians and 2 Thessalonians, verse by verse", "short": "Paul mss",
        "order": 1,
        "description": f"What {len(sigla)} more Greek manuscripts read, most of them later than those under Early manuscripts, as "
                       "transcribed for the International Greek New Testament Project and the University of Birmingham. P numbers are "
                       "papyri, numbers beginning with 0 are uncials, L numbers are lectionaries. Manuscripts that read a verse "
                       "exactly alike share one line. Besides the signs listed below: "
                       "braces mark words the transcriber counts as surplus, and round brackets letters left out by an abbreviation.",
        "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Transcriptions by the International Greek New Testament Project, the ERC CATENA Project and G. Edwards, "
                       "published by the University of Birmingham (edata.bham.ac.uk), CC BY 4.0; some began as transcriptions of the "
                       "Institut für Neutestamentliche Textforschung. Changed here: the markup is shown as editorial signs, and page, "
                       "column and line breaks, titles, margins and notes are left out.",
        "source_url": f"{SITE}/{SETS['Gal'][0]}/",
        "links": [{"name": "The transcription files (University of Birmingham)", "url": f"{SITE}/{number}/", "books": [book]}
                  for book, (number, _) in SETS.items()],
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(sigla)} manuscripts, {total} readings")


if __name__ == "__main__":
    {"fetch": fetch, "import": convert}[sys.argv[1]]()
