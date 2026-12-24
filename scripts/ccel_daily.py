"""Daily devotional readings in ThML as a guide opened at today's page, like Daily Light. Standard library only.

    python3 scripts/ccel.py fetch spurgeon/morneve --accept     # once: pins the file in config/ccel/
    python3 scripts/ccel.py import spurgeon/morneve             # writes content/guide/spurgeon-morning-evening/
    python3 scripts/verify/ccel_daily.py                        # compares the content with the raw file

One page per date, "MM.DD", holding the morning and then the evening reading with every heading, text, paragraph and
line of verse of each. CCEL's own title page, indexes and "Go To Evening Reading" links are left out.
"""
import json
import re

import ccel

PART_SIZE = 150_000
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
WORKS = {
    "spurgeon/morneve": {
        "id": "spurgeon-morning-evening", "order": 3, "name": "C. H. Spurgeon: Morning and Evening", "short": "Morning and Evening",
        "author": "C. H. Spurgeon", "title": "Morning and Evening: Daily Readings", "year": "1800s",
        "description": "C. H. Spurgeon's two readings for every day of the year.",
    },
}


def readings(root):
    """[(month, day, "am" or "pm", division)] in the file's order."""
    for month in root.find("ThML.body").findall("div1"):
        if month.get("title") not in MONTHS:
            continue
        for div in month.findall("div2"):
            m = re.fullmatch(r"d(\d\d)(\d\d)(am|pm)", div.get("id", ""))
            if not m or MONTHS[int(m[1]) - 1] != month.get("title"):
                raise ccel.CcelError(f"unexpected division {div.get('id')}")
            yield int(m[1]), int(m[2]), m[3], div


def blocks_of(div, ctx):
    out = []
    for el in div:
        if el.tag in ("a", "scripCom", "pb") or (el.tag == "p" and el.get("class") == "crossref"):
            continue  # anchors, and CCEL's link to the other reading of the day
        if (el.tail or "").strip():
            raise ccel.CcelError(f"{div.get('id')}: loose text")
        if el.tag == "h2":
            out.append(["h", " ".join("".join(el.itertext()).split())])
        elif el.tag == "verse":
            lines = [ccel.inline(x, ctx) for x in el.iter("l")]
            out.append(["p", "\n".join(x for x in lines if x)])
        elif el.tag in ("p", "h3", "div"):
            out.extend(["p", x] for x in ccel.blocks(el, ctx))
        else:
            raise ccel.CcelError(f"{div.get('id')}: unexpected element {el.tag}")
    return out


def convert(data):
    """({pages}, tally)."""
    import collections
    import sword
    tally = collections.Counter()
    ctx = ccel.Ctx(ccel.linker(sword.kjv_counts(), tally))
    days = {}
    for month, day, _, div in readings(ccel.parse(data)):  # morning comes before evening in the file
        days.setdefault((month, day), []).extend(blocks_of(div, ctx))
    pages, part, size = [], 0, 0
    for (month, day), blocks in sorted(days.items()):
        length = len(json.dumps(blocks, ensure_ascii=False))
        if size and size + length > PART_SIZE:
            part, size = part + 1, 0
        size += length
        pages.append({"id": f"{month:02d}.{day:02d}", "title": f"{MONTHS[month - 1]} {day}", "group": MONTHS[month - 1],
                      "part": f"p{part:02d}", "blocks": blocks})
    return {"pages": pages}, {"references": ctx.refs, "linked": tally["linked"], "left as text": tally["left as text"]}


def import_daily(work):
    spec = WORKS[work]
    pin = ccel.load_pin(work)
    if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
        raise ccel.CcelError(f"{work}: tier {pin['tier']} without a recorded confirmation from CCEL (CCEL-00)")
    guide, tally = convert(ccel.raw(work))
    d = ccel.CONTENT / "guide" / spec["id"]
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": spec["id"], "type": "guide", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description")},
            "daily": True}
    meta.update(ccel.credit_fields(pin, spec["author"], spec["title"], spec["year"]))
    meta.update(managed="ccel", file="guide.json")
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
    dump("meta.json", meta)
    dump("guide.json", guide)
    print(f"  {spec['id']}: {len(guide['pages'])} days, {sum(len(p['blocks']) for p in guide['pages'])} blocks; {tally}")
