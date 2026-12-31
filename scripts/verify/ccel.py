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
    # The appendix after Z is one entry under its printed heading; a page that is only a picture is marked "[image ...]".
    appendix = re.search(r'<div1\b[^>]*\btitle="APPENDIX"[^>]*>\s*<h1\b[^>]*>APPENDIX</h1>(.*?)</div1>', body, re.S)
    if appendix:
        plain_text = html.unescape(re.sub(r"<[^>]+>", "", appendix.group(1))).replace("*", "\u2217")
        refs = re.findall(r'<scripRef\b[^>]*\bosisRef="([^"]*)"', appendix.group(1))
        out.append(("Appendix", re.sub(r"\[image [-\d, ]+\]", "", plain_text), refs, []))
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


# ---- commentaries (CCEL-03 to CCEL-05) -------------------------------------------------------------------------
LEFT_OUT = re.compile(r"^(acknowledge?ments?|indexes|index of (scripture|greek|hebrew|latin|french|german|pages|names)\b.*"
                      r"|(greek|hebrew|latin|french|german) words and phrases|title page|cover|about this book|about the electronic edition)$", re.I)
BREAKS = re.compile(r"\u2003|</?(?:p|div[1-6]?|h[1-6]|li|tr|td|th|table|ol|ul|blockquote|verse|pre|ThML\.body)\b[^>]*>")


def words(s):
    return " ".join(s.split())


def wraps_text(body, m):
    """Whether the division opened at `m` is a "Title Page" that holds other divisions, which is the book's own text."""
    if not re.search(r'\btitle="title page"', m.group(3), re.I):
        return False
    depth = 0
    for d in re.finditer(r"<(/?)(div[1-6])\b([^>]*)>", body[m.start():]):
        if d.group(2) == m.group(2):
            depth += -1 if d.group(1) else 1
            if not depth:
                return False
        elif not d.group(1) and not re.search(r'\btitle="title page', d.group(3), re.I):
            return True
    return False


def raw_paragraphs(text):
    """(paragraphs, footnotes) of a ThML body, outside CCEL's own divisions, as plain words."""
    body = re.search(r"<ThML\.body[^>]*>(.*)</ThML\.body>", text, re.S).group(1)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<style\b[^>]*?(?<!/)>.*?</style>", "", body, flags=re.S)

    def added(m):  # CCEL's remarks are not the book; a quotation mark, verse number or text its scan lost is
        text = words(html.unescape(re.sub(r"<[^>]+>", "", m.group(2))))
        keep = (re.fullmatch(r"[\u201c\u201d]|\d+\.?", text) or text == "Therefore inexcusable art thou, O man."
                or 'reason="MissinginAgesdocument"' in m.group(1))
        return m.group(2) if keep else ""

    body = re.sub(r"<added\b([^>]*?)(?<!/)>(.*?)</added>", added, body, flags=re.S)
    kept, out_until = [], None
    pos = 0
    for m in re.finditer(r"<(/?)(div[1-6])\b([^>]*)>", body):  # cut CCEL's own divisions, nested ones included
        level = int(m.group(2)[3])
        title = re.search(r'\btitle="([^"]*)"', m.group(3))
        if out_until is None and not m.group(1) and title and LEFT_OUT.match(words(html.unescape(title.group(1)))) \
                and not wraps_text(body, m):
            kept.append(body[pos:m.start()])
            out_until, depth = level, 0
        if out_until == level:
            depth += -1 if m.group(1) else 1
            if depth == 0:
                out_until, pos = None, m.end()
    kept.append(body[pos:])
    body = "".join(kept)
    notes = []

    def plain_text(s):
        s = re.sub(r"<br\b[^>]*>|</?l\b[^>]*>", " ", s)
        return words(html.unescape(re.sub(r"<[^>]+>", "", s)).replace("*", "\u2217"))

    def take(m):
        notes.append(plain_text(BREAKS.sub(" ", m.group(1))))
        return ""

    body = re.sub(r"<note\b[^>]*?(?<!/)>(.*?)</note>", take, body, flags=re.S)
    body = re.sub(r"<br\b[^>]*>(?:(?:\s|</?(?:span|b|i|a|pb)\b[^>]*>)*<br\b[^>]*>)+", "\u2003", body)  # two breaks in a row show as a new paragraph
    body = body.replace("&emsp;", "\u2003").replace("&#8195;", "\u2003")
    return [p for p in (plain_text(x) for x in BREAKS.split(body)) if p], [n for n in notes if n]


def content_paragraphs(data):
    paras, notes = [], []
    for chapters in data.values():
        for entries in chapters.values():
            for e in entries:
                for p in re.split("\n\n|\u2003", e["text"]):
                    p = re.sub(r"\{[\w.-]+\|([^{}]*)\}", r"\1", p).replace("*", "")
                    m = re.match(r"\[[0-9]*\] ", p)
                    if m:
                        notes.append(words(p[m.end():]))
                    paras.append(words(p.removeprefix("\u2022 ")))
    return paras, notes


def verify_commentary(spec_id):
    """Every paragraph and footnote of the raw files stands, word for word, in content/, and nothing else does."""
    import collections
    import ccel_commentary
    spec = ccel_commentary.WORKS[spec_id]
    errs, raws, raw_notes = [], collections.Counter(), collections.Counter()
    for work in spec["works"]:
        slug = work.replace("/", "--")
        pin = json.loads((ROOT / "config" / "ccel" / f"{slug}.json").read_text(encoding="utf-8"))
        data = gzip.decompress((ROOT / "sources" / "ccel" / f"{slug}.xml.gz").read_bytes())
        if hashlib.sha256(data).hexdigest() != pin["sha256"]:
            errs.append(f"{work}: raw file differs from the pinned SHA-256")
        if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
            errs.append(f"{work}: not tier A and no confirmation recorded")
        # an em space typed in the file is white space like any other; content's own em spaces part a table's cells
        p, n = raw_paragraphs(re.sub("\u2003|&emsp;|&#8195;|&#x2003;", " ", data.decode("utf-8")))
        raws.update(p)
        raw_notes.update(n)
    d = ROOT / "content" / "commentary" / spec_id
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    if meta.get("via") != "Christian Classics Ethereal Library" or "ccel.org/ccel/" not in meta.get("attribution", "") \
            or not meta.get("source_url", "").startswith("https://ccel.org/ccel/"):
        errs.append("meta.json lacks the credit and link to CCEL")
    paras, _ = content_paragraphs(json.loads(gzip.decompress((d / meta["file"]).read_bytes())))
    # a footnote line is content's own "[n] text"; compare notes apart from the text
    got = collections.Counter(x for x in paras if not re.match(r"\[[0-9]*\] ", x))
    whole = "".join("".join(x.split()) for x in paras)
    missing = raws - collections.Counter(paras)  # a printed paragraph may itself open "[30] "
    extra = [p for p in got if p not in raws and not re.match(r"\[[^\]]{0,6}\]$", p)]
    lost_notes = [n for n in raw_notes if "".join(n.split()) not in whole]
    in_notes = "".join("".join(n.split()) for n in raw_notes)
    extra = [p for p in extra if "".join(p.split()) not in in_notes]  # two line breaks inside a footnote
    print(f"{spec_id}: raw {sum(raws.values())} paragraphs, {sum(raw_notes.values())} footnotes; "
          f"missing {sum(missing.values())}, not in the raw file {len(extra)}, footnotes missing {len(lost_notes)}")
    errs += [f"missing: {p[:100]!r}" for p in list(missing)[:10]] + [f"not in raw: {p[:100]!r}" for p in extra[:10]]
    errs += [f"footnote missing: {p[:100]!r}" for p in lost_notes[:5]]
    for e in errs:
        print("  FAIL", e)
    print("  ok" if not errs else "  problems")
    return not errs


def verify_guide(spec_id):
    """As verify_commentary, for the creeds and catechisms."""
    import collections
    import ccel_guides
    spec = ccel_guides.WORKS[spec_id]
    slug = spec["work"].replace("/", "--")
    pin = json.loads((ROOT / "config" / "ccel" / f"{slug}.json").read_text(encoding="utf-8"))
    data = gzip.decompress((ROOT / "sources" / "ccel" / f"{slug}.xml.gz").read_bytes())
    errs = [] if hashlib.sha256(data).hexdigest() == pin["sha256"] else ["raw file differs from the pinned SHA-256"]
    raws, raw_notes = raw_paragraphs(data.decode("utf-8"))
    d = ROOT / "content" / "guide" / spec_id
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    if meta.get("source_url") != pin["work_url"] or pin["work_url"].replace("https://", "") not in meta.get("attribution", ""):
        errs.append("meta.json lacks the credit and link to CCEL")
    texts = []
    for page in json.loads((d / "guide.json").read_text(encoding="utf-8"))["pages"]:
        for kind, value in page["blocks"]:
            texts += [c for row in value for c in row] if kind == "table" else [value]
    paras, _ = content_paragraphs({"": {"": [{"text": t} for t in texts]}})
    got = collections.Counter(x for x in paras if x and not re.match(r"\[\w*\] ", x))
    want = collections.Counter(x for x in raws if not re.match(r"\[\w*\] ", x))
    missing, extra = want - got, [p for p in got if p not in want and not re.match(r"\[[^\]]{0,6}\]$", p)]
    whole = "".join("".join(x.split()) for x in paras)
    lost = [n for n in raw_notes if "".join(n.split()) not in whole]
    print(f"{spec_id}: raw {len(raws)} paragraphs, {len(raw_notes)} footnotes; missing {sum(missing.values())}, "
          f"not in the raw file {len(extra)}, footnotes missing {len(lost)}")
    errs += [f"missing: {p[:100]!r}" for p in list(missing)[:10]] + [f"not in raw: {p[:100]!r}" for p in extra[:10]]
    errs += [f"footnote missing: {p[:100]!r}" for p in lost[:5]]
    for e in errs:
        print("  FAIL", e)
    print("  ok" if not errs else "  problems")
    return not errs


def node_paragraphs(nodes, paras, notes, buf):
    """The text of background nodes as paragraphs in `paras` and footnotes in `notes`."""
    def flush():
        for p in re.split(r"\n\s*\n|\u2003", "".join(buf)):
            if p.split():
                paras.append(words(p))
        buf.clear()
    for n in nodes:
        if isinstance(n, str):
            buf.append(n.replace("*", "\u2217"))
        elif n[0] == "note":
            inner, sub = [], []
            node_paragraphs(n[2], inner, sub, [])
            notes.append(" ".join(inner + sub))
        elif n[0] == "br":
            buf.append("\n")
        elif n[0] in ("p", "h", "item", "td", "tr", "table", "list", "block", "t"):
            flush()
            if n[0] != "t":
                node_paragraphs(n[1], paras, notes, buf)
                flush()
        else:  # italic and verse lines run on
            buf.append(" " if n[0] == "l" else "")
            node_paragraphs_inline(n[1], paras, notes, buf)
            buf.append(" " if n[0] == "l" else "")
    flush()


def node_paragraphs_inline(nodes, paras, notes, buf):
    for n in nodes:
        if isinstance(n, str):
            buf.append(n.replace("*", "\u2217"))
        elif n[0] == "note":
            inner, sub = [], []
            node_paragraphs(n[2], inner, sub, [])
            notes.append(" ".join(inner + sub))
        elif n[0] == "br":
            buf.append("\n")
        elif n[0] != "t":
            node_paragraphs_inline(n[-1], paras, notes, buf)


def verify_background(spec_id):
    """Every paragraph and footnote of each volume stands in content/, word for word, and nothing else does."""
    import collections
    import ccel_background
    spec = ccel_background.SERIES[spec_id]
    d = ROOT / "content" / "background" / spec_id
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    errs, totals = [], collections.Counter()
    for work in spec["works"]:
        slug, wid = work.replace("/", "--"), work.split("/")[1]
        pin = json.loads((ROOT / "config" / "ccel" / f"{slug}.json").read_text(encoding="utf-8"))
        data = gzip.decompress((ROOT / "sources" / "ccel" / f"{slug}.xml.gz").read_bytes())
        if hashlib.sha256(data).hexdigest() != pin["sha256"]:
            errs.append(f"{work}: raw file differs from the pinned SHA-256")
        if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
            errs.append(f"{work}: not tier A and no confirmation recorded")
        text = data.decode("utf-8")
        text = re.sub(r"<ThML\.head\b.*?</ThML\.head>", "", text[text.index("<ThML.body"):], flags=re.S)
        raws, raw_notes = raw_paragraphs(text)
        doc = json.loads(gzip.decompress((d / f"{wid}.en.json.gz").read_bytes()))
        if doc["source_url"] != pin["work_url"]:
            errs.append(f"{work}: the link back to CCEL is missing")
        paras, notes = [], []
        for book in doc["books"]:
            buf = []
            node_paragraphs(book["nodes"], paras, notes, buf)
        want, got = collections.Counter(raws), collections.Counter(paras)
        missing, extra = want - got, got - want
        whole = "".join("".join(x.split()) for x in notes)
        lost = [n for n in raw_notes if "".join(n.split()) not in whole]
        totals.update(paragraphs=len(raws), footnotes=len(raw_notes), missing=sum(missing.values()), extra=sum(extra.values()), lost=len(lost))
        errs += [f"{work} missing: {p[:100]!r}" for p in list(missing)[:2]] + [f"{work} not in raw: {p[:100]!r}" for p in list(extra)[:2]]
        errs += [f"{work} footnote missing: {p[:100]!r}" for p in lost[:2]]
    url = ccel_background.series_url(spec)
    if meta.get("source_url") != url or url.removeprefix("https://") not in meta.get("attribution", ""):
        errs.append("meta.json lacks the credit and link to CCEL")
    print(f"{spec_id}: raw {totals['paragraphs']} paragraphs, {totals['footnotes']} footnotes; missing {totals['missing']}, "
          f"not in the raw file {totals['extra']}, footnotes missing {totals['lost']}")
    for e in errs[:40]:
        print("  FAIL", e)
    print("  ok" if not errs else "  problems")
    return not errs


def main(works=None):
    sys.path.insert(0, str(ROOT / "scripts"))
    import ccel
    import ccel_commentary
    import ccel_background
    import ccel_guides
    check = {**{w: verify_background for w in ccel_background.SERIES},**{w: verify for w in ccel.WORKS}, **{w: verify_commentary for w in ccel_commentary.WORKS},
             **{w: verify_guide for w in ccel_guides.WORKS}}
    if works is None:  # the build's audit: only the small works (the commentaries and the Fathers take five minutes)
        works = [*ccel.WORKS, *ccel_guides.WORKS]
    return 0 if all([check[w](w) for w in works or list(check)]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
