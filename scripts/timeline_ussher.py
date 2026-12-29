"""James Ussher's Annals of the World (London, 1658) for the timeline: every paragraph the book itself dates.

The text is the Early English Books Online Text Creation Partnership's transcription of the 1658 printing (A64619, CC0), not
the modern rewordings, which are in copyright. A paragraph is dated by the first year printed in its margin: "Year before
Christ", "Year after Christ" or, where only that is given, "Year of the World" (the world's year 2513 is 1491 BC: 4004 less
2513). Where the printer's figure and the year of the world beside it differ, config/timeline.json ("ussher") says which
is right; a paragraph whose only figure is a misprint is left out there, with the reason. The spelling is the book's.
"""
import copy
import re
import xml.etree.ElementTree as ET

import calvin as tcp

LONG = 700  # a longer paragraph is cut after a sentence, and ends with [...]


def one_line(s):
    return " ".join(s.split())


def margin(p):
    """The years beside a paragraph: ([BC or AD years as ISO], [years of the world])."""
    christ, world = [], []
    for x in p.iter(tcp.TEI + "label"):
        seg = x.find(tcp.TEI + "seg")
        if seg is None:
            continue
        unit = one_line("".join(seg.itertext()))
        number = re.match(r"\d+", one_line("".join(x.itertext()))[len(unit):].strip())
        if not number:
            continue
        n = int(number[0])
        if "before Christ" in unit:
            christ.append((1 - n, f"{n} BC"))
        elif "after Christ" in unit:
            christ.append((n, f"AD {n}"))
        elif "World" in unit:
            world.append((n - 4003, n))  # as ISO: 0 is 1 BC
    return christ, world


def words(p):
    """The paragraph without the years in its margin, and its other margin notes."""
    p = copy.deepcopy(p)
    for parent in list(p.iter()):
        before = None
        for x in list(parent):
            if x.tag == tcp.TEI + "label":
                tail = x.tail or ""
                if before is None:
                    parent.text = (parent.text or "") + tail
                else:
                    before.tail = (before.tail or "") + tail
                parent.remove(x)
            else:
                before = x
    text, notes = tcp.block(p)
    flat = lambda s: one_line(s.replace("*", ""))  # noqa: E731
    return flat(text), " ".join(flat(n) for n in notes)


def cut(text):
    if len(text) <= LONG:
        return text
    ends = [m.end() for m in re.finditer(r"[a-z\])][.;:](?= )", text[:LONG]) if m.end() > LONG // 3]
    return text[:ends[-1] if ends else text.rindex(" ", 0, LONG)] + " […]"


def paragraphs(xml, cfg):
    """[(number of the paragraph in the book, ISO year, the year as printed, the year of the world where that is a misprint, text, notes)], and what the config must settle."""
    if b"publicdomain/zero/1.0" not in xml or b"<!DOCTYPE" in xml:
        raise SystemExit("Ussher: no CC0 statement, or a document type declaration")
    root = ET.fromstring(xml)
    out, problems, seen = [], [], set()
    for n, p in enumerate(root.iter(tcp.TEI + "p")):
        christ, world = margin(p)
        if not christ and not world:
            continue
        fix, beside = cfg["misprints"].get(str(n)), None
        printed = christ[0][1] if christ else f"Year of the World {world[0][1]}"
        if fix:
            seen.add(str(n))
            if fix[0] != printed:
                problems.append(f"Ussher, paragraph {n}: the margin has {printed}, not {fix[0]}")
            if fix[1] is None:
                continue
            y = fix[1] if fix[1] > 0 else fix[1] + 1
            beside = fix[2] or None
        else:
            y = christ[0][0] if christ else world[0][0]
            if christ and world and len(christ) == 1 and len(world) == 1 and abs(y - world[0][0]) > 1:
                problems.append(f"Ussher, paragraph {n}: {printed}, but year of the world {world[0][1]}: {words(p)[0][:80]}")
        out.append((n, y, printed, beside, *words(p)))
    problems += [f"Ussher, paragraph {n}: no year there" for n in cfg["misprints"].keys() - seen]
    return out, problems
