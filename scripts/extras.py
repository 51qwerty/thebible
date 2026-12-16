#!/usr/bin/env python3
"""Study content that is not a Bible text: lexicons, places, creeds, Daily Light and the Find Help topics.

    python3 scripts/extras.py fetch    # download what is missing into sources/
    python3 scripts/extras.py import   # write content/{lexica,map,guide}/ from sources/

Files from git repositories are taken at a fixed commit. Everything is kept in the repository (compressed), and its
SHA-256 is pinned in config/extras.json, so a changed download is refused. Licences: see NOTICE.md.
Standard library only.
"""
import gzip
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import limits  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources"
PINS = ROOT / "config" / "extras.json"


def _git(repo, commit, path):
    return f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"


BDB = ("openscriptures/HebrewLexicon", "21c9add13bc727d3a951361778e97e3ff7afd1ce")
ABBOTT = ("translatable-exegetical-tools/Abbott-Smith", "8c00cb244761aa23659421a8cbbbf7a3b27b7d59")
DODSON = ("biblicalhumanities/Dodson-Greek-Lexicon", "74f70358d4acfaf2f980bf2feb58ab7115cbbcbc")
GEO = ("openbibleinfo/Bible-Geocoding-Data", "7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f")
THEO = ("robertrouse/theographic-bible-metadata", "4886c5adb73e2237463cc35d3e97cb4a8614fabd")
CREEDS = ("NonlinearFruit/Creeds.json", "2ae21a4c5387ecc91f474c9d3d67c826d2a6b9d5")

# {file under sources/: url}. A name ending in .gz is stored compressed; its pin is of the uncompressed bytes.
FILES = {
    "lexica/BrownDriverBriggs.xml.gz": _git(*BDB, "BrownDriverBriggs.xml"),
    "lexica/LexicalIndex.xml.gz": _git(*BDB, "LexicalIndex.xml"),
    "lexica/HebrewLexicon-readme.md": _git(*BDB, "readme.md"),
    "lexica/abbott-smith.tei.xml.gz": _git(*ABBOTT, "abbott-smith.tei.xml"),
    "lexica/Abbott-Smith-README.md": _git(*ABBOTT, "README.md"),
    "lexica/dodson.csv.gz": _git(*DODSON, "dodson.csv"),
    "lexica/Dodson-LICENSE": _git(*DODSON, "LICENSE"),
    "places/ancient.jsonl.gz": _git(*GEO, "data/ancient.jsonl"),
    "places/license.txt": _git(*GEO, "license.txt"),
    **{f"places/theographic/{n}.json.gz": _git(*THEO, f"json/{n}.json") for n in ("events", "places", "verses")},
    "places/theographic/pauls_journeys_all.geojson": _git(*THEO, "geo/pauls_journeys_all.geojson"),
    "places/theographic/LICENSE": _git(*THEO, "LICENSE"),
    # OpenBible's own outline files for the places it types as regions (list: config/region-files.json)
    **{f"places/geometry/{n}": _git(*GEO, f"geometry/{n}")
       for n in json.loads((ROOT / "config" / "region-files.json").read_text(encoding="utf-8"))},
    "topics/topic-scores.txt.gz": "https://a.openbible.info/data/topic-scores.zip",  # the one file in the zip
    "creeds/README.md": _git(*CREEDS, "README.md"),
    "creeds/scottish-prayer-book-1912.txt.gz": "https://www.gutenberg.org/cache/epub/29622/pg29622.txt",
    **{f"creeds/{n}.json.gz": _git(*CREEDS, f"creeds/{n}.json") for n in
       ("nicene_creed", "athanasian_creed", "westminster_confession_of_faith", "westminster_shorter_catechism",
        "london_baptist_1689")},
}


def read(name):
    """A file under sources/, checked against its pin."""
    data = (RAW / name).read_bytes()
    if name.endswith(".gz"):
        data = limits.inflate(data, name, wbits=31)
    if hashlib.sha256(data).hexdigest() != json.loads(PINS.read_text(encoding="utf-8")).get(name):
        sys.exit(f"sources/{name} differs from the SHA-256 in config/extras.json")
    return data


def fetch(accept=False):
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for name, url in FILES.items():
        f = RAW / name
        if f.exists():
            data = f.read_bytes()
            if name.endswith(".gz"):
                data = limits.inflate(data, name, wbits=31)
        else:
            request = urllib.request.Request(url, headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                data = r.read(limits.LIMIT + 1)
            if len(data) > limits.LIMIT:
                sys.exit(f"{url}: too large")
            if url.endswith(".zip"):
                z = zipfile.ZipFile(io.BytesIO(data))
                data = limits.member(z, Path(name).stem)
        digest = hashlib.sha256(data).hexdigest()
        if name not in pins and not accept:
            sys.exit(f"{name}: no SHA-256 pinned in config/extras.json. Review the download, then run fetch --accept.")
        if pins.setdefault(name, digest) != digest:
            sys.exit(f"{name} differs from the SHA-256 in config/extras.json. Review it, then remove that line to accept it.")
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".gz") else data)
            print("  fetched", name)
    PINS.write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8")


def write(kind, item_id, files):
    """content/<kind>/<id>/: files is {name: object}. JSON, compressed if the name ends in .gz."""
    d = ROOT / "content" / kind / item_id
    d.mkdir(parents=True, exist_ok=True)
    for name, obj in files.items():
        data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
        (d / name).write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".gz") else data)


def build():
    for name in FILES:
        if not (RAW / name).exists():
            sys.exit(f"sources/{name} is missing: run python3 scripts/extras.py fetch")
    import guides
    import lexica
    import places
    for module in (lexica, places, guides):
        module.build()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": lambda: fetch("--accept" in sys.argv), "import": build}.get(command, lambda: sys.exit(__doc__))()
