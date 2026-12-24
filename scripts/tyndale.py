#!/usr/bin/env python3
"""Tyndale House's official downloads (tyndaleopenresources.com, CC BY-SA 4.0). Standard library only.

    python3 scripts/tyndale.py fetch     # download the two zips into sources/tyndale/, pinned by SHA-256
    python3 scripts/tyndale.py import    # write content/lexicon/tyndale-dictionary/ and content/notes/tyndale-articles/

Tyndale Open Bible Dictionary: every article, with each text box and chart where the article asks for it. Tables are
one line per row, cells set apart by " | ". The maps (PDF drawings) and the pictures (which Tyndale cannot share) are
left out, and so are the letter pages that only list headwords.
Introductions, themes and profiles: each book's introduction and summary as one front entry, each theme and profile at
the verses it names. The study notes themselves come from scripts/studynotes.py.
The words are the files' own, in order. Small-capital Bible version names are written in capitals, and superscripts and
subscripts as the Unicode characters. Check with python3 scripts/verify/tyndale.py.
"""
import gzip
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import limits  # noqa: E402
from canon import ORDER  # noqa: E402
from studynotes import english, link_of, osis_ref  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "tyndale"
BASE = "https://tyndaleopenresources.com/wp-content/themes/tyndale-openresources/files/"
FILES = {
    "TyndaleOpenBibleDictionary.zip": "10758ea00dbea7540f9337e43e59c8e4000295c1261e3426bab6f31c31dcff5b",
    "tyndale_open-studynotes.zip": "7b4d5ae088449d5a6925170c4b89b978acee2f78f73dc6b8a278fa948a7e8498",
}
DICTIONARY, NOTES = FILES
FOLDER = "Tyndale Open Study Notes/"
SUP = str.maketrans("0123456789abcdehilmnorstuvwxy", "⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉʰⁱˡᵐⁿᵒʳˢᵗᵘᵛʷˣʸ")
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
HEADING = re.compile(r"h[1-5]|h2-preview|h2-list|box-h2.*|.*-title|.*-h1")
# version names and times of day that are printed in small capitals; other small-capital words ("title") stay as they are
SMALL_CAPS = set("am asv erv jb kjv kph mph nas nasb neb niv njb nkjv nlt nrsv pm reb rsv tev tlb".split())
EMPHASIS = {"ital", "ital-bold", "sc-ital", "ital-bold-sc", "divine-name-ital", "ital-super"}


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        f = RAW / name
        if f.exists():
            continue
        request = urllib.request.Request(BASE + name, headers={"User-Agent": "bible-study-catalogue-script"})
        with urllib.request.urlopen(request, timeout=600) as r:
            data = r.read(limits.LIMIT + 1)
        if hashlib.sha256(data).hexdigest() != digest:
            sys.exit(f"{BASE + name}: not the pinned file")
        f.write_bytes(data)
        print("  fetched", name)


def archive(name):
    f = RAW / name
    if hashlib.sha256(f.read_bytes()).hexdigest() != FILES[name]:
        sys.exit(f"sources/tyndale/{name} differs from its pinned SHA-256")
    return zipfile.ZipFile(f)


def items(z, member):
    return ET.fromstring(limits.member(z, member)).findall("item")


# ---- the words -----------------------------------------------------------------------------------------------------
def plain(s):
    """White space as HTML reads it (a no-break space stays); source text must not be read as markup."""
    return re.sub(r"[ \t\r\n]+", " ", s or "").replace("*", "∗").replace("{", "(").replace("}", ")")


def inline(e, link):
    """The text inside an element with the site's marks. link(anchor, label) writes a link."""
    out = plain(e.text)
    for child in e:
        inner = inline(child, link)
        kind = child.get("class") or ""
        if child.tag == "a":
            inner = link(child, inner)
        elif child.tag == "span":
            if kind == "sup" or kind == "sub":
                inner = inner.translate(SUP if kind == "sup" else SUB)
            elif kind == "sc" and inner in SMALL_CAPS:
                inner = inner.upper()
            elif kind in EMPHASIS and inner.strip() and not re.search(r"[*{}]", inner):
                inner = inner.replace(inner.strip(), f"*{inner.strip()}*", 1)
        elif child.tag == "p":  # a paragraph inside a table cell
            inner = f" {inner} "
        elif child.tag not in ("tab", "x2002"):
            raise ValueError(f"unexpected element {child.tag}")
        else:
            inner = " " + inner
        out += inner + plain(child.tail)
    return out


def tidy(s):
    # "*a**b*" would read as bold: two runs of italics that touch become one
    return " ".join(x for x in s.replace("**", "").split(" ") if x)


def paragraphs(item, link, extra=None):
    """[(kind, text)] for an item: kind is "h" (a heading), "p" or "row"."""
    out = []
    def bare(text):
        """A title as letters only: links reduced to their words, then no marks or spaces."""
        text = re.sub(r"\{>?[^{}|]+\|([^{}]*)\}", r"\1", re.sub(r"\[([^\]]*)\]\(bible:[^)]*\)", r"\1", text))
        return re.sub(r"[\s*∗]", "", text).casefold()

    title = bare(item.findtext("title") or "")

    def walk(e):
        if e.tag == "p":
            text = tidy(inline(e, link))
            kind = e.get("class") or ""
            if not text:
                return
            if kind == "h1" and bare(text) == title:
                return  # the viewer prints the title above the article
            out.append(("h" if HEADING.fullmatch(kind) else "p", text))
        elif e.tag == "table":
            for tr in e.iter("tr"):
                out.append(("row", " | ".join(tidy(inline(td, link)) for td in tr.findall("td"))))
        elif e.tag == "include_items":
            out.extend(extra(e) if extra else [])
        elif e.tag in ("body", "div"):
            if (e.text or "").strip():
                raise ValueError(f"{item.get('name')}: loose text")
            for c in e:
                walk(c)
                if (c.tail or "").strip():
                    out.append(("p", tidy(plain(c.tail))))
        else:
            raise ValueError(f"{item.get('name')}: unexpected element {e.tag}")

    walk(item.find("body"))
    return out


# ---- the dictionary ------------------------------------------------------------------------------------------------
def dictionary():
    z = archive(DICTIONARY)
    letters = sorted(n for n in z.namelist() if re.fullmatch(r"Articles/\w+\.xml", n))
    articles = [i for n in letters for i in items(z, n) if i.get("typename") == "Article"]
    boxes = {("Textboxes", i.get("name")): i for i in items(z, "Textboxes/Textboxes.xml")}
    boxes.update({("Charts", i.get("name")): i for i in items(z, "Charts/Charts.xml")})
    head = lambda i: " ".join(i.findtext("title").split()).replace("*", "∗").replace("|", "/")  # noqa: E731
    heads = {i.get("name"): head(i) for i in articles}
    if len(set(heads.values())) != len(articles):
        raise ValueError("two articles would share a headword")

    def link(a, label):
        href = a.get("href") or ""
        text = label.strip().replace("|", "/")
        m = re.match(r"\?item=(\w+?)_Article_", href)
        if not text or re.search(r"[{}]", text):
            return label
        if m and m[1] in heads:
            return label.replace(label.strip(), "{>%s|%s}" % (heads[m[1]], text))
        found = link_of(text, href)
        if found:  # [label, "Gen.1.1-1.3"]: markup.js takes "Gen.1.1-3"
            start, _, end = found[1].partition("-")
            if end and end.split(".")[0] == start.split(".")[1]:
                start += "-" + end.split(".")[1]
            return label.replace(label.strip(), "{%s|%s}" % (start, text))
        return label  # a study note, a map, a part of this article or a book the site does not number

    used = set()
    # some articles write a box's name with another capital ("AbrahamSBosom" for "AbrahamsBosom")
    cased = {(folder, name.casefold()): (folder, name) for folder, name in boxes}

    def include(e):
        key = (Path(e.get("src")).stem, e.get("name"))
        key = cased.get((key[0], key[1].casefold()), key)
        if key[0] not in ("Textboxes", "Charts"):
            return []  # maps are drawings and pictures are not shipped
        used.add(key)
        box = boxes[key]
        return [("h", head(box))] + paragraphs(box, link)

    lines = lambda parts: "\n".join(("## " if k == "h" else "") + t for k, t in parts)  # noqa: E731
    out = [[heads[i.get("name")], [], "", lines(paragraphs(i, link, include))] for i in articles]
    taken = set(heads.values())
    for key, box in boxes.items():  # one that no article asks for
        if key not in used:
            name = head(box)
            if name in taken:
                name += " (chart)" if key[0] == "Charts" else " (text box)"
            taken.add(name)
            out.append([name, [], "", lines(paragraphs(box, link))])
    if any(not x[3] for x in out):
        raise ValueError("an article has no text")
    return out


# ---- introductions, themes and profiles ----------------------------------------------------------------------------
def note_link(a, label):
    found = link_of(label.strip(), a.get("href"))
    if not found:
        return label
    start, _, end = found[1].partition("-")
    return label.replace(label.strip(), f"[{label.strip()}](bible:{start}{'-' + end if end else ''})")


def markdown(parts):
    """The note markup of site/js/core/notesmd.js. A paragraph that opens like a list, quote or table is kept plain."""
    out = []
    for kind, text in parts:
        if re.match(r"([*+-]\s|\d+[.)]\s|#|>|\|)", text) and not re.match(r"\*[^\s*]", text):
            text = "⁠" + text
        out.append("### " + text if kind == "h" else text)
    return "\n\n".join(out)


def introductions():
    """{book: {"front": [entry], "c": {chapter: [entry]}}}"""
    z = archive(NOTES)
    books = {}
    intros = {}
    for name in ("BookIntros", "BookIntroSummaries"):
        for i in items(z, f"{FOLDER}{name}.xml"):
            book = osis_ref(i.findtext("refs").strip())[0]
            intros.setdefault(book, []).append(i)
    for book, pair in intros.items():
        parts = [p for i in pair for p in paragraphs(i, note_link)]
        books[book] = {"front": [{"id": pair[0].get("name"), "ref": pair[0].findtext("title"), "t": markdown(parts)}], "c": {}}
    for name in ("ThemeNotes", "Profiles"):
        for i in items(z, f"{FOLDER}{name}.xml"):
            book, chapter, verse, end_chapter, end_verse = osis_ref(i.findtext("refs").strip())
            c, v = english(book, chapter, verse)
            ec, ev = english(book, end_chapter, end_verse)
            entry = {"id": i.get("name"), "ref": i.findtext("refs").strip(), "v": v}
            if (ec, ev) != (c, v):
                entry["ve"] = ev
                if ec != c:
                    entry["ec"] = ec
            entry["t"] = markdown(paragraphs(i, note_link))
            data = books.setdefault(book, {"front": [], "c": {}})
            data["c"].setdefault(str(c), []).append(entry)
    for data in books.values():
        data["c"] = {c: data["c"][c] for c in sorted(data["c"], key=int)}
    return {b: books[b] for b in ORDER if b in books}


# ---- what is written -----------------------------------------------------------------------------------------------
CC = "https://creativecommons.org/licenses/by-sa/4.0/"
COMMON = {"license": "CC BY-SA 4.0", "license_url": CC, "share_alike": True, "lang": "en"}


def packed(obj):
    return gzip.compress((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"), 9, mtime=0)


def build():
    d = ROOT / "content" / "lexicon" / "tyndale-dictionary"
    d.mkdir(parents=True, exist_ok=True)
    entries = dictionary()
    (d / "articles.json.gz").write_bytes(packed(entries))
    meta = {"id": "tyndale-dictionary", "type": "lexicon", "kind": "articles", **COMMON, "gloss_lang": "en", "order": 4,
            "name": "Tyndale Open Bible Dictionary", "short": "Tyndale Dictionary",
            "description": "Articles on the people, places, ideas and customs of the Bible, from Tyndale House Publishers. "
                           "Without its maps and pictures.",
            "attribution": "Tyndale Open Bible Dictionary, © 2023 Tyndale House Publishers, CC BY-SA 4.0. Free at "
                           "tyndaleopenresources.com. Reformatted for this site; wording unchanged; maps and pictures left out.",
            "source": "Tyndale Open Bible Dictionary, official download", "source_url": "https://tyndaleopenresources.com/",
            "managed": "tyndale", "file": "articles.json.gz"}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  tyndale-dictionary: {len(entries)} articles")
    d = ROOT / "content" / "notes" / "tyndale-articles"
    d.mkdir(parents=True, exist_ok=True)
    books = introductions()
    for old in d.glob("*.json.gz"):
        old.unlink()
    for book, data in books.items():
        (d / f"{book}.json.gz").write_bytes(packed(data))
    meta = {"id": "tyndale-articles", "type": "notes", "kind": "verses", **COMMON, "order": 4,
            "name": "Tyndale Introductions, Themes and Profiles", "short": "Intros and themes",
            "description": "Book introductions, articles on themes and profiles of people, from Tyndale House Publishers.",
            "attribution": "Tyndale Open Study Notes (book introductions, themes and profiles), © Tyndale House Publishers, "
                           "CC BY-SA 4.0. Free at tyndaleopenresources.com. Reformatted for this site; wording unchanged.",
            "caveat": "One publisher’s views, written for the New Living Translation.",
            "source": "Tyndale Open Study Notes, official download (release 1.25)",
            "source_url": "https://tyndaleopenresources.com/", "managed": "tyndale"}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  tyndale-articles: {len(books)} books, {sum(len(x['front']) for x in books.values())} introductions, "
          f"{sum(len(v) for x in books.values() for v in x['c'].values())} themes and profiles")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
