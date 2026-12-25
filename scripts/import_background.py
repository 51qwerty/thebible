#!/usr/bin/env python3
"""Background texts that are not Scripture (Josephus, the Apostolic Fathers) -> content/background/. Standard library only.

    python3 scripts/import_background.py fetch      keep the raw TEI files, unmodified, under sources/background/
    python3 scripts/import_background.py convert    sources/ -> content/background/<id>/
    python3 scripts/verify/background.py            compare content/ with sources/ again, from the raw files

Sources (see docs/SOURCES.md): PerseusDL/canonical-greekLit and OpenGreekAndLatin/First1KGreek at the pinned commits
below. Every file used says in its own header that it is CC BY-SA 4.0.

What convert does: the <body> of each TEI file becomes a tree of JSON nodes holding every piece of text in order,
notes included. Page breaks <pb/> (the printed edition's) are dropped, runs of white space become one space, and
elements that only classify words (placeName, date, num ...) are not kept as elements; their words are. Nothing is
reworded or corrected. An element this script does not know stops it.

A node is a string or a list:
  ["s", subtype, n, kids]  chapter or section     ["m", "c"|"v", n]   Whiston's chapter or section starts here
  ["h", kids]  heading     ["p", kids]            ["note", kind, kids]   kind: "marginal", "footnote" or ""
  ["q", open, close, kids] quotation: whether to print an opening and a closing mark (a quotation that continues
                           over paragraphs is marked rend="merge" in the source)
  ["del", kids]  words the editor marks as not original        ["i", kids]  italic
  ["gap", text]  ["br"]  ["list", kids]  ["item", kids]  ["l", kids]  ["block", kids]
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "background"
OUT = ROOT / "content" / "background"
TEI = "{http://www.tei-c.org/ns/1.0}"
REPOS = {
    "canonical-greekLit": ("PerseusDL/canonical-greekLit", "a0ba24d352ce6fdd1c356ae1e6fdce3bf31221d0"),
    "First1KGreek": ("OpenGreekAndLatin/First1KGreek", "7e515cb79f2a3cab7ee9789c27ba7bd08ebb7888"),
}
P, F = "canonical-greekLit", "First1KGreek"
NOT_SCRIPTURE = "Background text. Not part of the Bible."


def work(wid, title, tlg, en, grc, warning=None):
    return {"id": wid, "title": title, "tlg": tlg, "files": {"en": (P, en), "grc": grc}, **({"warning": warning} if warning else {})}


def father(wid, title, tlg, grc=None):
    return work(wid, title, tlg, "perseus-eng1", grc or (F, "1st1K-grc1"))


def josephus(wid, title, tlg, warning=None):
    return work(wid, title, tlg, "perseus-eng2", (P, "perseus-grc2"), warning)


ITEMS = {
    "josephus": {
        "name": "Josephus: Works", "short": "Josephus", "order": 1,
        "description": "Flavius Josephus, first century: Antiquities, Jewish War, Life, Against Apion. Not part of the Bible.",
        "attribution": ("Flavius Josephus. English: William Whiston's translation (printing of 1856). Greek: edition of Benedikt Niese "
                        "(1885-1895). Digital text: Perseus Digital Library (https://www.perseus.tufts.edu/), CC BY-SA 4.0."),
        "works": [
            josephus("antiquities", "Antiquities of the Jews", "tlg0526.tlg001",
                     "The Greek editor, Niese, brackets the passage about Jesus (book 18, sections 63-64) as not original."),
            josephus("war", "The Wars of the Jews", "tlg0526.tlg004"),
            josephus("life", "The Life of Flavius Josephus", "tlg0526.tlg002"),
            josephus("apion", "Against Apion", "tlg0526.tlg003"),
        ],
    },
    "philo": {
        "name": "Philo: Embassy to Gaius", "short": "Philo", "order": 3, "repo": F,
        "description": "Philo of Alexandria, a Jewish writer of the first century, on his embassy to the emperor Caligula. Not part of the Bible.",
        "attribution": ("Philo of Alexandria. English: Charles Duke Yonge's translation (1855). Digital text: Open Greek and Latin, "
                        "First1KGreek (https://github.com/OpenGreekAndLatin/First1KGreek), CC BY-SA 4.0."),
        "works": [
            {"id": "embassy", "title": "On the Embassy to Gaius", "tlg": "tlg0018.tlg031", "files": {"en": (F, "1st1K-eng1")}},
        ],
    },
    "apostolic-fathers": {
        "name": "Apostolic Fathers", "short": "Fathers", "order": 2,
        "description": "Early Christian writings after the New Testament, in Kirsopp Lake's edition. Not part of the Bible.",
        "attribution": ("Greek text and English translation: Kirsopp Lake, The Apostolic Fathers (Loeb Classical Library, 1912-1917). "
                        "Digital text: Perseus Digital Library (https://www.perseus.tufts.edu/) and Open Greek and Latin, CC BY-SA 4.0."),
        "works": [
            father("1-clement", "1 Clement", "tlg1271.tlg001"),
            father("2-clement", "2 Clement", "tlg1271.tlg002"),
            father("ignatius", "Letters of Ignatius", "tlg1443.tlg001"),
            father("polycarp", "Polycarp to the Philippians", "tlg1622.tlg001"),
            father("martyrdom-polycarp", "Martyrdom of Polycarp", "tlg1484.tlg001"),
            father("didache", "Didache", "tlg1311.tlg001"),
            father("barnabas", "Epistle of Barnabas", "tlg1216.tlg001", (P, "perseus-grc2")),
            father("hermas", "Shepherd of Hermas", "tlg1419.tlg001"),
            father("diognetus", "Epistle to Diognetus", "tlg0646.tlg004"),
        ],
    },
}


def rel_path(tlg, edition):
    group, wk = tlg.split(".")
    return f"data/{group}/{wk}/{tlg}.{edition}.xml"


def wanted():
    """[(repo key, path in the repository)] of every raw file kept."""
    out = [(k, f) for k in REPOS for f in ("README.md", "license.md")]
    out += [(repo, rel_path(w["tlg"], ed)) for it in ITEMS.values() for w in it["works"] for repo, ed in w["files"].values()]
    return sorted(set(out))


def sums():
    return "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(RAW).as_posix()}\n"
                   for p in sorted(RAW.rglob("*")) if p.is_file() and p.name not in ("SHA256SUMS", "SOURCE.txt"))


def fetch():
    if RAW.exists():
        shutil.rmtree(RAW)
    for key, path in wanted():
        repo, commit = REPOS[key]
        dst = RAW / key / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{commit}/{path}", timeout=120) as r:
            dst.write_bytes(r.read())
    (RAW / "SOURCE.txt").write_text(
        "Background texts. Files are byte for byte as in the upstream repositories, at these commits:\n"
        + "".join(f"  {k}: https://github.com/{r} {c}\n" for k, (r, c) in REPOS.items())
        + "Licence: CC BY-SA 4.0, stated in the header of each XML file and in license.md. SHA256SUMS lists every file.\n",
        encoding="utf-8")
    (RAW / "SHA256SUMS").write_text(sums(), encoding="utf-8")
    print(f"kept {len(wanted())} files in {RAW.relative_to(ROOT)}")


# ---- convert --------------------------------------------------------------------------------------------------
TRANSPARENT = {"placeName", "cit", "date", "name", "num", "label", "bibl", "term", "gloss", "soCalled", "said", "sic"}
ITALIC_Q = {"emph", "foreign", "title"}
PLAIN = {"p": "p", "head": "h", "del": "del", "foreign": "i", "emph": "i", "title": "i", "hi": "i", "mentioned": "i",
         "list": "list", "item": "item", "l": "l", "quote": "block"}


def tag_of(e):
    return e.tag.replace(TEI, "")


def is_quote(e):
    return tag_of(e) == "q" and e.get("type") not in ITALIC_Q


def quote_marks(body):
    """{q element: (print an opening mark, print a closing mark)}. A quotation marked "merge" carries on the one before."""
    seqs = {}

    def walk(e, depth, note):
        if is_quote(e):
            seqs.setdefault((depth, note), []).append(e)
            depth += 1
        for c in e:
            walk(c, depth, c if tag_of(c) == "note" else note)

    walk(body, 0, None)
    merged = lambda e: "merge" in (e.get("rend") or "")  # noqa: E731
    return {e: (int(not merged(e)), int(not (i + 1 < len(seq) and merged(seq[i + 1]))))
            for seq in seqs.values() for i, e in enumerate(seq)}


def tidy(kids):
    """White space runs become one space and neighbouring strings are joined."""
    out = []
    for k in kids:
        if isinstance(k, str) and out and isinstance(out[-1], str):
            out[-1] += k
        elif k != "":
            out.append(k)
    return [re.sub(r"[ \t\r\n]+", " ", k) if isinstance(k, str) else k for k in out]


def convert_kids(e, marks):
    out = [e.text or ""]
    for c in e:
        out += convert_element(c, marks)
        out.append(c.tail or "")
    return tidy(out)


def convert_element(e, marks):
    """The nodes an element becomes (none, one, or its own children where it is transparent)."""
    tag = tag_of(e)
    if tag == "pb":
        return []
    if tag == "lb":
        return [["br"]]
    if tag == "gap":
        return [["gap", e.get("rend") or "…"]]
    if tag == "milestone":
        unit = {"Whiston_chapter": "c", "Whiston_section": "v", "chapter": "c"}[e.get("unit")]
        return [["m", unit, e.get("n")]]
    kids = convert_kids(e, marks)
    if tag == "div" and e.get("type") == "textpart":
        return [["s", e.get("subtype"), e.get("n"), kids]]
    if tag == "note":
        return [["note", e.get("type") or "", kids]]
    if is_quote(e):
        return [["q", *marks[e], kids]]
    if tag == "q":
        return [["i", kids]]
    if tag in PLAIN:
        return [[PLAIN[tag], kids]]
    if tag in TRANSPARENT:
        return kids
    raise ValueError(f"unknown element <{tag}>")


def plain(nodes):
    """The words of some nodes, without notes."""
    out = []
    for n in nodes:
        if isinstance(n, str):
            out.append(n)
        elif n[0] == "br":
            out.append(" ")
        elif n[0] not in ("note", "m", "gap") and isinstance(n[-1], list):
            out.append(plain(n[-1]))
    return "".join(out)


def header_field(root, path):
    e = root.find(path.replace("/", f"/{TEI}"))
    return " ".join("".join(e.itertext()).split()) if e is not None else ""


def parse(path):
    """One TEI file -> (front nodes, [(book number, heading, nodes)])."""
    root = ET.parse(path).getroot()
    licence = root.find(f".//{TEI}teiHeader//{TEI}licence")
    if licence is None or "creativecommons.org/licenses/by-sa/4.0" not in (licence.get("target") or ""):
        raise ValueError(f"{path}: the header does not say CC BY-SA 4.0")
    body = root.find(f"{TEI}text/{TEI}body")
    top = [e for e in body if tag_of(e) != "pb"]  # a page break can stand before the edition
    if len(top) != 1 or top[0].get("type") not in ("edition", "translation"):
        raise ValueError(f"{path}: unexpected body")
    div, marks = top[0], quote_marks(body)
    if "".join([body.text or "", *(e.tail or "" for e in body)]).strip():
        raise ValueError(f"{path}: text outside the edition")
    front, books = [div.text or ""], []
    for c in div:
        if tag_of(c) == "div" and c.get("subtype") in ("book", "epistle"):
            nodes = convert_kids(c, marks)
            head = next((plain(n[1]) for n in nodes if isinstance(n, list) and n[0] == "h"), "")
            books.append((c.get("n"), " ".join(head.split()), nodes))
            tail = c.tail or ""
            if tail.strip():
                raise ValueError(f"{path}: text between books")
        else:
            front += convert_element(c, marks)
            front.append(c.tail or "")
    front = tidy(front)
    if not books:
        return [], [("", "", front)]
    return [n for n in front if not (isinstance(n, str) and not n.strip())], books


def edition(root):
    mono = root.find(f".//{TEI}sourceDesc")
    return " ".join("".join(t for t in mono.itertext()).split())


def book_label(wid, n, head):
    if not n:
        return ""
    if wid in ("antiquities", "war", "apion"):
        return f"Book {n}"
    return head.rstrip(". ") or f"Book {n}"


def convert():
    if not (RAW / "SHA256SUMS").exists() or (RAW / "SHA256SUMS").read_text(encoding="utf-8") != sums():
        sys.exit("sources/background is missing or differs from its SHA256SUMS: run fetch")
    for iid, item in ITEMS.items():
        folder = OUT / iid
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        works = []
        for w in item["works"]:
            labels = {}  # the English headings name the books in both languages
            for lang, (repo, ed) in w["files"].items():
                path = RAW / repo / rel_path(w["tlg"], ed)
                front, books = parse(path)
                if lang == "en":
                    labels = {n: book_label(w["id"], n, head) for n, head, _ in books}
                repo_name, commit = REPOS[repo]
                data = {"work": w["id"], "lang": lang, "edition": edition(ET.parse(path).getroot()),
                        "source_url": f"https://github.com/{repo_name}/blob/{commit}/{rel_path(w['tlg'], ed)}",
                        "front": front, "books": [{"n": n, "label": labels.get(n) or book_label(w["id"], n, head), "nodes": nodes}
                                                  for n, head, nodes in books]}
                (folder / f"{w['id']}.{lang}.json").write_text(
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
            works.append({"id": w["id"], "title": w["title"], "langs": list(w["files"]), **({"warning": w["warning"]} if w.get("warning") else {})})
        meta = {"id": iid, "type": "background", "name": item["name"], "short": item["short"], "lang": "en",
                "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/", "share_alike": True,
                "order": item["order"], "description": item["description"], "attribution": item["attribution"],
                "source": "Perseus Digital Library and Open Greek and Latin (GitHub), CC BY-SA 4.0",
                "source_url": f"https://github.com/{REPOS[item.get('repo', P)][0]}", "repo_url": f"https://github.com/{REPOS[item.get('repo', P)][0]}",
                "commit": REPOS[item.get("repo", P)][1], "caveat": NOT_SCRIPTURE, "managed": "background", "works": works}
        (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"  {iid}: {len(works)} works")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "convert"))
    fetch() if ap.parse_args().cmd == "fetch" else convert()
