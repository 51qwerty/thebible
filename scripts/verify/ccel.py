#!/usr/bin/env python3
"""content/ from CCEL works against the raw ThML in sources/ccel/. Standard library only.

    python3 scripts/verify/ccel.py [work ...]        (default: every work with an importer)

Written apart from the importer: the raw file is read with regular expressions, not an XML parser, and the pin is
checked first. For a dictionary, entry by entry: the headword; all the characters of the definition (white space,
emphasis marks and link markup aside), in order; the scripture links against the raw osisRef; and the credit and link
back to CCEL in meta.json. Counts are printed so they can be compared with the publisher's file.
"""
import gzip
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CCEL_OWN = re.compile(r"^(acknowledge?ments?|indexes?|index of .*|title page|cover|about this book)$", re.I)


def squash(s):
    return "".join(s.split())


def raw_entries(text):
    """[(term, definition text, [osisRef of each scripRef])] from the glossaries outside CCEL's own divisions."""
    body = re.search(r"<ThML\.body[^>]*>(.*)</ThML\.body>", text, re.S).group(1)
    kept = [part for part in re.split(r"(?=<div1\b)", body) if not CCEL_OWN.match((re.match(r'<div1\b[^>]*\btitle="([^"]*)"', part) or [0, ""])[1])]
    out = []
    for part in kept:
        for term, d in re.findall(r"<term\b[^>]*>(.*?)</term>\s*<def\b[^>]*>(.*?)</def>", part, re.S):
            refs = re.findall(r'<scripRef\b[^>]*\bosisRef="([^"]*)"', d)
            d = re.sub(r"<scripCom\b[^>]*/>", "", d)
            d = html.unescape(re.sub(r"<[^>]+>", "", d))
            out.append((html.unescape(re.sub(r"<[^>]+>", "", term)).strip(), d.replace("*", "∗"), refs))
    return out


SCHAFF_LETTER = re.compile(r"^[A-Z]\.?$")
SUBHEAD = re.compile(r"^[IVX]+\.?$")


def raw_schaff(text):
    """[(headword as filed, text, [osisRef], [(n, note text)])] for Schaff's Dictionary: an entry runs from a line-initial
    paragraph that opens with a bold word to the next one, inside the lettered divisions A to Z."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import sword
    body = re.search(r"<ThML\.body[^>]*>(.*)</ThML\.body>", text, re.S).group(1)
    out = []
    for part in re.split(r"(?=<div1\b)", body):
        m = re.match(r'<div1\b[^>]*\btitle="([^"]*)"', part)
        if not m or not SCHAFF_LETTER.match(m.group(1)):
            continue
        marks = [x for x in re.finditer(r"^<p\b[^>]*>\s*<strong\b[^>]*>(.*?)</strong>", part, re.S | re.M)
                 if not SUBHEAD.match(" ".join(html.unescape(re.sub(r"<[^>]+>", "", x.group(1))).split()))]
        lead = html.unescape(re.sub(r"<[^>]+>", "", part[:marks[0].start()]))
        if squash(lead) != squash(m.group(1)):
            raise ValueError(f"text before the first entry of {m.group(1)}: {lead[:60]!r}")
        for a, b in zip(marks, marks[1:] + [None]):
            seg = part[a.start():b.start() if b else len(part)]
            word = " ".join(html.unescape(re.sub(r"<[^>]+>", "", a.group(1))).split())
            refs = re.findall(r'<scripRef\b[^>]*\bosisRef="([^"]*)"', seg)
            notes = [(n, html.unescape(re.sub(r"<[^>]+>", "", t)).replace("*", "\u2217")) for n, t in re.findall(r'<note\b[^>]*\bn="([^"]*)"[^>]*>(.*?)</note>', seg, re.S)]
            seg = re.sub(r"<note\b.*?</note>", "", seg, flags=re.S)
            out.append((sword.title_case(re.sub(r"[\s,.;:]+$", "", word)), html.unescape(re.sub(r"<[^>]+>", "", seg)).replace("*", "\u2217"), refs, notes))
    return out


def expected(entries):
    """What the importer should have made: entries filed under the same letters become one, each with its own heading."""
    groups = {}
    for term, d, refs in entries:
        groups.setdefault(re.sub(r"[^a-z]", "", term.lower()), []).append((term, d, refs))
    out = []
    for g in groups.values():
        if len(g) == 1:
            out.append((g[0][0], squash(g[0][1]), g[0][2]))
        else:
            text = "".join(squash(f"{t}(%d of %d entries with this name)" % (i, len(g))) + squash(d) for i, (t, d, _) in enumerate(g, 1))
            out.append((g[0][0], text, [r for _, _, rs in g for r in rs]))
    return out


def plain(definition):
    definition = re.sub(r"\{([^|{}]+)\|([^{}]*)\}", r"\2", definition)
    return squash(re.sub(r"\*([^*]+)\*", r"\1", definition))


def verify(work):
    errs = []
    pin = json.loads((ROOT / "config" / "ccel" / (work.replace("/", "--") + ".json")).read_text(encoding="utf-8"))
    data = gzip.decompress((ROOT / "sources" / "ccel" / (work.replace("/", "--") + ".xml.gz")).read_bytes())
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        errs.append("raw file differs from the pinned SHA-256")
    text = data.decode("utf-8")
    if not re.sub(r"<!--.*?-->|<\?.*?\?>|<!DOCTYPE[^>]*>", "", text, flags=re.S).lstrip().startswith("<ThML"):
        errs.append("the raw file does not start with <ThML")
    rights = re.search(r"<DC\.Rights>(.*?)</DC\.Rights>", text, re.S)
    if (rights.group(1).strip() if rights else "") != pin["rights"]:
        errs.append("the pin's rights text is not the file's DC.Rights")
    if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
        errs.append("not tier A and no confirmation recorded")

    sys.path.insert(0, str(ROOT / "scripts"))
    import ccel
    spec = ccel.WORKS[work]
    d = ROOT / "content" / spec["type"] / spec["id"]
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    for k, want in (("via", ccel.VIA), ("via_url", pin["work_url"]), ("source_url", pin["work_url"])):
        if meta.get(k) != want:
            errs.append(f"meta.json {k} is {meta.get(k)!r}, want {want!r}")
    if pin["work_url"].replace("https://", "") not in meta.get("attribution", ""):
        errs.append("the attribution does not name the CCEL page")
    if "public domain" not in meta.get("license", "").lower():
        errs.append("license is not public domain")

    entries = json.loads((d / "dictionary.json").read_text(encoding="utf-8"))
    notes = []
    if spec["parser"] == "schaff":
        full = raw_schaff(text)
        raws = [(w, t, r) for w, t, r, _ in full]
        notes = {}
        for w, _, _, ns in full:
            notes.setdefault(w, []).extend(ns)
    else:
        raws = raw_entries(text)
    exp = expected(raws)
    nrefs = sum(len(r) for _, _, r in raws)
    print(f"{work}: raw {len(raws)} term/def pairs, {nrefs} scripRef; content {len(entries)} entries (expected {len(exp)})")
    if len(entries) != len(exp):
        errs.append(f"{len(entries)} entries, expected {len(exp)}")
    links = 0
    for e, (term, want, refs) in zip(entries, exp):
        if e["word"] != term:
            errs.append(f"headword {e['word']!r}, raw {term!r}")
        got_text = plain(e["definition"]).replace("\u2022", "")  # a bullet marks a list item
        for n, note in (notes.get(term, []) if notes else []):  # a note is put after its paragraph as [n] text
            got_text = got_text.replace(squash(f"[{n}]" + note), "", 1)
        if got_text != want:
            errs.append(f"{term}: text differs from the raw file")
        got = [m.split("-")[0] for m in re.findall(r"\{([^|{}]+)\|", e["definition"])]
        have = [re.sub(r"^Bible(?:\.\w+)?:", "", r).split()[0].split("-")[0] for r in refs]
        it = iter(have)
        if not all(any(g == h for h in it) for g in got):
            errs.append(f"{term}: links are not the raw osisRefs in order")
        links += len(got)
    print(f"  scripture links {links} of {nrefs} references; {nrefs - links} left as text (a verse the site's text lacks, or not a Bible book it holds)")
    if links > nrefs:
        errs.append("more links than references")
    for e in errs[:30]:
        print("  FAIL", e)
    print("  ok" if not errs else f"  {len(errs)} problem(s)")
    return not errs


def main(works=None):
    sys.path.insert(0, str(ROOT / "scripts"))
    import ccel
    return 0 if all([verify(w) for w in works or list(ccel.WORKS)]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
