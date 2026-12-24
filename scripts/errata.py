"""config/errata.tsv: every place where the words a reader sees are meant to differ from the source file. Standard library only.

One row per correction, tab separated, so GitHub shows it as a table:

    work        the site's work, "kind/id" as scripts/audit.py names it
    place       a verse ("Neh.7.73"), or for a dictionary the headword and book ("Arabia, Jer")
    source      the words as the source file has them
    published   the words the site shows
    reason      why they differ
    evidence    what shows the published words are right

The importers apply the rows, scripts/verify/raw.py allows exactly these, and the audit fails on any other difference and on
a row that no longer matches. Changes of formatting only (quotation marks, markup, damaged characters) are not listed here.
"""
import re
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "config" / "errata.tsv"
COLUMNS = ("work", "place", "source", "published", "reason", "evidence")
NOTE = re.compile(r"^(.*) \[corrected: (.*)\]$")  # a reference left as printed, with the right one after it


def rows(path=PATH):
    lines = path.read_text(encoding="utf-8").split("\n")
    if tuple(lines[0].split("\t")) != COLUMNS:
        raise ValueError(f"{path.name}: the first line must name the columns {', '.join(COLUMNS)}")
    out, seen = [], set()
    for n, line in enumerate(lines[1:], 2):
        if not line:
            continue
        cells = line.split("\t")
        if len(cells) != len(COLUMNS) or not all(c.strip() for c in cells):
            raise ValueError(f"{path.name} line {n}: needs {len(COLUMNS)} filled cells separated by tabs")
        row = dict(zip(COLUMNS, cells))
        key = (row["work"], row["place"], row["source"])
        if key in seen:
            raise ValueError(f"{path.name} line {n}: {row['work']} {row['place']} is listed twice")
        seen.add(key)
        out.append(row)
    return out


def verses(work):
    """{"Neh.7.73": text} for one Bible."""
    return {r["place"]: r["published"] for r in rows() if r["work"] == work}


def references(work="dict/smith"):
    """[[headword, book, reference as printed, corrected reference]] for the wrong references of a dictionary."""
    out = []
    for r in rows():
        if r["work"] == work:
            head, book = r["place"].rsplit(", ", 1)
            note = NOTE.match(r["published"])
            if not note or note[1] != r["source"]:
                raise ValueError(f"{PATH.name}: {work} {r['place']}: published must be the source followed by [corrected: ...]")
            out.append([head, book, note[1], note[2]])
    return out


def add_to(items):
    """Puts each Bible's rows on its registry item as "errata", where the importer and the checker look."""
    by = {}
    for r in rows():
        by.setdefault(r["work"], {})[r["place"]] = r["published"]
    for item in items:
        if "text/" + item["id"] in by:
            item["errata"] = by["text/" + item["id"]]
    return items
