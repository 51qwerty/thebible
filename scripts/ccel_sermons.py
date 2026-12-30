#!/usr/bin/env python3
"""Sermon collections from CCEL, in the shape the sermon viewer reads (content/sermon/<id>/vol-*.json, scripts/build.py).

    python3 scripts/ccel.py fetch wesley/sermons --accept     # once: pins the file in config/ccel/
    python3 scripts/ccel.py import wesley/sermons             # writes content/sermon/wesley-sermons/
    python3 scripts/verify/ccel_sermons.py                    # compares the content with the raw files

The text is the file's own, in order: every heading, paragraph, quotation, line of verse and footnote of each sermon.
Front matter (title pages, prefaces, contents) and CCEL's indexes are not sermons and are left out. A footnote is marked
[n] where it stands and printed as "[n] text" after its paragraph. A heading that only repeats the sermon's title or
number is left out, because the viewer prints both above the text.
"""
import json
import re
import xml.etree.ElementTree as ET

import ccel
import sword

# Where a file's own scripture link is wrong: {(work, sermon number): (the file's osisRef, the link used, why)}.
# The printed reference stays as the file has it; only the passage the sermon is found under changes.
REF_FIXES = {
    ("whyte/pray", "3"): ("Ps.42.8", "Ps.62.8", 'the text printed at the head is "Ps. lxii. 8"; the file\'s sermon mark says 42:8'),
    ("whitefield/sermons", "5"): ("Ps.14.10-Ps.14.11", "Ps.45.10-Ps.45.11",
                                  'the text quoted, "Hearken, O daughter, and consider", is Psalm 45:10-11; the file prints 14:10-11'),
    ("whitefield/sermons", "6"): ("Ps.55.45", "Ps.105.45",
                                  'the text quoted, "That they might observe his statutes", is Psalm 105:45; Psalm 55 has 23 verses'),
}

WORKS = {
    "wesley/sermons": {
        "id": "wesley-sermons", "order": 2, "level": "div2", "name": "John Wesley: Sermons on Several Occasions", "short": "Wesley",
        "category": "Methodist",
        "author": "John Wesley", "title": "Sermons on Several Occasions", "year": "1746 onward",
        "description": "John Wesley's sermons, in the five series of CCEL's edition.",
    },
    "whitefield/sermons": {
        "id": "whitefield-sermons", "order": 3, "level": "div1", "name": "George Whitefield: Selected Sermons", "short": "Whitefield",
        "category": "Anglican, Calvinistic Methodist",
        "author": "George Whitefield", "title": "Selected Sermons of George Whitefield", "year": "1700s",
        "description": "Selected sermons of George Whitefield.",
    },
    "whyte/pray": {
        "id": "whyte-prayer", "order": 4, "level": "div2", "name": "Alexander Whyte: Lord, Teach Us to Pray", "short": "Whyte",
        "category": "Presbyterian (Free Church of Scotland)",
        "author": "Alexander Whyte", "title": "Lord, Teach Us to Pray", "year": 1922,
        "description": "Alexander Whyte's sermons on prayer.",
    },
    "spurgeon/till_he_come": {
        "id": "spurgeon-communion", "order": 5, "level": "div1", "name": "C. H. Spurgeon: Till He Come", "short": "Till He Come",
        "category": "Baptist",
        "author": "C. H. Spurgeon", "title": "Till He Come: Communion Meditations and Addresses", "year": "1894",
        "description": "C. H. Spurgeon's addresses and meditations at the communion table.",
    },
    "spurgeon/proverbs": {
        "id": "spurgeon-proverbs", "order": 6, "level": "div1", "name": "C. H. Spurgeon: Sermons on Proverbs", "short": "Spurgeon on Proverbs",
        "category": "Baptist",
        "author": "C. H. Spurgeon", "title": "Sermons on Proverbs", "year": "1800s",
        "description": "CCEL's selection of C. H. Spurgeon's sermons on Proverbs. They also appear, from another edition, in the full Spurgeon set.",
    },
}

NOT_SERMONS = re.compile(r"^(title page|prefac\w* note|preface|contents|table of contents|indexes|index of .*)$", re.I)
CONTAINERS = {"div", "div3", "div4", "ul", "ol"}
SKIP = {"scripCom", "pb", "insertIndex"}
BLOCK = {"p", "verse", "blockquote", "table", "argument", "h1", "h2", "h3", "h4"} | CONTAINERS
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
SPURGEON_BOOKS = {"Genesis": "Gen", "Psalm": "Ps", "Song of Solomon": "Song", "Isaiah": "Isa", "Hosea": "Hos", "Matthew": "Matt",
                  "Mark": "Mark", "Luke": "Luke", "John": "John", "1 Cor": "1Cor", "1 Peter": "1Pet", "Revelation": "Rev"}


def divisions(root, level):
    """[(series title, division)] for the divisions that hold one sermon each."""
    body = root.find("ThML.body")
    out = []
    for d1 in body.findall("div1"):
        if NOT_SERMONS.match(d1.get("title", "")):
            continue
        if level == "div1":
            out.append(("", d1))
        else:
            out.extend((d1.get("title", ""), d2) for d2 in d1.findall("div2"))
    return out


def number_notes(div):
    """Put [n] where each footnote stands (n counts from 1 in each sermon)."""
    notes = [e for e in div.iter("note") if "".join(e.itertext()).strip()]  # an empty one (Till He Come) has nothing to mark
    for n, note in enumerate(notes, 1):
        note.tail = f"[{n}]{note.tail or ''}"


def text_of(el, ctx):
    # ccel.inline writes a literal asterisk as U+2217, so that the viewer does not read it as emphasis
    return ccel.inline(el, ctx)


def paragraph(el, ctx, out, kind="p", level=0):
    """One block for `el`, and after it the footnotes that stand in it. A block inside it (verse in a paragraph) splits it."""
    if any(c.tag in BLOCK for c in el):
        piece = ET.Element("x")
        piece.text = el.text

        def flush():
            if (piece.text or "").strip() or len(piece):
                paragraph(piece, ctx, out, kind, level)
        for c in el:
            if c.tag in BLOCK:
                flush()
                block(c, ctx, out)
                piece = ET.Element("x")
                piece.text = c.tail
            else:
                piece.append(c)
        flush()
        return
    before = len(ctx.notes)
    text = text_of(el, ctx)
    if text:
        out.append(["h", level, text] if kind == "h" else [kind, text])
    for n, note in zip(re.findall(r"\[(\d+)\]", text)[-(len(ctx.notes) - before):], ctx.notes[before:]):
        out.append(["p", f"[{n}] {note}"])


def block(el, ctx, out):
    tag = el.tag
    if tag in SKIP:
        return
    if tag == "p":
        paragraph(el, ctx, out)
    elif tag in ("h1", "h2", "h3", "h4"):
        paragraph(el, ctx, out, "h", int(tag[1]))
    elif tag == "verse":
        lines, notes = [], []
        for line in el.iter("l"):
            sub = []
            paragraph(line, ctx, sub, "q")
            lines.extend(b[-1] for b in sub[:1])
            notes.extend(sub[1:])
        if lines:
            out.append(["q", "\n".join(lines)])
        out.extend(notes)
    elif tag == "blockquote":
        sub = []
        if (el.text or "").strip() or any(c.tag not in BLOCK | SKIP for c in el):
            paragraph(el, ctx, sub, "q")
        else:
            for c in el:
                block(c, ctx, sub)
        quoted = [b for b in sub if not re.match(r"\[\d+\] ", b[-1])]
        if quoted:
            out.append(["q", "\n".join(b[-1] for b in quoted)])
        out.extend(b for b in sub if re.match(r"\[\d+\] ", b[-1]))
    elif tag == "table":
        for tr in el.iter("tr"):
            cells = [text_of(c, ctx) for c in tr]
            if any(cells):
                out.append(["p", "\u2003".join(c for c in cells if c)])
    elif tag == "argument":  # CCEL marks each line of Spurgeon's hymns like this: consecutive ones are one quotation
        line = text_of(el, ctx)
        if out and out[-1] is getattr(ctx, "hymn", None):
            out[-1][1] += "\n" + line
        else:
            ctx.hymn = ["q", line]
            out.append(ctx.hymn)
    elif tag in CONTAINERS:
        walk(el, ctx, out)
    elif tag == "li":
        paragraph(el, ctx, out)
    else:
        raise ccel.CcelError(f"unexpected <{tag}> between paragraphs")


def walk(el, ctx, out):
    if (el.text or "").strip():
        raise ccel.CcelError(f"loose text in <{el.tag} id={el.get('id')}>: {el.text.strip()[:40]!r}")
    for c in el:
        block(c, ctx, out)
        if (c.tail or "").strip():
            raise ccel.CcelError(f"loose text after <{c.tag} id={c.get('id')}>: {c.tail.strip()[:40]!r}")


def key(s):
    return re.sub(r"[\W_]+", "", re.sub(r"\[\d+\]", "", s)).casefold()


def titled(s):
    """A heading printed in capitals, with the capitals reduced; any other heading unchanged."""
    if s != s.upper():
        return s
    return re.sub(r"([\u2014-])([a-z])", lambda m: m[1] + m[2].upper(), sword.title_case(s))


def roman(s):
    total, last = 0, 0
    for ch in reversed(s.lower()):
        v = ROMAN[ch]
        total, last = (total - v, last) if v < last else (total + v, v)
    return total


def osis_of(refs):
    return [re.sub(r"Bible:", "", x).replace(":", ".") for x in refs.split()]


def valid(osis, counts):
    for part in osis.split("-"):
        a = part.split(".")
        if (a[0], int(a[1])) not in counts or (len(a) > 2 and not 0 < int(a[2]) <= counts[(a[0], int(a[1]))]):
            return False
    return True


def first_ref(div):
    """The scripRef of the sermon's opening paragraph, which in Whitefield is the text preached on."""
    p = div.find("p")
    return p.find("scripRef") if p is not None else None


def passage(work, n, div, blocks):
    """(the printed reference, [osis]) of the text a sermon is preached on; ('', []) when the file does not say."""
    if work == "spurgeon/till_he_come":
        for b in blocks[:4]:
            m = re.search(r"\u2014 ?((?:[1-3] )?[A-Z][a-z]+(?: of Solomon)?)\.? ([ivxlc]+)\. (\d+)(?:(?:, |[\u2013-])(\d+))?\.?$|^((?:[1-3] )?[A-Z][a-z]+(?: of Solomon)?)\.? ([ivxlc]+)\. (\d+)\.?$", b[-1])
            if m:
                book, c, v, end = m.groups()[:4] if m[1] else (*m.groups()[4:], None)
                o = f"{SPURGEON_BOOKS[book]}.{roman(c)}.{v}"
                return m[0].lstrip("\u2014").strip(), [o + (f"-{SPURGEON_BOOKS[book]}.{roman(c)}.{end}" if end else "")]
        return "", []
    marks = [s for s in div.findall("scripCom") if s.get("type") == "Sermon" and s.get("osisRef")]
    refs = [o for s in marks for o in osis_of(s.get("osisRef"))]
    printed = [s.get("passage", "") for s in marks]
    if work == "whitefield/sermons":
        r = first_ref(div)
        if r is not None:
            printed = ["".join(r.itertext()).strip()]
            refs = refs or osis_of(r.get("osisRef", ""))
    fix = REF_FIXES.get((work, n))
    if fix:
        old, new, _ = fix
        if old not in refs:
            raise ccel.CcelError(f"{work} {n}: the reference to correct is no longer {old}: {refs}")
        refs = [new if r == old else r for r in refs]
        if work == "whyte/pray":  # this label is the file's sermon mark, which is wrong: show the print's
            printed = ["Ps. lxii. 8"]  # as the head prints it
    return "; ".join(x for x in printed if x), refs


def heading_title(work, div, blocks):
    """(number as printed or None, title, the blocks left after the headings that only repeat them)."""
    heads = [b[2] for b in blocks if b[0] == "h"]
    plain = lambda s: re.sub(r"\[\d+\]", "", s).strip()  # noqa: E731
    number = None
    if work == "wesley/sermons":
        lead = []
        for b in blocks:
            if b[0] != "h" and not re.match(r"\[\d+\] ", b[-1]):
                break
            if b[0] == "h":
                lead.append(plain(b[2]))
        m = re.match(r"Sermon (\d+)$", lead[0]) if lead else None
        if m and len(lead) == 1:  # a sermon printed with no title heading (52): the file's title of the division
            lead.append(div.get("title", ""))
        if not m or not lead[1:] or not lead[1]:
            raise ccel.CcelError(f"{work}: no 'Sermon N' and title headings in {div.get('id')}: {lead}")
        number, parts = m[1], lead[1:]
        title = " \u00b7 ".join(titled(p) for p in parts)
        repeated = [key(f"Sermon {number}")] + [key(p) for p in parts]
    else:
        if work == "spurgeon/till_he_come":  # the first heading; the title page's own capitals are reduced
            raw = plain(heads[0])
        elif work == "whyte/pray":  # "IX. HABAKKUK-ON HIS WATCH-TOWER": the number goes, a heading in two lines is one title
            raw = re.sub(r"^[IVXL]+\.?\s+", "", " ".join(plain(h) for h in heads))
        else:
            raw = plain(heads[0]) if heads else re.sub(r"^\d+\. ", "", div.get("title", ""))
        title = titled(raw).rstrip(".;") if raw == raw.upper() else raw
        repeated = [key(title)]
        if work == "whyte/pray":
            repeated += [key(h) for h in heads]
    left, seen = [], set()
    for b in blocks:
        if b[0] == "h" and key(b[2]) in repeated:
            seen.add(key(b[2]))
            continue
        left.append(b)
    return number, title, left


def per_line(s):
    """The viewer reads *emphasis* inside one line only: italics that run over lines of verse are marked line by line."""
    def lines(m):
        return "\n".join(f"*{x}*" if x else x for x in m[1].split("\n"))
    return re.sub(r"\*([^*]+)\*", lines, s)


def split_headings(blocks):
    """CCEL ran Spurgeon's text verse into the heading above it: put them back on two lines. No character changes."""
    out = []
    for b in blocks:
        m = re.match(r"(.*?)[ ]?((?:\u201c(?![A-Z ]+\u201d)|\u201d(?=And )).*\u2014.*)$", b[2], re.S) if b[0] == "h" else None
        if m and m[1] and m[1] == m[1].upper():
            out.append(["h", b[1], m[1]])
            out.append(["p", m[2]])
        else:
            out.append(b)
    return out


def convert(work, data):
    """(volumes, sermons): volumes {n: series title}, sermons in the order of the file."""
    spec = WORKS[work]
    root = ccel.parse(data)
    counts = sword.kjv_counts()
    volumes, sermons = {}, []
    for series, div in divisions(root, spec["level"]):
        if series and series not in volumes.values():
            volumes[len(volumes) + 1] = series
        number_notes(div)
        ctx, blocks = ccel.Ctx(), []
        walk(div, ctx, blocks)
        if work == "spurgeon/till_he_come":
            blocks = split_headings(blocks)
        for b in blocks:
            b[-1] = per_line(b[-1])
        number, title, blocks = heading_title(work, div, blocks)
        n = number or str(len(sermons) + 1)
        ref, osis = passage(work, n, div, blocks)
        bad = [o for o in osis if not valid(o, counts)]
        if bad:
            raise ccel.CcelError(f"{work} {n}: no such verse: {bad} (add to REF_FIXES with the evidence)")
        quote = None
        if work == "wesley/sermons":  # the text verse and its reference stand first: shown as the sermon's text
            i = next((i for i, b in enumerate(blocks) if b[0] != "h" and not re.match(r"\[\d+\] ", b[-1])), None)
            if i is not None and i + 1 < len(blocks) and blocks[i][0] == "p" and blocks[i + 1][0] == "h" \
                    and len(blocks[i][1]) < 600 and re.search(r"\d", blocks[i + 1][2]) and len(blocks[i + 1][2]) < 60:
                quote, ref = blocks[i][1], blocks[i + 1][2]
                del blocks[i:i + 2]
        sermons.append({"id": n, "n": n, "title": title, "vol": next((k for k, v in volumes.items() if v == series), 0),
                        "ref": ref, "osis": osis, "quote": quote, "blocks": blocks})
    if len({s["id"] for s in sermons}) != len(sermons):
        raise ccel.CcelError(f"{work}: two sermons with one number")
    return volumes or {0: spec["title"]}, sermons


def import_sermons(work):
    spec, pin = WORKS[work], ccel.load_pin(work)
    if ccel.tier_of(pin["rights"]) != "A" and not pin.get("tier_b_confirmation"):
        raise ccel.CcelError(f"{work}: tier {ccel.tier_of(pin['rights'])} without a recorded confirmation from CCEL")
    volumes, sermons = convert(work, ccel.raw(work))
    d = ccel.CONTENT / "sermon" / spec["id"]
    d.mkdir(parents=True, exist_ok=True)
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")  # noqa: E731
    meta = {"id": spec["id"], "type": "sermon", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description", "category")},
            **ccel.credit_fields(pin, spec["author"], spec["title"], spec["year"]), "managed": "ccel"}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for old in d.glob("vol-*.json"):
        old.unlink()
    for n, series in volumes.items():
        dump(f"vol-{n:02d}.json", {"vol": n, "series": series, "year": None, "sermons": [s for s in sermons if s["vol"] == n]})
    print(f"  {spec['id']}: {len(sermons)} sermons, {sum(1 for s in sermons if s['osis'])} indexed by passage")
