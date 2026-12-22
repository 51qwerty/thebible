#!/usr/bin/env python3
"""Add or remove content without touching code. See docs/ADMIN.md.

  python3 scripts/admin.py list
  python3 scripts/admin.py add bible --id web --name "World English Bible" --short WEB --lang en \
        --license "Public domain" --file path/to/web.json [--redletter red.json]
  python3 scripts/admin.py add original --id wlc --name "Westminster Leningrad Codex" --lang he --file osmhb.xml
  python3 scripts/admin.py add original --id nestle1904 --name "Nestle 1904" --lang grc --file Nestle1904.csv
  python3 scripts/admin.py add crossrefs --id openbible --name "OpenBible cross references" --file cross-references.txt
  python3 scripts/admin.py add map --id biblical-places --name "Biblical places" --file places.json
  python3 scripts/admin.py check
  python3 scripts/admin.py remove bible/web --yes
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import convert  # noqa: E402

CONTENT = build.CONTENT
FIELDS = ("short", "lang", "license", "source", "description", "order", "kind")


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


BIBLE_XML = {"bible-xml": None, "osis-xml": "osis", "usfx": "usfx", "zefania": "zefania", "usx": "usx", "usfm": "usfm"}


def convert_text(src, fmt, dst, red_dst=None):
    fmt = fmt or ("bible-xml" if src.is_dir() else None) or {".xml": "bible-xml", ".csv": "nestle-csv", ".tsv": "nestle-csv",
                       ".usx": "usx", ".usfm": "usfm", ".sfm": "usfm", ".zip": "bible-xml"}.get(src.suffix.lower(), "copy")
    if fmt in BIBLE_XML:
        tagged, red, info = convert.convert_bible(src, BIBLE_XML[fmt])
        write_json(dst, tagged)
        note = f"{fmt} (detected {info['format']})"
        if red and red_dst is not None and not red_dst.exists():
            write_json(red_dst, red)
            note += f", {len(red)} red-letter verses written to {red_dst.name}"
        for w in info["warnings"][:5]:
            print("  warning:", w)
        return note
    if fmt == "nestle-csv":
        write_json(dst, convert.nestle_csv_to_tagged(src))
    else:
        shutil.copyfile(src, dst)
    return fmt


def cmd_add(a):
    d = CONTENT / a.type / a.id
    d.mkdir(parents=True, exist_ok=True)
    mf = d / "meta.json"
    meta = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    meta.update(id=a.id, type=a.type)
    if a.name:
        meta["name"] = a.name
    if "name" not in meta:
        sys.exit("--name is required for a new item")
    for k in FIELDS:
        if getattr(a, k) is not None:
            meta[k] = getattr(a, k)
    src = Path(a.file).expanduser() if a.file else None
    if src and not src.exists():
        sys.exit(f"File not found: {src}")

    if a.type in build.TEXT_TYPES:
        if src:
            print("converted as:", convert_text(src, a.format, d / "text.json", d / "redletter.json"))
        elif not (d / "text.json").exists():
            sys.exit("--file is required (the Bible text)")
        if a.redletter:
            shutil.copyfile(Path(a.redletter).expanduser(), d / "redletter.json")
        if a.type == "original" and not meta.get("lang"):
            sys.exit("--lang is required for original texts (he for Hebrew, grc for Greek)")
    elif a.type == "crossrefs":
        if src:
            fmt = a.format or ("openbible" if src.suffix.lower() in (".txt", ".tsv") else "json")
            if fmt == "openbible":
                write_json(d / "xrefs.json", convert.openbible_to_xrefs(src))
            else:
                shutil.copyfile(src, d / "xrefs.json")
    elif a.type == "commentary":
        if src:
            shutil.copyfile(src, d / "commentary.json")
    elif a.type == "map":
        if src:
            shutil.copyfile(src, d / "places.json")
        if a.basemap:
            bm = Path(a.basemap).expanduser()
            shutil.copyfile(bm, d / bm.name)
            meta["basemap"] = bm.name
        if a.bounds:
            meta["bounds"] = [float(x) for x in a.bounds.split(",")]
    elif a.type == "manuscript":
        if src:
            shutil.copyfile(src, d / "images.json")
    elif a.type == "lexicon":
        if meta.get("kind") == "strongs":
            meta.setdefault("files", {})
            for key, p, name in (("hebrew", a.hebrew, "hebrew.json"), ("greek", a.greek, "greek.js")):
                if p:
                    shutil.copyfile(Path(p).expanduser(), d / name)
                    meta["files"][key] = name
        elif meta.get("kind") == "dictionary":
            if src:
                shutil.copyfile(src, d / "dictionary.json")
        else:
            sys.exit("--kind must be strongs or dictionary for lexicons")
    write_json(mf, meta)
    print(f"Wrote content/{a.type}/{a.id}")
    if not a.no_check:
        cmd_check(a)


def cmd_check(_a=None):
    tmp = tempfile.mkdtemp()
    try:
        build.main(["--out", tmp])
    except SystemExit as e:
        if e.code not in (0, None):
            print("\nContent has problems (see ERROR lines above).")
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\nContent OK. Commit and push to publish.")


def cmd_list(_a):
    for f in sorted(CONTENT.glob("*/*/meta.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        mb = sum(p.stat().st_size for p in f.parent.iterdir() if p.is_file()) / 1e6
        print(f"{m.get('type', '?'):12} {m.get('id', '?'):16} {m.get('name', ''):40} {m.get('lang', ''):4} {mb:6.1f} MB")


def cmd_remove(a):
    d = CONTENT / a.path
    if not (d / "meta.json").exists():
        sys.exit(f"No such item: {a.path} (use type/id, e.g. bible/web)")
    if not a.yes:
        sys.exit("Add --yes to confirm removal.")
    shutil.rmtree(d)
    print("Removed", a.path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="add or update an item")
    add.add_argument("type", choices=build.TYPES)
    add.add_argument("--id", required=True)
    add.add_argument("--name")
    for k in FIELDS:
        add.add_argument(f"--{k}", type=int if k == "order" else str)
    add.add_argument("--file")
    add.add_argument("--format", choices=["bible-xml", "osis-xml", "usfx", "zefania", "usx", "usfm", "nestle-csv", "copy", "openbible", "json"])
    add.add_argument("--redletter")
    add.add_argument("--basemap")
    add.add_argument("--bounds", help="south,west,north,east of the basemap image")
    add.add_argument("--hebrew")
    add.add_argument("--greek")
    add.add_argument("--no-check", action="store_true")
    add.set_defaults(fn=cmd_add)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("check", help="validate everything").set_defaults(fn=cmd_check)
    rm = sub.add_parser("remove")
    rm.add_argument("path")
    rm.add_argument("--yes", action="store_true")
    rm.set_defaults(fn=cmd_remove)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
