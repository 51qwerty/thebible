"""Events, journeys and extra places for the map, from Theographic Bible Metadata (CC BY-SA 4.0) and OpenBible.info.

Nothing here is drawn or recalled by us. Every coordinate, verse link and event is copied from the pinned source
files in sources/places/ (see docs/MAPS_SOURCES.md); what we add is labelled:

  events    each Theographic event that has a location: title, its verses (as runs), its place ids. Verbatim.
  routes    'jesus': Theographic events with Jesus as a participant, in the source's text order; a segment goes from the
            previous located event's place to this event's place. The pairing and the straight line between them are
            ours (marked derived); the events, places and verses are the source's.
            'paul1'..'paul3', 'paul4' (voyage to Rome): the source's own drawn lines (pauls_journeys_all.geojson), copied
            unchanged, and its stops with their verses. A line's from/to stops are found by its end points' nearness to a
            stop (derived).
  places    Theographic places that OpenBible's set lacks (with the source's coordinates and verse links).
  unmapped  what could not be placed or linked, with the reason, written to docs/MAPS_UNMAPPED.md. Nothing is dropped
            silently.
"""
import json
import math
import re
from pathlib import Path

import extras
from versify import kjv_counts

THEO = "places/theographic/"
JESUS = "recgkFqZovgbr3pAi"  # Theographic person record "jesus_905"
PAUL_ROUTES = {"1": ("paul1", "Paul's first journey", "first"), "2": ("paul2", "Paul's second journey", "second"),
               "3": ("paul3", "Paul's third journey", "third"), "4": ("paul4", "Paul's voyage to Rome", "rome")}
OSIS = re.compile(r"(\w+)\.(\d+)\.(\d+)")


def theo(name):
    return json.loads(extras.read(THEO + name + ".json.gz").decode("utf-8"))


def runs(osises):
    """['Gen.1.1','Gen.1.2','Gen.1.4'] -> ['Gen.1.1-Gen.1.2', 'Gen.1.4'] in the order given (sorted by the caller)."""
    out, start, prev = [], None, None
    for o, key in osises:
        if prev is not None and key == prev[1] + 1 and o.split(".")[:2] == prev[0].split(".")[:2]:
            prev = (o, key)
            continue
        if start is not None:
            out.append(start if start == prev[0] else f"{start}-{prev[0]}")
        start, prev = o, (o, key)
    if start is not None:
        out.append(start if start == prev[0] else f"{start}-{prev[0]}")
    return out


def build(places, regions):
    """places: the OpenBible-derived list (modified in place: Theographic-only places are appended).
    Returns (journeys dict, unmapped list)."""
    counts = kjv_counts()
    unmapped = []
    tplaces, tevents, tverses = theo("places"), theo("events"), theo("verses")
    osis, vid = {}, {}
    for v in tverses:
        f = v["fields"]
        osis[v["id"]] = f["osisRef"]
        vid[v["id"]] = int(f["verseID"])
    ok = lambda o: (m := OSIS.fullmatch(o)) and 0 < int(m[3]) <= counts.get((m[1], int(m[2])), 0)  # noqa: E731
    known = {p["id"] for p in places}

    # 1. Theographic's place records -> our place ids
    pid = {}
    for tp in tplaces:
        f = tp["fields"]
        link = (f.get("openBibleUri") or "").rsplit("/", 1)[-1]
        if link in known:
            pid[tp["id"]] = link
            continue
        name = f.get("displayTitle") or f.get("kjvName") or "?"
        refs = [o for o in (osis[r] for r in sorted(f.get("verses", []), key=lambda r: vid.get(r, 0)) if r in osis) if ok(o)]
        lat, lon = f.get("latitude"), f.get("longitude")
        if not lat or not lon:
            if f.get("verses"):
                unmapped.append(("place", name, "Theographic gives no coordinates and OpenBible has no matching place"))
            continue
        if not refs:
            unmapped.append(("place", name, "Theographic links it to no verse, so it is not added"))
            continue
        new = {"id": f"t{f['placeID']}", "name": name, "lat": float(lat), "lon": float(lon),
               "type": (f.get("featureType") or "place").lower(), "refs": refs,
               "desc": f"Position and verses from Theographic Bible Metadata (precision: {f.get('precision') or 'not stated'}).",
               "src": "theographic"}
        if f.get("precision") in (None, "Rough", "Unlocated", "Related-Surrounding", "Related-Within"):
            new["unsure"] = True
        places.append(new)
        pid[tp["id"]] = new["id"]
    ids = {p["id"] for p in places}
    for p in places:
        if p["id"] in regions:
            p["geo"] = regions[p["id"]]

    # 2. events
    events, by_rec = [], {}
    for e in tevents:
        f = e["fields"]
        vs = sorted((r for r in f.get("verses", []) if r in osis), key=lambda r: vid[r])
        lost = [r for r in f.get("verses", []) if r not in osis]
        if lost:
            unmapped.append(("event verses", f["title"], f"{len(lost)} verse record(s) not found in Theographic's verse table"))
        pl = [pid[r] for r in f.get("locations", []) if r in pid]
        for r in f.get("locations", []):
            if r not in pid:
                unmapped.append(("event location", f["title"], "location record has no position or verses in our places"))
        if not f.get("locations"):
            unmapped.append(("event", f["title"], "Theographic gives it no location"))
            continue
        rs = runs([(osis[r], vid[r]) for r in vs if ok(osis[r])])
        ev = {"id": f["eventID"], "t": f["title"], "r": rs, "p": pl}
        if f.get("startDate"):
            ev["y"] = f["startDate"]
        events.append(ev)
        by_rec[e["id"]] = (ev, f)
    events.sort(key=lambda x: x["id"])

    # 3. Jesus: located events in the source's text order
    chain = sorted((v for v in by_rec.values() if JESUS in v[1].get("participants", []) and v[0]["p"]),
                   key=lambda v: (v[1].get("verseSort", ""), v[1].get("sortKey", 0)))
    segs, last = [], None
    for ev, f in chain:
        for place in ev["p"]:
            if last is not None and place != last:
                segs.append({"ev": ev["id"], "from": last, "to": place, "r": ev["r"]})
            last = place
    jesus = {"id": "jesus", "name": "Jesus: order of mention, not travel",
             "kind": "events", "derived": True,
             "source": "Theographic Bible Metadata events (people: Jesus; locations; verses)",
             "note": "The events, their places and verses are from Theographic. The pairing of one event's place with the "
                     "next, and the straight line between them, are drawn by this site: it is the order the events come "
                     "in the text (order of mention), not a record of travel and not a verified itinerary.",
             "segs": segs, "events": [ev["id"] for ev, _ in chain]}

    # 4. Paul: the source's lines and stops, unchanged
    g = json.loads((extras.RAW / THEO / "pauls_journeys_all.geojson").read_text(encoding="utf-8"))
    pts = [f for f in g["features"] if f["geometry"]["type"] == "Point"]
    by_pl = {}
    for t in tplaces:
        by_pl[str(t["fields"]["placeID"])] = pid.get(t["id"])
    routes = [jesus]
    for rid, (key, name, field) in PAUL_ROUTES.items():
        stops = []
        for f in pts:
            pr = f["properties"]
            if field not in pr:
                continue
            first = pr[field].split(",")[0].strip()
            m = OSIS.match(first)
            sortk = (extras_book_order(m[1]), int(m[2]), int(m[3])) if m else (0, 0, 0)
            stops.append({"name": pr["Place Name"], "place": by_pl.get(str(pr["Place ID"])), "lon": f["geometry"]["coordinates"][0],
                          "lat": f["geometry"]["coordinates"][1], "refs": [x.strip() for x in pr[field].split(",")],
                          "url": pr.get("Source Link"), "note": pr.get("Notes") or None, "_k": sortk})
        stops.sort(key=lambda s: s["_k"])
        lines = [f["geometry"]["coordinates"] for f in g["features"]
                 if f["geometry"]["type"] == "LineString" and str(f["properties"]["route_id"]) == rid]

        def nearest(c):
            s = min(stops, key=lambda s: math.dist(c, (s["lon"], s["lat"])))
            return s if math.dist(c, (s["lon"], s["lat"])) < 0.05 else None
        segments = []
        for i, ln in enumerate(lines):
            a, b = nearest(ln[0]), nearest(ln[-1])
            segments.append({"line": i, "from": a and a["name"], "to": b and b["name"],
                             "r": (b or a or {}).get("refs", [])})
        for s in stops:
            del s["_k"]
        routes.append({"id": key, "name": name, "kind": "lines", "derived": False,
                       "source": "Theographic pauls_journeys_all.geojson (stops: Digital Atlas of the Roman Empire and others)",
                       "note": "Lines and stops are from Theographic. Which stop a line joins is found from its end "
                               "points, and a line's passage is that of the stop it reaches: both ours.",
                       "stops": stops, "lines": lines, "segs": segments})
    for r in routes:
        for s in r["segs"]:
            for k in ("from", "to"):
                if r["kind"] == "events" and s[k] not in ids:
                    unmapped.append(("route", r["id"], f"segment place {s[k]} missing"))
    return {"events": events, "routes": routes}, unmapped


_BOOKS = None


def extras_book_order(b):
    global _BOOKS
    if _BOOKS is None:
        import canon
        _BOOKS = {x: i for i, x in enumerate(canon.ORDER)}
    return _BOOKS.get(b, 99)


def report(unmapped, path):
    lines = ["# Map data that could not be placed or linked", "",
             "Generated by `scripts/places_routes.py`. Each line is a source record we did not use, and why.", ""]
    for kind, name, why in sorted(set(unmapped)):
        lines.append(f"- {kind}: {name}: {why}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
