#!/usr/bin/env python3
"""Draw a map's base image (land, lakes, rivers) as SVG from the Natural Earth files in sources/natural-earth/.

    python3 scripts/basemap.py                 # content/map/starter/basemap.svg
    python3 scripts/basemap.py --map <id>      # another map, using the bounds in its meta.json

Natural Earth is public domain (naturalearthdata.com). Standard library only, no network.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources" / "natural-earth"
TOLERANCE = 0.008  # degrees; points closer than this to the previous one are dropped (about 800 m)

STYLE = """.sea{fill:#cfe0ea}.land{fill:#f1ecdd;stroke:#8a9a9e}.lake{fill:#cfe0ea;stroke:#6f93a8}.river{fill:none;stroke:#6f93a8}
path{vector-effect:non-scaling-stroke;stroke-width:.8;stroke-linejoin:round}
@media (prefers-color-scheme:dark){.sea{fill:#132433}.land{fill:#2a2f2b;stroke:#59686c}.lake{fill:#132433;stroke:#4d7287}.river{stroke:#4d7287}}"""


def features(name):
    return json.loads((SRC / f"{name}.geojson").read_text(encoding="utf-8"))["features"]


def rings(geometry):
    """Every ring or line of a GeoJSON geometry, as lists of [lon, lat]."""
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "LineString":
        return [coords]
    if kind in ("Polygon", "MultiLineString"):
        return coords
    if kind == "MultiPolygon":
        return [r for poly in coords for r in poly]
    return []


def clip_ring(ring, s, w, n, e):
    """Sutherland-Hodgman clip of a closed ring to the box."""
    for axis, limit, keep_above in ((0, w, True), (0, e, False), (1, s, True), (1, n, False)):
        inside = lambda p: p[axis] >= limit if keep_above else p[axis] <= limit  # noqa: E731
        out = []
        for i, cur in enumerate(ring):
            prev = ring[i - 1]
            if inside(cur) != inside(prev):
                t = (limit - prev[axis]) / (cur[axis] - prev[axis])
                out.append([prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])])
            if inside(cur):
                out.append(cur)
        ring = out
        if not ring:
            break
    return ring


def clip_line(line, s, w, n, e):
    """Runs of the line that are inside the box (a segment leaving it is cut at its last inside point)."""
    run = []
    for lon, lat in (p[:2] for p in line):
        if w <= lon <= e and s <= lat <= n:
            run.append([lon, lat])
        elif run:
            yield run
            run = []
    if run:
        yield run


def thin(points):
    out = [points[0]]
    for p in points[1:-1]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= TOLERANCE:
            out.append(p)
    return out + points[-1:]


def path(points, s, w, n, e, closed):
    xy = [f"{lon - w:.3f} {n - lat:.3f}" for lon, lat in (p[:2] for p in thin(points))]
    return "M" + "L".join(xy) + ("Z" if closed else "")


def draw(bounds):
    s, w, n, e = bounds
    layer = {}
    for name in ("ne_10m_land", "ne_10m_lakes"):
        parts = []
        for f in features(name):
            for ring in rings(f["geometry"]):
                clipped = clip_ring([p[:2] for p in ring], s, w, n, e)
                if len(clipped) > 3:
                    parts.append(path(clipped, s, w, n, e, True))
        layer[name] = "".join(parts)
    rivers = "".join(path(run, s, w, n, e, False)
                     for f in features("ne_10m_rivers_lake_centerlines") if f["geometry"]
                     for line in rings(f["geometry"]) for run in clip_line(line, s, w, n, e) if len(run) > 1)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {e - w:g} {n - s:g}" width="{(e - w) * 50:g}" '
            f'height="{(n - s) * 50:g}" preserveAspectRatio="none">\n<!-- Made with Natural Earth (public domain) -->\n'
            f'<style>{STYLE}</style>\n<rect class="sea" width="{e - w:g}" height="{n - s:g}"/>\n'
            f'<path class="land" fill-rule="evenodd" d="{layer["ne_10m_land"]}"/>\n'
            f'<path class="river" d="{rivers}"/>\n'
            f'<path class="lake" fill-rule="evenodd" d="{layer["ne_10m_lakes"]}"/>\n</svg>\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--map", default="starter")
    a = ap.parse_args()
    d = ROOT / "content" / "map" / a.map
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    out = d / "basemap.svg"
    out.write_text(draw(meta.get("bounds") or [26, 10, 44, 50]), encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
