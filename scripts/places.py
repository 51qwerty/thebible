"""The places of the map, from OpenBible.info's Bible geocoding data (CC BY 4.0). See extras.py.

Each place gets the best-supported identification in the data. Hand-written notes and extra places are in
config/places.json.
"""
import collections
import json
import re

import extras
from versify import kjv_counts

SURE, LIKELY = 800, 500  # the data's confidence score for an identification runs from 0 to 1000


def text(markup):
    return " ".join(re.sub(r"<[^>]*>", "", markup or "").split())


def best(place):
    """(score, [lon, lat], description) of the best-supported identification that has a position."""
    found = sorted(place.get("identifications", []), key=lambda i: -(i.get("score", {}).get("time_total") or 0))
    for i in found:
        for r in i.get("resolutions", []):
            if r.get("lonlat"):
                lon, lat = (float(x) for x in r["lonlat"].split(","))
                return i.get("score", {}).get("time_total") or 0, (lon, lat), text(i.get("description"))
    return None


def base(name):
    return re.sub(r" \d+$", "", name)


def build():
    counts = kjv_counts()
    hand = json.loads((extras.ROOT / "config" / "places.json").read_text(encoding="utf-8"))
    rows = [json.loads(x) for x in extras.read("places/ancient.jsonl.gz").decode().splitlines() if x.strip()]
    located = []
    for p in rows:
        found = best(p)
        refs = [r for r in (v["osis"] for v in p.get("verses", []))
                if (m := re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", r)) and 0 < int(m[3]) <= counts.get((m[1], int(m[2])), 0)]
        if found and refs and p.get("types") != ["people group"]:
            located.append((p, found, refs))
    shared = collections.Counter(base(p["friendly_id"]) for p, _, _ in located)
    places, used = [], set()
    for p, (score, (lon, lat), modern), refs in located:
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
        entry = {"id": p["id"], "name": name, "lat": round(lat, 4), "lon": round(lon, 4), "type": kind,
                 "refs": refs, "desc": " ".join(filter(None, [hand["notes"].get(key), position]))}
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
    places.sort(key=lambda p: p["name"])
    extras.write("map", "starter", {
        "meta.json": {
            "id": "starter", "type": "map", "name": "Places of the Bible", "short": "Places", "order": 1,
            "license": "CC BY 4.0 (places); base map public domain",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "bounds": [26, 10, 44, 50], "basemap": "basemap.svg",
            "description": "Every place in the Bible whose position has been proposed, with the verses that name it, on a "
                           "modern coastline. Many positions are uncertain; the map says which.",
            "attribution": "Places: OpenBible.info Bible Geocoding Data (CC BY 4.0), shortened here; some coordinates come "
                           "from OpenStreetMap (© OpenStreetMap contributors, ODbL). Base map: Natural Earth.",
            "source_url": "https://github.com/openbibleinfo/Bible-Geocoding-Data", "commit": extras.GEO[1]},
        "places.json": {"places": places, **json.loads((extras.ROOT / "config" / "map-overlays.json").read_text(encoding="utf-8"))},
    })
    print(f"  map: {len(places)} places, {sum(len(p['refs']) for p in places)} verse references, "
          f"{sum(p.get('unsure', False) for p in places)} uncertain")
