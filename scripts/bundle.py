"""Pack the many small data files of each content item into a few larger ones (build.py --bundle).

A Cloudflare Worker holds at most 20,000 files. For every data/<dir>/<id>/ folder this joins neighbouring small files, byte
for byte, into data/<dir>/<id>/_b/NNN.json (plain JSON members) or NNN.bin (gzipped members), and writes
data/<dir>/<id>/_bundles.json:  {"b": [[name, hash]], "f": {original path: [bundle, offset, length]}}.
site/js/core/bundles.js reads it, so the app keeps asking for the original paths. Files that are large already, or have no
neighbour to share a bundle with, stay where they are and are not listed. So does everything a word lookup reads
(LOOKUPS below).

The targets are on-disk bytes. A reader downloads a whole bundle to read one member, so they are kept moderate: plain JSON
is compressed in transit, gzipped members are not.
"""
import hashlib
import json
import re

PLAIN_TARGET, PACKED_TARGET = 600_000, 256_000
KINDS = (".json.gz", ".json", ".geojson")
# What a tap on a word reads stays one file each, so that a reader downloads that entry and not its neighbours too.
# The Wiktionary word lists (words/) are bundled all the same: unbundled they would pass the file limit.
LOOKUPS = {"lex", "lexica", "dict", "syntax"}


def _natural(rel):
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", rel) if p]


def _groups(members, target):
    """Cut [(rel, size)] into runs of at most `target` bytes."""
    run, total = [], 0
    for rel, size in members:
        if run and total + size > target:
            yield run
            run, total = [], 0
        run.append(rel)
        total += size
    if run:
        yield run


def bundle_folder(folder):
    """Bundle one item's folder. Returns the bytes of the index written, or None when nothing was worth joining."""
    found = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    if any(r == "_bundles.json" or r.startswith("_b/") for r in found):
        raise ValueError(f"{folder}: already holds bundle files")
    names, where = [], {}
    for packed, target, ext in ((False, PLAIN_TARGET, "json"), (True, PACKED_TARGET, "bin")):
        members = sorted((r for r in found if r.endswith(KINDS) and r.endswith(".gz") == packed), key=_natural)
        small = [(r, found[r].stat().st_size) for r in members]
        small = [(r, s) for r, s in small if s < target]
        for run in _groups(small, target):
            if len(run) < 2:
                continue
            data = bytearray()
            for rel in run:
                raw = found[rel].read_bytes()
                where[rel] = [len(names), len(data), len(raw)]
                data += raw
            name = f"{len(names):03d}.{ext}"
            (folder / "_b").mkdir(exist_ok=True)
            (folder / "_b" / name).write_bytes(data)
            names.append([name, hashlib.sha1(data).hexdigest()[:10]])
    if not names:
        return None
    index = json.dumps({"b": names, "f": where}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (folder / "_bundles.json").write_bytes(index)
    for rel in where:
        found[rel].unlink()
    for d in sorted((d for d in folder.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)):
        if not any(d.iterdir()):
            d.rmdir()
    return index


def bundle(out, items):
    """Bundle every out/<dir>/<id>/ of the manifest entries in `items`, in place. An entry gains "bundles": [dir, ...]
    and a new "h", so that a changed layout is a new address for its index."""
    for item in items:
        dirs, h = [], hashlib.sha1(str(item.get("h")).encode())
        for folder in sorted(out.glob(f"*/{item['id']}")):
            if folder.parent.name in LOOKUPS:
                continue
            index = bundle_folder(folder)
            if index:
                dirs.append(folder.parent.name)
                h.update(index)
        if dirs:
            item["bundles"] = dirs
            item["h"] = h.hexdigest()[:8]
