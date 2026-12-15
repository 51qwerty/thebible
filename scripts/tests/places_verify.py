"""Check that the map data matches the raw source files exactly (counts, coordinates, verse links).

Run after `python3 scripts/extras.py import`:  python3 scripts/tests/places_verify.py [built data dir]
Exits non-zero on any mismatch. Needs sources/places/ (python3 scripts/extras.py fetch).
"""
import filecmp
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import extras  # noqa: E402
import places as P  # noqa: E402
import places_routes as R  # noqa: E402
from versify import kjv_counts  # noqa: E402

bad = []


def check(cond, what):
    if not cond:
        bad.append(what)


out = ROOT / "content" / "map" / "starter"
places = json.loads((out / "places.json").read_text(encoding="utf-8"))["places"]
J = json.loads((out / "journeys.json").read_text(encoding="utf-8"))
byid = {p["id"]: p for p in places}
counts = kjv_counts()
valid = lambda o: (m := re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", o)) and 0 < int(m[3]) <= counts.get((m[1], int(m[2])), 0)  # noqa: E731

# 1. OpenBible: position and verse links of every place, and a full account of those left out
rows = [json.loads(x) for x in extras.read("places/ancient.jsonl.gz").decode().splitlines() if x.strip()]
used = 0
for p in rows:
    o = byid.get(p["id"])
    if not o:
        continue
    used += 1
    check(P.best(p)[1] == (o["lon"], o["lat"]), f"{p['friendly_id']}: coordinates differ from the source")
    check(o["refs"] == [v["osis"] for v in p["verses"] if valid(v["osis"])], f"{p['friendly_id']}: verse links differ")
unm = (ROOT / "docs" / "MAPS_UNMAPPED.md").read_text(encoding="utf-8")
left = len(rows) - used
check(left == len(re.findall(r"^- place: .*(no position|no verse in|people group)", unm, re.M)), f"OpenBible places not used ({left}) are not all listed in docs/MAPS_UNMAPPED.md")
print(f"OpenBible: {len(rows)} source places, {used} on the map, {left} listed as left out")

# 2. Theographic places added, events
tp = {r["id"]: r["fields"] for r in R.theo("places")}
tv = {r["id"]: r["fields"] for r in R.theo("verses")}
added = [p for p in places if p.get("src") == "theographic"]
rawp = {f"t{f['placeID']}": f for f in tp.values()}
for p in added:
    f = rawp[p["id"]]
    check((p["lat"], p["lon"]) == (float(f["latitude"]), float(f["longitude"])), f"{p['name']}: Theographic coordinates differ")
    check(p["refs"] == [tv[r]["osisRef"] for r in sorted(f["verses"], key=lambda r: int(tv[r]["verseID"])) if valid(tv[r]["osisRef"])], f"{p['name']}: Theographic verses differ")


def expand(runs):
    out_ = []
    for r in runs:
        a, _, z = r.partition("-")
        z = z or a
        ma, mz = re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", a), re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", z)
        assert ma[1] == mz[1] and ma[2] == mz[2], r
        out_ += [f"{ma[1]}.{ma[2]}.{v}" for v in range(int(ma[3]), int(mz[3]) + 1)]
    return out_


raw_ev = [e["fields"] for e in R.theo("events")]
located = [f for f in raw_ev if f.get("locations")]
check(len(J["events"]) == len(located), f"events: {len(J['events'])} output, {len(located)} located in the source")
for ev in J["events"]:
    f = next(x for x in located if x["eventID"] == ev["id"])
    want = sorted((tv[r] for r in f["verses"]), key=lambda v: int(v["verseID"]))
    check(expand(ev["r"]) == [v["osisRef"] for v in want if valid(v["osisRef"])], f"event {ev['id']}: verses differ")
    check(f["title"] == ev["t"], f"event {ev['id']}: title differs")
print(f"Theographic: {len(raw_ev)} events, {len(J['events'])} with a location kept, {len(raw_ev) - len(J['events'])} without (listed); {len(added)} places added")

# 3. Paul: lines and stops unchanged
g = json.loads((ROOT / "sources/places/theographic/pauls_journeys_all.geojson").read_text(encoding="utf-8"))
for rid, (key, _, field) in R.PAUL_ROUTES.items():
    r = next(x for x in J["routes"] if x["id"] == key)
    lines = [f["geometry"]["coordinates"] for f in g["features"] if f["geometry"]["type"] == "LineString" and str(f["properties"]["route_id"]) == rid]
    check(r["lines"] == lines, f"{key}: lines differ")
    stops = [f for f in g["features"] if f["geometry"]["type"] == "Point" and field in f["properties"]]
    check(len(r["stops"]) == len(stops), f"{key}: stop count differs")
    for s in r["stops"]:
        f = next(x for x in stops if x["properties"]["Place Name"] == s["name"])
        check([s["lon"], s["lat"]] == f["geometry"]["coordinates"] and ",".join(s["refs"]).replace(" ", "") == f["properties"][field].replace(" ", ""), f"{key}: stop {s['name']} differs")
print("Paul: lines and stops equal the source")

# 4. Region outlines copied byte for byte
if len(sys.argv) > 1:
    built = Path(sys.argv[1]) / "map" / "starter" / "regions"
    geo = [p["geo"] for p in places if p.get("geo")]
    for n in geo:
        check(filecmp.cmp(built / n, ROOT / "sources/places/geometry" / n, shallow=False), f"region {n} differs")
    print(f"Regions: {len(geo)} outline files identical to the source")

print("FAILED:\n" + "\n".join(bad[:30]) if bad else "places_verify: all checks passed")
sys.exit(1 if bad else 0)
