"""The places of the map, from OpenBible.info's Bible geocoding data (CC BY 4.0). See extras.py.

Each place's marker is at the best-scored identification that has a position; every identification the data proposes is
kept beside it with the source's score (score.time_total), unchanged. Hand-written notes and extra places are in
config/places.json.
"""
import collections
import json
import re

import extras
from versify import kjv_counts

# Thresholds chosen by this site on the data's score.time_total, which the source calls "best viewed as a fraction of 1000"
# (a few values in the data are below 0 or above 1000).
SURE, LIKELY = 800, 500


def text(markup):
    return " ".join(re.sub(r"<[^>]*>", "", markup or "").split())


def best(place):
    """(score, [lon, lat], description, identification, resolution) of the best-scored identification with a position."""
    found = sorted(place.get("identifications", []), key=lambda i: -(i.get("score", {}).get("time_total") or 0))
    for i in found:
        for r in i.get("resolutions", []):
            if r.get("lonlat"):
                lon, lat = (float(x) for x in r["lonlat"].split(","))
                return i.get("score", {}).get("time_total") or 0, (lon, lat), text(i.get("description")), i, r
    return None


def proposals(place, used, at):
    """Every identification of a place, best score first: {d: description, s: score, to?: the locations the source
    resolves it to (when not just d again), use?: the marker comes from this one, at?: which of `to` it is}."""
    out = []
    for i in sorted(place["identifications"], key=lambda i: -i["score"]["time_total"]):
        row = {"d": text(i["description"]), "s": i["score"]["time_total"]}
        to = [text(r["description"]) for r in i.get("resolutions", [])]
        if to != [row["d"]]:
            row["to"] = to
        if i is used:
            row["use"] = True
            if "to" in row and len(to) > 1:
                row["at"] = text(at["description"])
        out.append(row)
    return out


def base(name):
    return re.sub(r" \d+$", "", name)


def build():
    counts = kjv_counts()
    hand = json.loads((extras.ROOT / "config" / "places.json").read_text(encoding="utf-8"))
    rows = [json.loads(x) for x in extras.read("places/ancient.jsonl.gz").decode().splitlines() if x.strip()]
    located, skipped = [], []
    for p in rows:
        found = best(p)
        refs = [r for r in (v["osis"] for v in p.get("verses", []))
                if (m := re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", r)) and 0 < int(m[3]) <= counts.get((m[1], int(m[2])), 0)]
        allrefs = [v["osis"] for v in p.get("verses", [])]
        for r in allrefs:
            if r not in refs:
                skipped.append(("verse link", p["friendly_id"], f"{r} is not a verse in the KJV numbering used here"))
        if found and refs and p.get("types") != ["people group"]:
            located.append((p, found, refs))
        else:
            skipped.append(("place", p["friendly_id"], "no position in the data" if not found else "no verse in the books and numbering this site uses" if not refs else "a people group, not a place"))
    shared = collections.Counter(base(p["friendly_id"]) for p, _, _ in located)
    places, used, regions = [], set(), {}
    REGION_FILES = set(json.loads((extras.ROOT / "config" / "region-files.json").read_text(encoding="utf-8")))
    for p, (score, (lon, lat), modern, used_id, used_at), refs in located:
        key = p["friendly_id"]
        plain = base(key)
        name = plain if shared[plain] == 1 else re.sub(r" (\d+)$", r" (\1)", key)
        kind = next((t for t in p.get("types", []) if t != "special"), "place")
        where = modern if modern and modern.lower() != plain.lower() else ""
        if score >= SURE:
            position = f"Usually identified with {where}." if where else ""
        elif score >= LIKELY:
            position = f"Probably {where}." if where else "The position is probable, not certain."
        else:
            position = "The position is uncertain" + (f"; one proposal is {where}." if where else ".")
        if p.get("geojson_file") in REGION_FILES:
            regions[p["id"]] = p["geojson_file"]
        entry = {"id": p["id"], "name": name, "lat": lat, "lon": lon, "type": kind,
                 "refs": refs, "desc": " ".join(filter(None, [hand["notes"].get(key), position])),
                 "ids": proposals(p, used_id, used_at)}
        others = sorted({n for n in p.get("translation_name_counts", {}) if n.lower() != plain.lower()})
        if others:
            entry["alt"] = others
        if score < LIKELY:
            entry["unsure"] = True
        places.append(entry)
        used.add(key)
    missing = set(hand["notes"]) - used
    if missing:
        raise SystemExit(f"config/places.json: no such place: {', '.join(sorted(missing))}")
    places += hand["add"]
    import places_routes
    journeys, unmapped = places_routes.build(places, regions)
    places_routes.report(skipped + unmapped, extras.ROOT / "docs" / "MAPS_UNMAPPED.md")
    places.sort(key=lambda p: p["name"])
    extras.write("map", "starter", {
        "meta.json": {
            "id": "starter", "type": "map", "name": "Places of the Bible", "short": "Places", "order": 1,
            # Each part's license is stated: the Theographic LICENSE file (sources/places/theographic/) is CC BY-SA 4.0, and
            # OpenStreetMap coordinates are ODbL, as the attribution below says. The item carries share-alike parts.
            "license": "CC BY 4.0 (OpenBible places and region outlines); CC BY-SA 4.0 (Theographic events, routes, added places); "
                       "ODbL (OpenStreetMap coordinates); base map public domain (Natural Earth)",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "share_alike": True,
            "bounds": [26, 10, 44, 50], "basemap": "basemap.svg",
            "regions_from": "../../../sources/places/geometry", "description": "Every place in the Bible whose position has been proposed, with the verses that name it, on a "
                           "modern coastline. Many positions are uncertain; the map says which.",
            "attribution": "Places and region outlines: OpenBible.info Bible Geocoding Data (CC BY 4.0), some coordinates from "
                           "OpenStreetMap (© OpenStreetMap contributors, ODbL). Events, journeys and some further places: "
                           "Theographic Bible Metadata (CC BY-SA 4.0); Paul's routes there draw on the Digital Atlas of the Roman Empire. "
                           "Base map: Natural Earth.",
            "source_url": "https://github.com/openbibleinfo/Bible-Geocoding-Data", "commit": extras.GEO[1]},
        "places.json": {"places": places},
        "journeys.json": journeys,
    })
    print(f"  map: {len(places)} places, {sum(len(p['refs']) for p in places)} verse references, "
          f"{sum(p.get('unsure', False) for p in places)} uncertain")
