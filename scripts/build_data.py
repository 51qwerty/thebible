#!/usr/bin/env python3
"""Build site/data/ (small, sharded static JSON) from source/. Standard library only.

    python3 scripts/build_data.py            # build
    python3 scripts/build_data.py --strict   # also fail if any file exceeds --max-file-kb (used in CI)
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "source", ROOT / "site" / "data"
TAG = re.compile(r"<[^>]+>")
SHARD = 100  # Strong's entries per file
ALL = hashlib.sha1()

NAMES = dict(p.split(":") for p in (
    "Gen:Genesis,Exod:Exodus,Lev:Leviticus,Num:Numbers,Deut:Deuteronomy,Josh:Joshua,Judg:Judges,Ruth:Ruth,"
    "1Sam:1 Samuel,2Sam:2 Samuel,1Kgs:1 Kings,2Kgs:2 Kings,1Chr:1 Chronicles,2Chr:2 Chronicles,Ezra:Ezra,"
    "Neh:Nehemiah,Esth:Esther,Job:Job,Ps:Psalms,Prov:Proverbs,Eccl:Ecclesiastes,Song:Song of Solomon,"
    "Isa:Isaiah,Jer:Jeremiah,Lam:Lamentations,Ezek:Ezekiel,Dan:Daniel,Hos:Hosea,Joel:Joel,Amos:Amos,"
    "Obad:Obadiah,Jonah:Jonah,Mic:Micah,Nah:Nahum,Hab:Habakkuk,Zeph:Zephaniah,Hag:Haggai,Zech:Zechariah,"
    "Mal:Malachi,Matt:Matthew,Mark:Mark,Luke:Luke,John:John,Acts:Acts,Rom:Romans,1Cor:1 Corinthians,"
    "2Cor:2 Corinthians,Gal:Galatians,Eph:Ephesians,Phil:Philippians,Col:Colossians,1Thess:1 Thessalonians,"
    "2Thess:2 Thessalonians,1Tim:1 Timothy,2Tim:2 Timothy,Titus:Titus,Phlm:Philemon,Heb:Hebrews,Jas:James,"
    "1Pet:1 Peter,2Pet:2 Peter,1John:1 John,2John:2 John,3John:3 John,Jude:Jude,Rev:Revelation"
).split(","))
OT = list(NAMES)[:39]


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(data)
    ALL.update(data)
    return data


def num(s):
    return int(re.match(r"\d+", s).group())


def clean(s):
    return re.sub(r"\s+", " ", TAG.sub("", s or "")).strip()


def loose_json(path):
    """Parse JSON even when wrapped like `var x = {...};`."""
    text = path.read_text(encoding="utf-8")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def build_bibles(cfg, manifest):
    for v in cfg["bibles"]:
        f = SRC / v["file"]
        if not f.exists():
            print(f"  skip {v['id']}: {f.relative_to(ROOT)} not found")
            continue
        work = json.loads(f.read_text(encoding="utf-8"))
        sha, order = hashlib.sha1(), []
        for b in work["books"]:
            chapters = []
            for ch in b["chapters"]:
                n = num(ch["osisID"].split(".")[1])
                verses = []
                for it in ch["content"]:
                    if it.get("type") != "verse":
                        continue
                    vn = num(it["osisID"].split(".")[2])
                    verses.extend([None] * (vn - len(verses)))
                    verses[vn - 1] = it["text"].strip()
                chapters.extend([[]] * (n - len(chapters)))
                chapters[n - 1] = verses
            path = OUT / "bibles" / v["lang"] / v["id"] / f"{b['osisID']}.json"
            sha.update(dump(path, {"b": b["osisID"], "v": v["id"], "c": chapters}))
            order.append((b["osisID"], len(chapters)))
        manifest["versions"].append({k: v[k] for k in ("id", "lang", "name", "license")} | {"h": sha.hexdigest()[:8]})
        if not manifest["books"]:  # first version found defines book order and chapter counts
            manifest["books"] = [
                {"id": i, "name": NAMES.get(i, i), "ch": c, "t": "OT" if i in OT else ("NT" if i in NAMES else "AP")}
                for i, c in order
            ]
        print(f"  {v['id']}: {len(order)} books")


def build_strongs(manifest):
    entries, top = {}, {"H": 0, "G": 0}

    def add(letter, n, e):
        entries.setdefault((letter, (n - 1) // SHARD), {})[f"{letter}{n}"] = {k: x for k, x in e.items() if x}
        top[letter] = max(top[letter], n)

    heb = SRC / "strongs" / "hebrew.json"
    if heb.exists():
        d = loose_json(heb)
        for key, e in d.get("dict", d).items():
            w = e.get("w", {})
            add("H", num(key[1:]), {"lemma": w.get("w"), "xlit": w.get("xlit"), "pron": w.get("pron"), "pos": w.get("pos"),
                                    "src": clean(e.get("source")), "def": clean(e.get("meaning")), "use": clean(e.get("usage"))})
    grk = SRC / "strongs" / "greek.js"
    if grk.exists():
        for key, e in loose_json(grk).items():
            digits = re.sub(r"\D", "", key)
            if digits:
                add("G", int(digits), {"lemma": e.get("lemma"), "xlit": e.get("translit") or e.get("xlit"),
                                       "src": clean(e.get("derivation")),
                                       "def": clean(e.get("strongs_def") or e.get("def") or e.get("definition")),
                                       "use": clean(e.get("kjv_def") or e.get("usage"))})
    for (letter, shard), data in entries.items():
        dump(OUT / "strongs" / letter / f"{shard:03d}.json", data)
    if entries:
        manifest["strongs"] = {"shard": SHARD, **top}
    print(f"  strongs: H{top['H']} G{top['G']}")


def build_webster(manifest):
    f = SRC / "webster" / "dictionary.json"
    if not f.exists():
        print("  webster: source/webster/dictionary.json not found")
        return
    raw = json.loads(f.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        pairs = raw.items()
    else:
        pick = lambda r, keys: next((r[k] for k in keys if k in r), "")
        pairs = ((pick(r, ("word", "term", "name")), pick(r, ("definition", "def", "meaning", "text"))) for r in raw)
    shards = {}
    for word, d in pairs:
        w = re.sub(r"[^a-z]", "", str(word).lower())
        if not w:
            continue
        d = d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)
        s = shards.setdefault((w + "__")[:2], {})
        s[w] = s[w] + "\n" + d if w in s else d
    for k, s in shards.items():
        dump(OUT / "webster" / f"{k}.json", s)
    manifest["webster"] = True
    print(f"  webster: {sum(len(s) for s in shards.values())} headwords in {len(shards)} files")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="exit 1 if a file exceeds --max-file-kb")
    ap.add_argument("--max-file-kb", type=int, default=1500)
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config" / "versions.json").read_text(encoding="utf-8"))
    if OUT.exists():
        shutil.rmtree(OUT)
    manifest = {"versions": [], "books": [], "webster": False}
    print("Building bibles")
    build_bibles(cfg, manifest)
    if not manifest["versions"]:
        sys.exit("No Bible sources found in source/bibles. Run scripts/migrate_from_old_repo.sh first.")
    print("Building lexicons")
    build_strongs(manifest)
    build_webster(manifest)
    manifest["build"] = ALL.hexdigest()[:8]
    dump(OUT / "manifest.json", manifest)

    files = sorted(((p.stat().st_size, p) for p in OUT.rglob("*.json")), reverse=True)
    print(f"\n{len(files)} files, {sum(s for s, _ in files) / 1e6:.1f} MB uncompressed. Largest:")
    for size, p in files[:5]:
        print(f"  {size / 1024:8.0f} KB  {p.relative_to(OUT)}")
    if args.strict and files[0][0] > args.max_file_kb * 1024:
        sys.exit(f"File over {args.max_file_kb} KB budget: {files[0][1].relative_to(OUT)}")


if __name__ == "__main__":
    main()
