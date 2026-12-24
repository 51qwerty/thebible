#!/usr/bin/env python3
"""Check content/notes/ against the raw files in sources/, with its own readers (not those of scripts/studynotes.py).

    python3 scripts/verify/notes.py        exit 1 on any difference; prints the counts

unfoldingWord notes: every row of every table is one entry of its book with the same ID, reference, quote, occurrence,
support article and note, and nothing else is there. Tyndale: the same against its table, and against the publisher's XML:
every item is one entry, the entry's letters run in the same order through the item's text (the XML copy has names
inserted, so it may hold more), and the verses are those the item names. Academy: every article's three files.
"""
import collections
import gzip
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from canon import USFM_TO_OSIS  # noqa: E402
from versify import kjv_counts  # noqa: E402

RAW, OUT = ROOT / "sources", ROOT / "content" / "notes"
MOVED = {("3John", 1, 15): (1, 14), ("Rev", 12, 18): (13, 1)}  # where the sources number a verse the KJV does not have


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def entries(data):
    """(chapter or None, entry) for every entry of a book file."""
    yield from ((None, e) for e in data["front"])
    for c, list_ in data["c"].items():
        yield from ((int(c), e) for e in list_)


def table(path):
    for line in path.read_text(encoding="utf-8").split("\n")[1:]:
        if line:
            p = line.split("\t")
            if len(p) == 6:
                p[5:] = p[5].split(" ", 1)
            yield [p[0].strip(), p[1], p[2], p[3], p[4], p[5].strip(), p[6].replace("\\n", "\n").rstrip("\n")]


def bad_verses(book, c, e):
    """True when an entry points at a verse the site does not have."""
    counts = kjv_counts()
    if "v" not in e:
        return False
    return not all(0 < v <= counts.get((book, ch), 0) for ch, v in [(c, e["v"]), (e.get("ec", c), e.get("ve", e["v"]))]
                   + [(c, v) for v in e.get("also", [])])


def compare(name, tables, want_key, got_key, problems):
    """One Counter of rows per book, from the table and from content/."""
    total = 0
    books = {USFM_TO_OSIS[p.stem.removeprefix("tn_")]: p for p in tables}
    have = {p.name.removesuffix(".json.gz") for p in (OUT / name).glob("*.json.gz")}
    if set(books) != have or len(books) != 66:
        problems.append(f"{name}: books differ: {sorted(set(books) ^ have)[:5]} ({len(books)} tables)")
    for book, path in books.items():
        if book not in have:
            continue
        got = list(entries(load(OUT / name / f"{book}.json.gz")))
        want = collections.Counter(want_key(r) for r in table(path))
        found = collections.Counter(got_key(e) for _, e in got)
        if want != found:
            problems.append(f"{name}: {book} differs from its table: {sum((want - found).values())} rows missing or altered, "
                            f"{sum((found - want).values())} entries not in the table")
        wrong = [e["ref"] for c, e in got if bad_verses(book, c, e)]
        if wrong:
            problems.append(f"{name}: {book} points at verses that do not exist: {wrong[:3]}")
        for c, e in got:  # an entry is filed under the chapter its reference names
            ref = e["ref"].split(":")[0]
            if ref.isdigit() and c != int(ref) and (book, int(ref)) != ("Rev", 12):
                problems.append(f"{name}: {book} {e['ref']} is filed under chapter {c}")
                break
        total += len(got)
    return total


def uw(problems):
    return compare("uw-notes", sorted((RAW / "unfoldingword-tn").glob("tn_*.tsv")),
                   lambda r: (r[0], r[1], r[2], r[3], r[4], int(r[5] or 0), r[6]),
                   lambda e: (e["ref"], e["id"], e.get("tags", ""), e.get("sr", ""), e.get("q", ""), e.get("o", 0), e.get("t", "")), problems)


def tyndale(problems):
    total = compare("tyndale-notes", sorted((RAW / "tyndale-notes" / "ingredients").glob("*.tsv")),
                    lambda r: (r[0], r[3], r[4], r[6]), lambda e: (e["ref"], e.get("sr", ""), e.get("q", ""), e.get("t", "")), problems)
    short = {"Pr": "Prov", "Hagg": "Hag", "Jon": "Jonah", "1Thes": "1Thess", "2Thes": "2Thess", "1Jn": "1John", "2Jn": "2John", "3Jn": "3John"}
    items = collections.defaultdict(list)
    for item in ET.parse(RAW / "tyndale-notes-xml" / "Tyndale Open Study Notes" / "StudyNotes.xml").getroot().findall("item"):
        items[item.get("name")].append((item.findtext("refs").strip(), re.sub(r"\s", "", "".join(item.find("body").itertext()))))
    for path in sorted((OUT / "tyndale-notes").glob("*.json.gz")):
        book = path.name.removesuffix(".json.gz")
        for c, e in entries(load(path)):
            text = re.sub(r"[\s*]", "", e["t"])
            for i, (ref, xml) in enumerate(items.get(e["id"], [])):
                rest = iter(xml)
                if all(ch in rest for ch in text):
                    break
            else:
                problems.append(f"tyndale-notes: {e['id']} is not the text of the publisher's XML")
                continue
            del items[e["id"]][i]
            m = re.fullmatch(r"(\w+)\.(\d+)\.(\d+)(?:-(\d+)(?:\.(\d+))?)?", ref)
            start = (int(m[2]), int(m[3]))
            end = start if not m[4] else (int(m[4]), int(m[5])) if m[5] else (start[0], int(m[4]))
            named = short.get(m[1], m[1])
            start, end = (MOVED.get((named, *p), p) for p in (start, end))
            if named != book or (c, e["v"]) != start or (e.get("ec", c), e.get("ve", e["v"])) != end:
                problems.append(f"tyndale-notes: {e['id']} has other verses than the XML's {ref}")
    left = sum(len(v) for v in items.values())
    if left:
        problems.append(f"tyndale-notes: {left} XML items have no entry")
    return total


def academy(problems):
    got = load(OUT / "uw-academy" / "articles.json.gz")
    want = {f"{p.parent.parent.name}/{p.parent.name}" for p in (RAW / "unfoldingword-ta").glob("*/*/01.md")}
    if want != set(got):
        problems.append(f"uw-academy: articles differ: {sorted(want ^ set(got))[:5]}")
    for key in want & set(got):
        folder = RAW / "unfoldingword-ta" / key
        for field, name in (("title", "title.md"), ("question", "sub-title.md"), ("text", "01.md")):
            f = folder / name
            raw = f.read_text(encoding="utf-8") if f.exists() else ""
            if field != "title" or raw.strip():
                if "".join(raw.split()) != "".join(got[key][field].split()):
                    problems.append(f"uw-academy: {key} {field} differs from {name}")
    return len(got)


def aquifer(key):
    return [x for f in sorted((RAW / key / "eng" / "json").glob("*.content.json")) for x in json.loads(f.read_text(encoding="utf-8"))]


def bare(source_html):
    """The paragraphs of a source item, each as its words: tags out, entities read."""
    parts = re.split(r"</?(?:p|ul|li)\b[^>]*>", source_html)
    return [w for w in (" ".join(html.unescape(re.sub(r"<[^>]*>", "", x)).split()) for x in parts) if w]


def shown(note):
    """The paragraphs the site shows for a stored note or definition: link targets and the marks of the markup out."""
    note = re.sub(r"\[([^\]]*)\]\((?:bible|dict):[^)]*\)", r"\1", note)
    note = re.sub(r"\{[^|{}]+\|([^{}]*)\}", r"\1", note)
    return [w for w in (" ".join(re.sub(r"^\* |\*\*", "", x).split()) for x in note.split("\n")) if w]


def biblica(problems):
    """Every item of Biblica's three English sets is one entry with the same words; verses exist; term links lead somewhere."""
    terms = json.loads((ROOT / "content" / "lexicon" / "biblica-terms" / "dictionary.json").read_text(encoding="utf-8"))
    source = aquifer("biblica-terms")
    if [(x["title"], bare(x["content"])) for x in source] != [(t["word"], shown(t["definition"])) for t in terms]:
        problems.append("biblica-terms: headings or words differ from the source")
    keys = {re.sub(r"[^a-z0-9]", "", t["word"].lower()) for t in terms}
    got, notes, intros = {}, 0, 0
    for path in sorted((OUT / "biblica-notes").glob("*.json.gz")):
        book = path.name.removesuffix(".json.gz")
        for c, e in entries(load(path)):
            got[e["id"]] = (c, e)
            if bad_verses(book, c, e):
                problems.append(f"biblica-notes: {e['ref']} points at verses that do not exist")
            if any(k not in keys for k in re.findall(r"\(dict:biblica-terms/([^)]*)\)", e["t"])):
                problems.append(f"biblica-notes: {e['ref']} names a term that is not there")
    for key, intro in (("biblica-notes", False), ("biblica-intros", True)):
        for x in aquifer(key):
            c, e = got.pop(x["content_id"], (0, None))
            if e is None or (c is None) != intro or e["ref"] != x["title"] or shown(e["t"]) != bare(x["content"]):
                problems.append(f"{key}: {x['title']} is missing or differs")
                continue
            intros += intro
            notes += not intro
            if not intro:  # the start of the passage (the two numbers the KJV lacks move, as for the other notes)
                first = x["index_reference"].split("-")[0]
                if (c, e["v"]) != (int(first[2:5]), int(first[5:])):
                    problems.append(f"{key}: {x['title']} starts at another verse than {first}")
    if got:
        problems.append(f"biblica-notes: {len(got)} entries are not in the sources")
    if (notes, intros, len(terms)) != (751, 66, 551):
        problems.append(f"biblica: {notes} notes, {intros} introductions, {len(terms)} terms; expected 751, 66, 551")
    return notes, intros, len(terms)


def main():
    problems = []
    counts = uw(problems), tyndale(problems), academy(problems)
    notes, intros, terms = biblica(problems)
    for p in problems[:30]:
        print(p)
    print(f"Biblica: {notes} study notes, {intros} book introductions, {terms} key terms")
    print(f"{counts[0]:,} translation notes, {counts[1]:,} study notes, {counts[2]} articles; {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
