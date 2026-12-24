#!/usr/bin/env python3
"""Rashi on the Hebrew Bible in English, from Sefaria's data export.

    python3 scripts/rashi.py fetch    # download what is missing into sources/sefaria-rashi/
    python3 scripts/rashi.py import   # write content/commentary/rashi/ from it

One translation per book, each marked "CC-BY" by Sefaria in the file itself: Metsudah where Sefaria has it under that
licence for the Torah, Joshua, Judges, Samuel and Kings; Judaica Press (A. J. Rosenberg) for the other books. The
files are kept in the repository; config/sefaria-rashi.json pins each by its export generation and SHA-256.
Sefaria numbers verses as the Hebrew Bible does; they are moved to KJV numbering, and an entry whose number changed
says so. Standard library only.
"""
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import ORDER  # noqa: E402
from versify import org_to_english  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "sefaria-rashi"
PINS = ROOT / "config" / "sefaria-rashi.json"
BUCKET = "https://storage.googleapis.com/download/storage/v1/b/sefaria-export/o/"

TORAH = "Rashi Chumash, Metsudah Publications, 2009"
JOSHUA = "The Book of Joshua, Metsudah Publications, 1997"
METSUDAH = "The Metsudah Tanach series, Lakewood, N.J"
JUDAICA = "The Judaica Press complete Tanach with Rashi, translated by A. J. Rosenberg"
NAMES = ("Genesis Exodus Leviticus Numbers Deuteronomy Joshua Judges Ruth I_Samuel II_Samuel I_Kings II_Kings I_Chronicles "
         "II_Chronicles Ezra Nehemiah Esther Job Psalms Proverbs Ecclesiastes Song_of_Songs Isaiah Jeremiah Lamentations Ezekiel "
         "Daniel Hosea Joel Amos Obadiah Jonah Micah Nahum Habakkuk Zephaniah Haggai Zechariah Malachi").split()
BOOKS = {b: n.replace("_", " ") for b, n in zip(ORDER[:39], NAMES)}


def version(book):
    if book in ORDER[:5]:
        return TORAH
    if book == "Josh":
        return JOSHUA
    return METSUDAH if book in ("Judg", "1Sam", "2Sam", "1Kgs", "2Kgs") else JUDAICA


def part(book):
    i = ORDER.index(book)
    return "Torah" if i < 5 else "Prophets" if book in ("Josh", "Judg", "1Sam", "2Sam", "1Kgs", "2Kgs", "Isa", "Jer", "Ezek") \
        or i >= ORDER.index("Hos") else "Writings"


def object_name(book):
    return f"json/Tanakh/Rishonim on Tanakh/Rashi/{part(book)}/Rashi on {BOOKS[book]}/English/{version(book)}.json"


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "static-bible-site/1.0"})
    with urllib.request.urlopen(request, timeout=600) as r:
        return r.read()


def fetch(accept=False):
    RAW.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for book in BOOKS:
        f, name = RAW / f"{book}.json", urllib.parse.quote(object_name(book), safe="")
        pin = pins.get(book)
        if not pin and not accept:
            sys.exit(f"{book}: not pinned in config/sefaria-rashi.json. Run fetch --accept and review the file.")
        if not f.exists():
            generation = pin["generation"] if pin else json.loads(get(
                "https://storage.googleapis.com/storage/v1/b/sefaria-export/o/" + name))["generation"]
            f.write_bytes(get(f"{BUCKET}{name}?alt=media&generation={generation}"))
            print("  fetched", book)
        else:
            generation = pin["generation"] if pin else json.loads(get(
                "https://storage.googleapis.com/storage/v1/b/sefaria-export/o/" + name))["generation"]
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if pins.setdefault(book, {"object": object_name(book), "generation": generation, "sha256": digest})["sha256"] != digest:
            sys.exit(f"{f.name} differs from the SHA-256 in config/sefaria-rashi.json")
    PINS.write_text(json.dumps(pins, indent=1) + "\n", encoding="utf-8")


def load(book):
    raw = (RAW / f"{book}.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != json.loads(PINS.read_text(encoding="utf-8"))[book]["sha256"]:
        sys.exit(f"sefaria-rashi/{book}.json differs from the SHA-256 in config/sefaria-rashi.json")
    data = json.loads(raw)
    if data["license"] != "CC-BY" or data["title"] != f"Rashi on {BOOKS[book]}" or data["versionTitle"] != version(book):
        sys.exit(f"sefaria-rashi/{book}.json: not the expected version or licence ({data['license']}, {data['versionTitle']})")
    return data


class Comment(HTMLParser):
    """One comment's HTML -> (text with *emphasis*, [footnote, ...]). A footnote is <i class="footnote">, set after its
    <sup class="footnote-marker">; the empty <i data-commentator> marks of another commentary carry no text."""

    def __init__(self):
        super().__init__()
        self.body, self.notes, self.stack, self.marker = [], [], [], ""

    def out(self):
        return self.notes[-1] if "note" in self.stack else self.body

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class")
        if tag == "br":
            self.out().append("\n\n")
            return
        if cls == "footnote":
            kind = "note"
            self.notes.append([f"Note {self.marker}. " if self.marker else "Note. "])
        elif cls == "footnote-marker":
            kind, self.marker = "marker", ""
        elif tag in ("b", "i", "em") and "data-commentator" not in dict(attrs):
            kind = "em"
            if "em" not in self.stack[self.stack.index("note") if "note" in self.stack else 0:]:
                self.out().append("\x01")
            else:
                kind = "plain"
        else:
            kind = "plain"
        self.stack.append(kind)

    def handle_endtag(self, tag):
        if tag == "br" or not self.stack:
            return
        kind = self.stack.pop()
        if kind == "em":
            self.out().append("\x02")
        elif kind == "marker":
            self.out().append(f"[{self.marker}]")

    def handle_data(self, data):
        data = data.replace("*", "∗")
        if "marker" in self.stack:
            self.marker += data.strip()
        else:
            self.out().append(data)


def tidy(pieces):
    s = "".join(pieces)
    s = s.replace("\x01\x02", "")
    paragraphs = []
    for p in s.split("\n\n"):
        p = " ".join(p.split())
        # *words* must not begin or end with a space
        p = p.replace("\x01 ", " \x01").replace(" \x02", "\x02 ").replace("\x01\x02", "")
        p = " ".join(p.replace("\x01", "*").replace("\x02", "*").split())
        if p:
            paragraphs.append(p)
    return "\n\n".join(paragraphs)


def comment(markup):
    parser = Comment()
    parser.feed(markup)
    parser.close()
    return [t for t in (tidy(parser.body), *map(tidy, parser.notes)) if t]


def convert(book, chapters):
    """Sefaria's [chapter][verse][comment] -> {chapter: [entry]} in KJV numbering."""
    out, moved, lost = {}, 0, []
    for c, verses in enumerate(chapters, 1):
        for v, comments in enumerate(verses, 1):
            text = "\n\n".join(p for m in comments if m.strip() for p in comment(m))
            if not text:
                continue
            places = org_to_english(book, c, v)
            if places:
                _, kc, kv = places[0]
                entry = {"vs": kv, "ve": places[-1][2] if places[-1][1] == kc else kv, "text": text}
            else:
                kc, entry = c, {"text": text}
                lost.append(f"{book}.{c}.{v}")
            if not places or (kc, kv) != (c, v):
                entry["title"] = f"Hebrew {c}:{v}"
                moved += 1
            out.setdefault(kc, []).append(entry)
    return {str(c): out[c] for c in sorted(out)}, moved, lost


def build():
    out, moved, lost = {}, 0, []
    for book in BOOKS:
        out[book], m, x = convert(book, load(book)["text"])
        moved, lost = moved + m, lost + x
    d = ROOT / "content" / "commentary" / "rashi"
    d.mkdir(parents=True, exist_ok=True)
    meta = {
        "id": "rashi", "type": "commentary", "lang": "en", "license": "CC BY", "name": "Rashi: Commentary on the Hebrew Bible",
        "short": "Rashi", "order": 6,
        "description": "Rabbi Shlomo Yitzchaki (1040-1105), the standard Jewish commentary, on all of the Hebrew Bible, in English.",
        "caveat": "A Jewish commentary: it does not read the Old Testament in the light of the New. Verse numbers are the "
                  "English ones; where the Hebrew number differs it is shown, and references inside the text are as printed, "
                  "often in Hebrew numbering.",
        "attribution": "Rashi. English: Metsudah Publications (Rashi Chumash, 2009: Genesis to Deuteronomy; Joshua, 1997; "
                       "Metsudah Tanach series: Judges, Samuel, Kings) and The Judaica Press complete Tanach with Rashi, "
                       "translated by A. J. Rosenberg (the other books). Digital text: Sefaria (sefaria.org), which marks "
                       "these versions CC BY. Changes: converted from HTML; footnotes moved after their comment; verses "
                       "renumbered.",
        "source": "Sefaria data export", "source_url": "https://github.com/Sefaria/Sefaria-Export",
        "file": "commentary.generated.json"}
    for name, obj in (("meta.json", meta), (meta["file"], out)):
        (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  rashi: {len(out)} books, {sum(map(len, out.values()))} chapters, "
          f"{sum(len(e) for b in out.values() for e in b.values())} entries, {moved} renumbered, no English verse: {lost}")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": lambda: fetch("--accept" in sys.argv), "import": build}.get(command, lambda: sys.exit(__doc__))()
