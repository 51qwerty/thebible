#!/usr/bin/env python3
"""Larger sermon collections from Project Gutenberg -> content/sermon/<id>/. Standard library only.

    python3 scripts/gutenberg_collections.py fetch      keep each book's HTML, unmodified, under sources/gutenberg-sermons/
    python3 scripts/gutenberg_collections.py convert    sources/ -> content/sermon/<id>/
    python3 scripts/verify/gutenberg_collections.py     compare the content with the raw files, with a separate reader

It reads the files as scripts/gutenberg_sermons.py does (same reader, same rules for emphasis), and adds what these books
need: a work may be several books or several parts of one book; footnotes printed at the back of a book are given after
the paragraph that carries them, marked [n] where the file has its own superscript or bracketed number; Gutenberg
transcribers' notes, their marks and the print's page numbers are left out. An entry runs from its heading to the next
heading named in config/gutenberg-collections.json. Title pages, contents, indexes and advertisements are left out.
Nothing is reworded, respelled or corrected.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccel_sermons import titled  # noqa: E402
from gutenberg_sermons import AGENT, Node, Tree, blocks_of, inline, passage, plain, url  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "gutenberg-sermons"
OUT = ROOT / "content" / "sermon"
CONFIG = ROOT / "config" / "gutenberg-collections.json"
MARKS = "\u2666\u2660\u2665\u2663\u2b58"  # the transcribers' own marks
DROPPED = ("tnote", "tn_blk", "tei-pb")  # transcribers' notes; page numbers


def elements(node):
    return [k for k in node.kids if isinstance(k, Node)]


def every(node):
    for k in elements(node):
        yield k
        yield from every(k)


def shown(node):
    return "".join(k if isinstance(k, str) else shown(k) for k in node.kids)


def paragraphs(node):
    """A footnote's paragraphs, as text."""
    return [b[2] for b in blocks_of(node, {})]


def prepare(root):
    """Take out what the transcriber added, and set the back-of-book footnotes aside: {id: [paragraph, ...]}."""
    notes = {}

    def walk(node):
        kept = []
        for k in node.kids:
            if isinstance(k, str):
                kept.append(k)
                continue
            if k.has(*DROPPED) or (k.tag == "a" and shown(k).strip() and all(c in MARKS for c in shown(k).strip())):
                continue
            if k.tag == "dl" and k.has("tei-list-footnotes"):  # numbered <dt>, each followed by its <dd>
                name = None
                for c in elements(k):
                    if c.tag == "dt":
                        a = next(x for x in every(c) if x.a.get("id", "").startswith("note_"))
                        name = "fn_" + a.a["id"][5:]
                    elif c.tag == "dd":
                        notes[name] = paragraphs(c)
                        notes[name][0] = f"[{name[3:]}] {notes[name][0]}"
                continue
            if k.tag == "table" and any(x.a.get("id", "").startswith("fn_") for x in every(k) if x.tag == "tr"):
                name = None
                for row in (x for x in every(k) if x.tag == "tr"):
                    text = [p for c in elements(row) if not c.has("ft_nmbr") for p in paragraphs(c)]
                    if row.a.get("id", "").startswith("fn_"):
                        name = row.a["id"]
                        notes[name] = text
                        notes[name][0] = f"[{name[3:]}] {notes[name][0]}"
                    elif text and name:
                        notes[name].extend(text)
                continue
            walk(k)
            kept.append(k)
        node.kids = kept

    walk(root)
    for table in (x for x in every(root) if x.tag == "table"):  # columns of running text, not figures
        cells = [x for x in every(table) if x.tag == "td"]
        if any(sum(k.tag == "p" for k in elements(c)) > 1 for c in cells):
            for x in every(table):
                if x.tag in ("tr", "td"):
                    x.tag = "div"  # each paragraph stays a paragraph, left column then right, row by row
    for row in every(root):  # a ledger row: the totals beside a column of sums stand on its last line, as they are shown
        cells = elements(row) if row.tag == "tr" else []
        tall = [c for c in cells if any(k.tag == "br" for k in elements(c))]
        if len(tall) == 1:
            lines = sum(k.tag == "br" for k in elements(tall[0]))
            for c in cells:
                if c is not tall[0] and shown(c).strip():
                    c.kids = [Node("br") for _ in range(lines)] + c.kids
    for p in every(root):
        first = next(iter(elements(p)), None)
        if first is None:
            continue
        if p.tag == "p" and first.a.get("id", "").startswith("footnote") and len(elements(p)) > 1:
            back = elements(p)[1]
            if back.a.get("href", "").startswith("#citation"):  # a footnote whose paragraph has no class saying so
                back.a["class"] = "footnote"
    for a in every(root):
        m = re.fullmatch(r"#(?:note_|fn_)(\d+)", a.a.get("href", "")) if a.tag == "a" else None
        if m and f"fn_{m[1]}" in notes:  # a superscript number: written [n], so that it is not read as part of the word
            a.kids, a.a = [f"[{m[1]}]"], {"href": f"#fn_{m[1]}"}
    return notes


def read(data):
    tree = Tree()
    tree.feed(data.decode("utf-8-sig"))
    back = prepare(tree.root)
    aside = {}
    blocks = blocks_of(tree.root, aside)
    return blocks, {**{k: [v] for k, v in aside.items()}, **back}


def title_of(part, head, body):
    """(title, body without the lines the title was taken from, the blocks it was taken from)."""
    name = plain(head[2])
    used = [head]
    how = part.get("title", "head")
    if how == "letter":
        name = "Letter " + re.sub(r"^LETTER\s+|\.$", "", name)
    else:
        if "strip" in part:
            name = re.sub(part["strip"], "", name)
        number = re.fullmatch(part.get("number", r"(?!)"), name.rstrip("."))
        if how == "next" or (how == "sub" and number and body and body[0][0] == "h"):
            used.append(body[0])
            name, body = plain(body[0][2]), body[1:]
    name = name.strip().rstrip(".,;")
    if name == name.upper():
        name = re.sub(r"\b[IVXL][ivxl]+\b", lambda m: m[0].upper(), titled(name))  # "Part Ii" -> "Part II"
    return name, body, used


def entries(part, blocks, notes):
    """The entries of one part of a book."""
    begin = 0
    for pattern in part.get("after", []):
        begin = next(i for i in range(begin, len(blocks))
                     if blocks[i][0] == "h" and re.search(pattern, plain(blocks[i][2]))) + 1
    starts, cuts = [], []
    for i in range(begin, len(blocks)):
        kind, level, text, _ = blocks[i]
        line = plain(text)
        if starts and "end" in part and re.search(part["end"], line):
            cuts.append(i)
            break
        if kind != "h":
            continue
        if starts and "stop" in part and re.search(part["stop"], line):
            cuts.append(i)
            break
        if level in part["levels"] and re.search(part["start"], line):
            if not (starts and i == starts[-1] + 1 and part.get("title") == "sub"):
                starts.append(i)
        elif starts and "cut" in part and re.search(part["cut"], line):
            cuts.append(i)
    if not starts:
        raise ValueError(f"{part['series']}: no heading found")
    bounds = sorted(set(starts + cuts + ([] if cuts else [len(blocks)])))
    out = []
    for a in starts:
        z = next((b for b in bounds if b > a), len(blocks))
        title, body, used = title_of(part, blocks[a], blocks[a + 1:z])
        body = [b for b in body if not ("skip" in part and re.search(part["skip"], plain(b[2])))]
        ref, osis = passage(body) if part.get("ref", True) else ("", [])
        text = [["p", p] for b in used for n in b[3] if n in notes for p in notes[n]]
        for kind, level, line, marks in body:
            text.append(["h", level, line] if kind == "h" else [kind, line])
            text.extend(["p", p] for n in marks if n in notes for p in notes[n])
        if text:
            out.append({"title": title, "ref": ref, "osis": osis, "quote": None, "blocks": text})
    return out


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def raw(n, cfg):
    data = (RAW / f"pg{n}-images.html").read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != cfg["files"][str(n)]:
        raise ValueError(f"pg{n}: the file under sources/ is not the pinned one ({got})")
    return data


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for n, pinned in load_config()["files"].items():
        path = RAW / f"pg{n}-images.html"
        if not path.exists():
            with urllib.request.urlopen(urllib.request.Request(url(n), headers={"User-Agent": AGENT}), timeout=90) as r:
                path.write_bytes(r.read())
            time.sleep(2)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if pinned not in (None, got):
            raise SystemExit(f"pg{n}: the download differs from the pinned file")
        print(n, got)


def meta_of(sid, work):
    books = list(dict.fromkeys(p["ebook"] for p in work["parts"]))
    page = f"https://www.gutenberg.org/ebooks/{books[0]}"
    return {"id": sid, "type": "sermon", "lang": "en", **{k: work[k] for k in ("name", "short", "order", "description", "category")},
            "license": "Public domain",
            "attribution": f"{work['author']}, {work['title']} ({work['year']}). Text from Project Gutenberg eBook "
                           f"{', '.join(f'#{n}' for n in books)}. Public domain: {work['why_pd']}.",
            "via": "Project Gutenberg", "via_url": page, "source": "Project Gutenberg", "source_url": page,
            "managed": "gutenberg"}


def convert():
    cfg = load_config()
    cache = {}
    for sid, work in cfg["works"].items():
        d = OUT / sid
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("vol-*.json"):
            old.unlink()
        count = indexed = 0
        for vol, part in enumerate(work["parts"], 1):
            n = part["ebook"]
            if n not in cache:
                cache[n] = read(raw(n, cfg))
            sermons = entries(part, *cache[n])
            for s in sermons:
                count += 1
                indexed += bool(s["osis"])
                s.update(id=str(count), n=str(count), vol=vol)
            obj = {"vol": vol, "series": part["series"], "year": None, "sermons": sermons}
            (d / f"vol-{vol:02d}.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        (d / "meta.json").write_text(json.dumps(meta_of(sid, work), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  {sid}: {count} entries, {indexed} indexed by passage, per volume "
              f"{[len(json.loads(p.read_text(encoding='utf-8'))['sermons']) for p in sorted(d.glob('vol-*.json'))]}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("fetch", "convert"))
    {"fetch": fetch, "convert": convert}[p.parse_args().command]()
