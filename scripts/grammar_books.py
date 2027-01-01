#!/usr/bin/env python3
"""Grammar books read as page images: Gesenius, Burton and Trench (docs/GRAMMAR_BOOKS.md).

    python3 scripts/grammar_books.py fetch    # download each book's page list into sources/grammar-books/
    python3 scripts/grammar_books.py import   # write content/guide/grammar-<id>/ from those files

No text is read from the pages. Each book becomes a guide whose pages are its printed sections, with a link to the image
of every printed page in the section. The headings and page numbers in config/grammar-books.json are typed from each
book's table of contents. "fetch" needs a network; "import" needs the standard library alone.
"""
import gzip
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
import grammar_text  # noqa: E402
import lang_rules  # noqa: E402
import limits  # noqa: E402

ROOT = extras.ROOT
LIST = ROOT / "config" / "grammar-books.json"
AGENT = {"User-Agent": "static-bible-site/1.0"}
PART = 50  # sections to a file


def books():
    return json.loads(LIST.read_text(encoding="utf-8"))["books"]


def raw_path(b):
    return ROOT / "sources" / "grammar-books" / f"{b['id']}.json.gz"


def fetch():
    for b in books():
        if raw_path(b).exists():
            continue
        address = f"https://iiif.archive.org/iiif/3/{b['archive_id']}/manifest.json"
        with urllib.request.urlopen(urllib.request.Request(address, headers=AGENT), timeout=120) as r:
            data = r.read(20_000_000)
        raw_path(b).parent.mkdir(parents=True, exist_ok=True)
        raw_path(b).write_bytes(gzip.compress(data, 9, mtime=0))
        print("  ", raw_path(b).relative_to(ROOT), hashlib.sha256(data).hexdigest())


def leaves(b):
    """The address of every page image of the scan, by leaf number."""
    data = limits.inflate(raw_path(b).read_bytes(), raw_path(b).name, wbits=31)
    if hashlib.sha256(data).hexdigest() != b["manifest_sha256"]:
        sys.exit(f"{raw_path(b)} differs from the SHA-256 in config/grammar-books.json")
    return [c["items"][0]["items"][0]["body"]["id"] for c in json.loads(data)["items"]]


def guide_of(b):
    images = leaves(b)
    sections = b["sections"]
    last = b["last_page"]
    pages = []
    for n, (ident, title, group, first) in enumerate(sections):
        # a section may end part of the way down the page the next one begins on, so that page belongs to both
        end = sections[n + 1][3] if n + 1 < len(sections) else last
        links = [["sp", [[f"Page {p}", images[p + b["page_offset"]]]]] for p in range(first, max(first, end) + 1)]
        pages.append({"id": ident, "title": title, "group": group, "part": f"p{n // PART:02d}", "blocks": links})
    front = [["sp", [[f"Image {n + 1}", images[n]]]] for n in range(*b["front_leaves"])]
    pages.insert(0, {"id": "front", "title": "Title page, preface and contents", "group": sections[0][2], "part": "p00", "blocks": front})
    notice = (f"{b['edition']}. The pages are images of the printed book, held at the Internet Archive: "
              "each link opens one page. The text cannot be searched here.")
    guide = {"notice": notice, "pages": pages}
    if b.get("terms"):
        guide["terms"] = b["terms"]
    if b.get("words"):
        words = {}
        for word, ids in b["words"].items():
            words.setdefault(lang_rules.fold(word, "grc"), []).extend(ids)
        # where the Greek texts file a word under another dictionary form than the one the book heads its section with
        for lemma, headword in b.get("lemmas", {}).items():
            words.setdefault(lang_rules.fold(lemma, "grc"), []).extend(b["words"][headword])
        guide["words"] = {w: sorted(set(ids)) for w, ids in sorted(words.items())}
    return grammar_text.add_text(b, guide, images)


def meta(b, order):
    features = {"grammarPages": b["lang"]} if b.get("terms") or b.get("words") else {}
    typed = {"attribution": f"{b['author']}. Typed by software from page images at the Internet Archive.",
             "caveat": grammar_text.CAVEAT} if grammar_text.typed(b) else {}
    return {"id": f"grammar-{b['id']}", "type": "guide", "lang": "en", "file": "guide.json", "book": True,
            "name": b["name"], "short": b["short"], "order": order, "year": b["year"], "category": "Grammar",
            "license": "Public domain", "description": f"{b['author']}, {b['name'].rsplit(' (', 1)[0]}.",
            "attribution": f"{b['author']}. Page images at the Internet Archive.",
            "source_url": f"https://archive.org/details/{b['archive_id']}", "features": features, **typed}


def build():
    for order, b in enumerate(books(), 950):
        guide = guide_of(b)
        extras.write("guide", f"grammar-{b['id']}", {"meta.json": meta(b, order), "guide.json": guide})
        print(f"  grammar-{b['id']}: {len(guide['pages'])} pages")


if __name__ == "__main__":
    {"fetch": fetch, "import": build}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
