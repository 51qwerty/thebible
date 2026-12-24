#!/usr/bin/env python3
"""The who's who: people of the Bible and their families, from Theographic Bible Metadata (CC BY-SA 4.0).

    python3 scripts/people.py fetch    # download the pinned files into sources/people/ (config/people.json)
    python3 scripts/people.py import   # convert into content/people/theographic/ (no network)

Names, titles, other names, place names and group names are copied as the source has them. Easton's dictionary text in the
people table is left out (the library has Easton's as a dictionary of its own). Years stay in the source's numbering
(ISO 8601: 0 is 1 BC); the site words them as BC and AD. Verse links are the source's, as OSIS references.
The verse and place tables are the map's copies in sources/places/theographic/ (scripts/extras.py).
Check the result against the sources with python3 scripts/verify/people.py.

content/people/theographic/
    index.json.gz   [[title, lookup id, verses, other names, father (number or null), first verse, sex, name]]; a person's
                    number is their row here
    NNN.json.gz     {number: record} for SHARD numbers each. A record: t title, n name, x lookup id, g sex, a other names,
                    b/d birth and death year, bp/dp places, m groups, f father, mo mother, p partners, c children,
                    s siblings, hf/hm half siblings (same father / same mother), v verses, lf legal father [number, [refs]],
                    lc [numbers of children whose legal father this is]. Family links are numbers. Empty fields are left out.
    books.json.gz   {book: {chapter: [numbers]}}
"""
import gzip
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
from canon import ORDER  # noqa: E402
from versify import kjv_counts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "people"
CONFIG = ROOT / "config" / "people.json"
OUT = ROOT / "content" / "people" / "theographic"
SHARD = 250
LINKS = (("father", "f"), ("mother", "mo"), ("partners", "p"), ("children", "c"), ("siblings", "s"),
         ("halfSiblingsSameFather", "hf"), ("halfSiblingsSameMother", "hm"))


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def raw(name):
    """A file of sources/people/, checked against its pin (of the uncompressed bytes)."""
    f = RAW / name
    if not f.exists():
        sys.exit(f"sources/people/{name} is missing: run python3 scripts/people.py fetch")
    data = gzip.decompress(f.read_bytes()) if name.endswith(".gz") else f.read_bytes()
    if hashlib.sha256(data).hexdigest() != config()["files"][name]["sha256"]:
        sys.exit(f"sources/people/{name} differs from the SHA-256 in config/people.json")
    return data


def fetch():
    cfg = config()
    RAW.mkdir(parents=True, exist_ok=True)
    for name, pin in cfg["files"].items():
        f = RAW / name
        if not f.exists():
            url = f"https://raw.githubusercontent.com/{cfg['repo']}/{cfg['commit']}/{pin['path']}"
            request = urllib.request.Request(url, headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != pin["sha256"]:
                sys.exit(f"{url}: differs from the SHA-256 in config/people.json")
            f.write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".gz") else data)
            print("  fetched", name)
        raw(name)


def write(name, obj):
    data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    (OUT / name).write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".gz") else data)


def table(data):
    return {r["id"]: r["fields"] for r in json.loads(data)}


def build():
    cfg = config()
    people = table(raw("people.json.gz"))
    groups = table(raw("peopleGroups.json.gz"))
    places = table(extras.read("places/theographic/places.json.gz"))
    verses = table(extras.read("places/theographic/verses.json.gz"))
    counts = kjv_counts()

    def place(rec):
        o = verses[rec]["osisRef"]
        b, c, v = o.split(".")
        if not 0 < int(v) <= counts.get((b, int(c)), 0):
            sys.exit(f"{o} is not a verse in the KJV numbering used here")
        return (ORDER.index(b), int(c), int(v)), o

    order = sorted(people, key=lambda k: (people[k]["displayTitle"].casefold(), people[k]["personID"]))
    number = {k: n for n, k in enumerate(order)}
    lookup = {people[k]["personLookup"]: number[k] for k in order}
    records, index, books = [], [], {}
    for n, key in enumerate(order):
        p = people[key]
        verse_list = [o for _, o in sorted(place(v) for v in p.get("verses", []))]
        r = {"t": p["displayTitle"], "n": p["name"], "x": p["personLookup"], "g": p.get("gender"), "a": p.get("alsoCalled"),
             "b": p.get("birthYear"), "d": p.get("deathYear"),
             "bp": [places[x]["displayTitle"] for x in p.get("birthPlace", [])],
             "dp": [places[x]["displayTitle"] for x in p.get("deathPlace", [])],
             "m": [groups[x]["groupName"] for x in p.get("memberOf", [])],
             **{short: [number[x] for x in p.get(field, [])] for field, short in LINKS},
             "v": verse_list}
        records.append({k: v for k, v in r.items() if v})
        father = records[-1].get("f")
        index.append([p["displayTitle"], p["personLookup"], len(verse_list), p.get("alsoCalled") or "",
                      father[0] if father else None, verse_list[0] if verse_list else "", (p.get("gender") or "")[:1], p["name"]])
        for o in verse_list:
            b, c, _ = o.split(".")
            books.setdefault(b, {}).setdefault(c, {})[n] = True

    for child, rule in cfg["legal_father"].items():
        c, f = lookup[child], lookup[rule["father"]]
        if records[c].get("f") != [f]:
            sys.exit(f"config/people.json: the source no longer gives {rule['father']} as the father of {child}")
        records[c]["lf"] = [f, rule["refs"]]
        records[f].setdefault("lc", []).append(c)

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json*"):
        old.unlink()
    write("index.json.gz", index)
    write("books.json.gz", {b: {c: sorted(books[b][c]) for c in sorted(books[b], key=int)} for b in ORDER if b in books})
    for s in range(0, len(records), SHARD):
        write(f"{s // SHARD:03d}.json.gz", {str(n): records[n] for n in range(s, min(s + SHARD, len(records)))})
    write("meta.json", {
        "id": "theographic", "type": "people", "name": "Who's Who in the Bible", "short": "Who's who", "order": 1,
        "shard": SHARD, "count": len(records),
        "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/", "share_alike": True,
        "description": "Everyone the Bible names, with their family tree and the verses that name them.",
        "attribution": "People, family relationships and verse links: Theographic Bible Metadata (CC BY-SA 4.0), which names "
                       "STEPBible’s TIPNR (CC BY 4.0), Marshall Genealogy and Complete Bible Genealogy as its references. "
                       "Birth and death years follow Floyd Nolen Jones, The Chronology of the Old Testament. Changes here: "
                       "years are shown as BC and AD, and Easton’s dictionary text is left out.",
        "source_url": f"https://github.com/{cfg['repo']}", "commit": cfg["commit"]})
    print(f"  people: {len(records)} people, {sum(len(r.get('v', [])) for r in records)} verse references, "
          f"{sum(len(r.get('c', [])) for r in records)} child links")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
