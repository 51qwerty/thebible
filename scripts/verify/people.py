#!/usr/bin/env python3
"""Read the Theographic files again, on its own, and compare every person with content/people/theographic/."""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "content" / "people" / "theographic"


def load(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def main():
    src = ROOT / "sources"
    people = load(src / "people" / "people.json.gz")
    by_rec = {r["id"]: r["fields"] for r in people}
    groups = {r["id"]: r["fields"]["groupName"] for r in load(src / "people" / "peopleGroups.json.gz")}
    places = {r["id"]: r["fields"]["displayTitle"] for r in load(src / "places" / "theographic" / "places.json.gz")}
    osis = {r["id"]: r["fields"]["osisRef"] for r in load(src / "places" / "theographic" / "verses.json.gz")}
    meta = load(OUT / "meta.json")
    index = load(OUT / "index.json.gz")
    records = {}
    for f in sorted(OUT.glob("[0-9]*.json.gz")):
        records.update({int(k): v for k, v in load(f).items()})
    by_id = {r["x"]: n for n, r in records.items()}
    bad = []
    if not len(people) == len(index) == len(records) == len(by_id) == meta["count"]:
        bad.append(f"counts: source {len(people)}, index {len(index)}, records {len(records)}")
    refs = links = 0
    for p in (r["fields"] for r in people):
        n = by_id.get(p["personLookup"])
        if n is None:
            bad.append(f"{p['personLookup']}: missing")
            continue
        r = records[n]
        for key, field in (("t", "displayTitle"), ("n", "name"), ("g", "gender"), ("a", "alsoCalled"), ("b", "birthYear"), ("d", "deathYear")):
            if (r.get(key) or None) != (p.get(field) or None):
                bad.append(f"{p['personLookup']}: {field}")
        for key, field, names in (("bp", "birthPlace", places), ("dp", "deathPlace", places), ("m", "memberOf", groups)):
            if r.get(key, []) != [names[x] for x in p.get(field, [])]:
                bad.append(f"{p['personLookup']}: {field}")
        for key, field in (("f", "father"), ("mo", "mother"), ("p", "partners"), ("c", "children"), ("s", "siblings"),
                           ("hf", "halfSiblingsSameFather"), ("hm", "halfSiblingsSameMother")):
            want = [by_rec[x]["personLookup"] for x in p.get(field, [])]
            if [records[x]["x"] for x in r.get(key, [])] != want:
                bad.append(f"{p['personLookup']}: {field}")
            links += len(want)
        if sorted(r.get("v", [])) != sorted(osis[x] for x in p.get("verses", [])):
            bad.append(f"{p['personLookup']}: verses")
        refs += len(r.get("v", []))
        if index[n][:2] != [p["displayTitle"], p["personLookup"]] or index[n][2] != len(p.get("verses", [])):
            bad.append(f"{p['personLookup']}: index row")
    chapters = load(OUT / "books.json.gz")
    found = {(b, c, n) for b, cs in chapters.items() for c, ns in cs.items() for n in ns}
    want = {(o.split(".")[0], o.split(".")[1], n) for n, r in records.items() for o in r.get("v", [])}
    if found != want:
        bad.append("books.json.gz does not match the records' verses")
    for line in bad[:30]:
        print(line)
    print(f"people: {len(people)} compared, {links} family links, {refs} verse references, {len(found)} person-chapter pairs, {len(bad)} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
