"""Reverse cross-reference index ("cited by"), built from the forward set.

by/<Book>.json.gz  {"c.v": [source verses]}  for the verses of <Book> that other verses point to. A target that is a
                   range inside one chapter counts for each verse of it; one that runs into another chapter, for its first verse.
"""
import gzip
import json
from collections import defaultdict

def expand(t):
    """'Rom.5.8-Rom.5.10' -> ['Rom.5.8', 'Rom.5.9', 'Rom.5.10']; a range into another chapter gives its start."""
    if "-" not in t:
        return [t]
    a, z = t.split("-", 1)
    b, c, v = a.split(".")
    zp = z.split(".")
    if len(zp) == 3 and zp[0] == b and zp[1] == c and zp[2].isdigit() and 0 < int(zp[2]) - int(v) < 60:
        return [f"{b}.{c}.{n}" for n in range(int(v), int(zp[2]) + 1)]
    return [a]


def build(data, out_dir, h):
    """data: forward set {verse: [targets]}. Returns the manifest features."""
    rev = defaultdict(lambda: defaultdict(set))
    for src, targets in data.items():
        for t in targets:
            for x in expand(t):
                b, c, v = x.split(".")
                if x != src:
                    rev[b][f"{c}.{v}"].add(src)
    for b, d in rev.items():
        body = {k: sorted(v) for k, v in sorted(d.items(), key=lambda kv: tuple(int(p) for p in kv[0].split(".")))}
        raw = gzip.compress(json.dumps(body, separators=(",", ":")).encode(), 9, mtime=0)
        p = out_dir / "by" / f"{b}.json.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        h.update(raw)
    return {"cited": sorted(rev)}
