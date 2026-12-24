#!/usr/bin/env python3
"""Download an eBible.org Bible as the publisher's zip, record its SHA-256 and write a registry fragment. Standard library only.

    python3 scripts/ebible.py fetch grcbrent                      # USFX zip into sources/ebible/, fragment printed
    python3 scripts/ebible.py fetch fraLSG --format usfm --fragment config/sources.d/LANG-01.json
    python3 scripts/ebible.py check sources/ebible/grcbrent_usfx.zip   # read it with the importer; counts books and verses

eBible publishes no checksums, so the SHA-256 of the file as downloaded is the pin. The zip is kept unchanged (the
importer reads the XML or the USFM files inside it). The fragment has `enabled: false` and blank license fields: a person
reads the copyright page (`copr.htm` in the zip) and fills them in before the text is imported. Nothing is written that the
publisher did not state: name and abbreviation come from the zip's own metadata file.
"""
import argparse
import datetime
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "ebible"
BASE = "https://ebible.org/Scriptures/"
AGENT = "bible-study-catalogue-script"
FORMATS = ("usfx", "usfm", "usx")  # eBible does not publish every kind for every text (USX was a 404 for the three tried)
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,40}$")


def url_for(ebible_id, fmt):
    if not ID.match(ebible_id):
        raise ValueError(f"not an eBible translation id: {ebible_id!r}")
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {', '.join(FORMATS)}")
    return f"{BASE}{ebible_id}_{fmt}.zip"


def allowed(url, opener):
    """Does robots.txt of the host allow this agent to fetch the URL? An unreadable robots.txt allows it, as the standard says."""
    host = "/".join(url.split("/")[:3])
    rp = urllib.robotparser.RobotFileParser()
    try:
        with opener(urllib.request.Request(host + "/robots.txt", headers={"User-Agent": AGENT}), timeout=30) as r:
            rp.parse(r.read().decode("utf-8", "replace").splitlines())
    except (urllib.error.URLError, OSError):
        return True
    return rp.can_fetch(AGENT, url)


def download(url, opener=urllib.request.urlopen):
    if not allowed(url, opener):
        raise PermissionError(f"robots.txt does not allow {url}")
    time.sleep(0 if opener is not urllib.request.urlopen else 1)
    with opener(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=120) as r:
        if getattr(r, "status", 200) != 200:
            raise OSError(f"{url}: HTTP {r.status}")
        return r.read()


def metadata(data):
    """name, abbreviation and language of the zip's own `<id>metadata.xml`, when it has one."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            if n.lower().endswith("metadata.xml"):
                root = ET.fromstring(z.read(n).decode("utf-8-sig").encode("utf-8"))
                get = lambda path: (root.findtext(path) or "").strip()  # noqa: E731
                return {"name": get("identification/name"), "short": get("identification/abbreviationLocal"),
                        "iso": get("language/iso"), "scope": get("identification/scope")}
    return {}


def counts(tagged):
    books = tagged["books"]
    return {"books": len(books), "chapters": sum(len(b["chapters"]) for b in books),
            "verses": sum(len(c["verses"]) for b in books for c in b["chapters"])}


def read_zip(data, fmt, books=None):
    """Convert the zip with the site's importer (nothing is written). Raises ValueError for an unknown book code."""
    tmp = ROOT / ".cache" / "ebible-check.zip"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(data)
    try:
        tagged, red, info = convert.convert_bible(tmp, fmt, books)
    finally:
        tmp.unlink(missing_ok=True)
    return tagged, info


def fragment(ebible_id, fmt, url, data, found, meta, today=None):
    item = {
        "id": ebible_id, "repo": "ebible", "path": f"{ebible_id}_{fmt}.zip", "format": fmt,
        "download_url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        "fetched": today or datetime.date.today().isoformat(),
        "name": meta.get("name", ""), "short": meta.get("short", ""), "lang": "", "region": "",
        "license": "", "license_url": "", "attribution": "", "description": "", "type": "bible", "enabled": False,
        "note": f"Read from {url}. The publisher's own scope: {meta.get('scope') or 'not stated'}; language code {meta.get('iso') or 'not stated'}. "
                f"The importer found {found['books']} books, {found['chapters']} chapters and {found['verses']} verses. "
                "License fields are blank: read copr.htm in the zip, then fill them in and set enabled.",
    }
    return {"items": [item]}


def cmd_fetch(a, opener=urllib.request.urlopen):
    url = url_for(a.id, a.format)
    data = download(url, opener)
    if not zipfile.is_zipfile(io.BytesIO(data)):
        sys.exit(f"{url}: the download is not a zip file ({len(data)} bytes)")
    try:
        tagged, info = read_zip(data, a.format)
    except ValueError as e:
        sys.exit(f"{url}: the importer stops: {e}")
    found = counts(tagged)
    dest = Path(a.out) / f"{a.id}_{a.format}.zip"
    sha = hashlib.sha256(data).hexdigest()
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() != sha and not a.force:
        sys.exit(f"{dest} exists with a different SHA-256 ({hashlib.sha256(dest.read_bytes()).hexdigest()}); the publisher changed the file. "
                 "Use --force to replace it, then review what changed.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    frag = fragment(a.id, a.format, url, data, found, metadata(data))
    text = json.dumps(frag, ensure_ascii=False, indent=1) + "\n"
    if a.fragment:
        Path(a.fragment).parent.mkdir(parents=True, exist_ok=True)
        Path(a.fragment).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    print(f"saved {dest} ({len(data):,} bytes, SHA-256 {sha}); {found['books']} books, {found['verses']:,} verses; "
          f"warnings: {len(info['warnings'])}", file=sys.stderr)
    return frag


def cmd_check(a):
    data = Path(a.file).read_bytes()
    fmt = convert.sniff(a.file)
    tagged, info = read_zip(data, fmt, json.loads(a.books) if a.books else None)
    print(json.dumps({"format": fmt, **counts(tagged), "books_list": [b["osisID"] for b in tagged["books"]],
                      "warnings": info["warnings"][:5]}, ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download <id>_<format>.zip from eBible.org")
    f.add_argument("id")
    f.add_argument("--format", choices=FORMATS, default="usfx")
    f.add_argument("--out", default=str(RAW), help="folder for the zip (default sources/ebible)")
    f.add_argument("--fragment", help="write the registry fragment to this file instead of printing it")
    f.add_argument("--force", action="store_true", help="replace a file whose SHA-256 differs")
    f.set_defaults(fn=cmd_fetch)
    c = sub.add_parser("check", help="read a downloaded zip with the importer")
    c.add_argument("file")
    c.add_argument("--books", help='the item\'s books option as JSON, for example {"rename": {"ESG": "Esth"}}')
    c.set_defaults(fn=cmd_check)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
