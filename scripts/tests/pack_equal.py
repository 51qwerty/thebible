#!/usr/bin/env python3
"""Proof that `build.py --pack` is lossless.

    python3 scripts/tests/pack_equal.py PLAIN_DATA PACKED_DATA

Both arguments are build outputs (site/data folders) of the same content, one without and one with --pack. Every file is
compared, one at a time (so memory stays at one shard): a packed shard (name.json.gz) must decompress to exactly the bytes
of the plain name.json AND parse to equal JSON; every other file must be identical byte for byte. The two sides must hold
the same files, apart from the .gz suffix. manifest.json may differ only by features.packed; shell.json only by its version.
Exits 1 on any difference."""
import gzip
import json
import sys
from pathlib import Path


def files(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def main(plain, packed):
    plain, packed = Path(plain), Path(packed)
    a, b = files(plain), files(packed)
    # a .json.gz that the plain build also has (dictionary shards) is no packed shard: it must be identical
    gz = {f for f in b if f.endswith(".json.gz") and f not in a}
    mapped = {f.removesuffix(".gz") if f in gz else f for f in b}
    problems = [f"only in plain: {f}" for f in sorted(a - mapped)[:20]]
    problems += [f"only in packed: {f}" for f in sorted(mapped - a)[:20]]
    plain_gz = [f for f in a if f.endswith(".json.gz")]
    n_same = n_packed = 0
    for f in sorted(b):
        if problems:
            break
        if f in gz:
            raw = (plain / f.removesuffix(".gz")).read_bytes()
            got = gzip.decompress((packed / f).read_bytes())
            if got != raw:
                problems.append(f"bytes differ after unpacking: {f}")
            elif json.loads(got) != json.loads(raw):
                problems.append(f"JSON differs: {f}")
            n_packed += 1
            continue
        pa, pb = (plain / f).read_bytes(), (packed / f).read_bytes()
        if f == "manifest.json":
            ma, mb = json.loads(pa), json.loads(pb)
            for it in mb["items"]:
                it.get("features", {}).pop("packed", None)
            if ma["items"] != mb["items"] or ma["books"] != mb["books"] or ma["build"] != mb["build"]:
                problems.append("manifest.json differs by more than features.packed")
        elif f == "shell.json":
            if json.loads(pa)["files"] != json.loads(pb)["files"]:
                problems.append("shell.json file list differs")
        elif pa != pb:
            problems.append(f"differs: {f}")
        n_same += 1
    print(f"{n_packed} packed shards identical after unpacking, {n_same} other files identical, {len(plain_gz)} gz files already in the plain build")
    for p in problems:
        print("FAIL:", p)
    return 1 if problems or not n_packed else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]) if len(sys.argv) == 3 else sys.exit(__doc__))
