#!/usr/bin/env python3
"""Check content/lexicon/tyndale-dictionary and content/notes/tyndale-articles against the zips in sources/tyndale/,
with its own readers (none of scripts/tyndale.py).

    python3 scripts/verify/tyndale.py      exit 1 on any difference; prints the counts

For every article, introduction, theme and profile: the letters and punctuation of the source item, in order, are those
of the entry, once marks, links, white space and letter case are set aside. Every text box and chart appears.
"""
import gzip
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "sources" / "tyndale"


def squeeze(s):
    return re.sub(r"[\s*∗|#{}()⁠]", "", unicodedata.normalize("NFKC", s)).casefold()


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def items(z, member):
    return ET.fromstring(z.read(member)).findall("item")


def title(i):
    return squeeze(i.findtext("title"))


def words(item, boxes, used):
    """The item's text in order, with the boxes and charts it includes; the title paragraph that repeats it left out."""
    out = []

    def walk(e):
        if e.tag == "include_items":
            folder, name = Path(e.get("src")).stem, e.get("name").casefold()
            key = next((k for k in boxes if k[0] == folder and k[1].casefold() == name), None)
            if folder in ("Textboxes", "Charts") and key is None:
                raise ValueError(f"no box {name}")
            if key:
                used.add(key)
                out.append(boxes[key].findtext("title"))
                out.append(words(boxes[key], boxes, used))
            return
        if e.tag == "p" and e.get("class") == "h1" and squeeze("".join(e.itertext())) == title(item):
            return
        out.append(e.text or "")
        for c in e:
            walk(c)
            out.append(c.tail or "")

    walk(item.find("body"))
    return "".join(out)


def check_dictionary(problems):
    z = zipfile.ZipFile(RAW / "TyndaleOpenBibleDictionary.zip")
    boxes = {(folder, i.get("name")): i for folder in ("Textboxes", "Charts") for i in items(z, f"{folder}/{folder}.xml")}
    arts = [i for n in sorted(z.namelist()) if re.fullmatch(r"Articles/\w+\.xml", n) for i in items(z, n)]
    lists = [i for i in arts if i.get("typename") != "Article"]
    arts = [i for i in arts if i.get("typename") == "Article"]
    for i in lists:  # the pages left out hold only their letter and links to headwords
        if any(p.get("class") not in ("h1", "toc") for p in i.iter("p")):
            problems.append(f"letter page {i.get('name')} has text of its own")
    got = load(ROOT / "content" / "lexicon" / "tyndale-dictionary" / "articles.json.gz")
    unlinked = lambda t: re.sub(r"\{>?[^{}|]+\|([^{}]*)\}", r"\1", t)  # noqa: E731
    used = set()
    for item, entry in zip(arts, got):
        if squeeze(entry[0]) != title(item) or squeeze(unlinked(entry[3])) != squeeze(words(item, boxes, used)):
            problems.append(f"article {item.get('name')} differs")
    rest = [boxes[k] for k in boxes if k not in used]
    for item, entry in zip(rest, got[len(arts):]):
        if squeeze(unlinked(entry[3])) != squeeze(words(item, boxes, used)):
            problems.append(f"box {item.get('name')} differs")
    if len(got) != len(arts) + len(rest):
        problems.append(f"{len(got)} entries, {len(arts)} articles and {len(rest)} other boxes in the source")
    heads = {e[0] for e in got}
    broken = [t for e in got for t in re.findall(r"\{>([^{}|]+)\|", e[3]) if t not in heads]
    if broken:
        problems.append(f"{len(broken)} links to no article, e.g. {broken[:3]}")
    print(f"  dictionary: {len(arts)} articles, {len(used)} boxes and charts in them, {len(rest)} on their own, "
          f"{len(lists)} letter pages left out")


def check_notes(problems):
    z = zipfile.ZipFile(RAW / "tyndale_open-studynotes.zip")
    got = {}
    for f in (ROOT / "content" / "notes" / "tyndale-articles").glob("*.json.gz"):
        data = load(f)
        for e in data["front"] + [e for c in data["c"].values() for e in c]:
            got[e["id"]] = re.sub(r"\[([^\]]*)\]\(bible:[^)]*\)", r"\1", e["t"])
    count = {}
    front = {}
    for name in ("BookIntros", "BookIntroSummaries", "ThemeNotes", "Profiles"):
        found = items(z, f"Tyndale Open Study Notes/{name}.xml")
        count[name] = len(found)
        for i in found:
            text = "".join(i.find("body").itertext())
            if name.startswith("BookIntro"):
                front.setdefault(i.findtext("refs").split(".")[0], []).append((i.get("name"), text))
            elif squeeze(got.pop(i.get("name"), "")) != squeeze(text):
                problems.append(f"{name} {i.get('name')} differs")
    for pair in front.values():
        if squeeze(got.pop(pair[0][0], "")) != squeeze("".join(t for _, t in pair)):
            problems.append(f"introduction {pair[0][0]} differs")
    if got:
        problems.append(f"entries not in the source: {list(got)[:3]}")
    print("  notes:", ", ".join(f"{v} {k}" for k, v in count.items()))


def main():
    problems = []
    check_dictionary(problems)
    check_notes(problems)
    for p in problems[:20]:
        print(" ", p)
    print(f"{len(problems)} differences")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
