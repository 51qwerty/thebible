"""What joins one part of the site to another, worked out by the build from content it already holds. Nothing is written
here: every title, heading, date and reference is a source's own.

    cited/<Book>.json.gz  {"p": [[item, where, title, kind]], "v": {"c.v": [index into p]}}: the confessions and catechisms
                          (kind 0), theology (1) and church fathers (2) that cite a verse. `where` is a page id, or
                          [work, book, division title] in the Background panel.
    sigla.json            {siglum: [name, year, last year or null, source]} from the timeline's manuscript line
    manuscripts/<Book>.json.gz  {"v": {"c.v": [items]}, "c": {"c": [items]}}: the manuscripts that have a verse
                          transcribed, or pages of a chapter pictured
    headings.json.gz      [[heading, "Book.c.v"]]: the Berean Standard Bible's section headings
"""
import collections
import gzip
import hashlib
import json
import re

from canon import NAMES

CONFESSIONS = ("creeds", "ccel-heidelberg", "ccel-dort", "ccel-luther-small", "ccel-luther-large", "ccel-spurgeon-catechism", "ccel-larger")
FATHERS = ("ccel-anf", "ccel-npnf1", "ccel-npnf2", "ccel-demonstration")
LINK = re.compile(r"\{((?:[1-3])?[A-Za-z]+\.\d+\.\d+(?:-\d+)?)\|")
LONGEST = 30  # a longer range is a passage, not a citation of each of its verses
# A raw file of the Münster list (sources/manuscripts) gives the Gregory-Aland number of a manuscript the site pictures.
NUMBERED = {"sinaiticus": "m-codex-sinaiticus", "bezae": "m-codex-bezae", "lambda": "m-codex-tischendorfianus-iii", "laud": "m-codex-laudianus"}


def verses(ref):
    """('Rom', [(3, 28), ...]) for "Rom.3.28" or "Rom.3.21-Rom.3.28" or "Rom.3.21-28"."""
    a, _, z = ref.partition("-")
    b, *n = a.split(".")
    if len(n) < 2:
        return b, []
    c, v = int(n[0]), int(n[1])
    end = z.split(".")
    last = v
    if z and end[-1].isdigit() and (len(end) == 1 or (end[0] == b and int(end[1]) == c)):
        last = int(end[-1])
    return b, [(c, x) for x in range(v, max(v, min(last, v + LONGEST - 1)) + 1)]


def page_refs(blocks):
    for kind, value in blocks:
        if kind in ("cite", "refs"):
            yield from (r for r in value if isinstance(r, str))
        else:
            yield from LINK.findall(json.dumps(value, ensure_ascii=False))


def father_refs(nodes, state):
    """(reference, the title of the division it stands in) for each marked reference, in order."""
    for n in nodes:
        if not isinstance(n, list) or not n:
            continue
        if isinstance(n[0], list):  # a node's children
            yield from father_refs(n, state)
            continue
        if n[0] == "t":
            state["title"] = n[1]
            continue
        if n[0] == "r":
            yield n[1], state["title"]
        yield from father_refs([x for x in n[1:] if isinstance(x, list)], state)


def cited(content, built):
    """{book: {"p": [...], "v": {...}}}."""
    places, found = [], collections.defaultdict(lambda: collections.defaultdict(dict))

    def add(refs, place):
        at = None
        for ref in refs:
            b, vs = verses(ref)
            if not vs:
                continue
            if at is None:
                at = len(places)
                places.append(place)
            for c, v in vs:
                found[b][f"{c}.{v}"][at] = None

    ids = {m["id"]: m for m, _ in built}
    guides = [(i, 0) for i in CONFESSIONS if i in ids]
    guides += sorted((i, 1) for i, m in ids.items() if m["type"] == "guide" and m.get("category") == "Theology")
    for gid, kind in guides:
        m = ids[gid]
        for page in json.loads((m["_dir"] / "guide.json").read_text(encoding="utf-8"))["pages"]:
            add(page_refs(page["blocks"]), [gid, page["id"], page["title"], kind])
    for fid in FATHERS:
        if fid not in ids:
            continue
        for w in ids[fid]["works"]:
            f = ids[fid]["_dir"] / f"{w['id']}.en.json.gz"
            if not f.exists():
                continue
            for i, book in enumerate(json.loads(gzip.decompress(f.read_bytes()))["books"]):
                pages = collections.defaultdict(list)
                for ref, title in father_refs(book["nodes"], {"title": ""}):
                    pages[title].append(ref)
                for title, refs in pages.items():
                    name = book["label"] if not title or title in book["label"] else f"{book['label']}: {title}"
                    add(refs, [fid, [w["id"], i, title], name, 2])
    out = {}
    for b, vs in found.items():
        used = sorted({i for hits in vs.values() for i in hits})
        number = {i: n for n, i in enumerate(used)}
        out[b] = {"p": [places[i] for i in used], "v": {k: [number[i] for i in hits] for k, hits in vs.items()}}
    return out


def sigla(content, raw):
    home = content / "timeline" / "history"
    if not (home / "events.json.gz").exists():
        return {}
    sources = json.loads((home / "meta.json").read_text(encoding="utf-8")).get("sources", {})
    events = {e["i"]: e for e in json.loads(gzip.decompress((home / "events.json.gz").read_bytes())) if e.get("k") == "manuscript"}
    out = {}

    def add(siglum, e):
        source = sources.get((e.get("a") or [[None]])[0][0], {}).get("name")
        out[siglum] = [e["t"], e["y"], e.get("e"), source]
    for e in events.values():
        m = re.fullmatch(r"Papyrus (P\d+(?:(?:, | and )P\d+)*)", e["t"])
        for p in re.findall(r"P\d+", m[1]) if m else []:
            add(p, e)
    for name, event in NUMBERED.items():
        f = raw / "manuscripts" / f"{name}-ntvmr.xml"
        number = re.search(r'gaNum="(\d+)"', f.read_text(encoding="utf-8")) if f.exists() else None
        if number and event in events:
            add(number[1], events[event])
    return out


def story_links(pages, english):
    """Open Bible Stories end each story with the passage it retells ("A Bible story from: Genesis 1-2"). The passage is
    read from the English edition and marked on the same story in this one, as {Gen.1|words printed}."""
    books = {v.lower(): k for k, v in NAMES.items()}
    books["psalm"] = "Ps"
    refs = {}
    for p in english:
        last = p["blocks"][-1] if p["blocks"] else ["", ""]
        m = last[0] == "p" and re.search(r":\s*((?:[1-3] )?[A-Za-z][A-Za-z ]*?)\s+(\d+)(?::(\d+))?", last[1])
        if m and m[1].lower() in books:
            refs[p["id"]] = f"{books[m[1].lower()]}.{m[2]}" + (f".{m[3]}" if m[3] else "")
    for p in pages:
        if p["id"] in refs and p["blocks"] and p["blocks"][-1][0] == "p":
            text = p["blocks"][-1][1]
            m = re.match(r"(.*?[:：]\s*)([^{}|]*?\d[^{}|]*?)([.。]?\*?)$", text)
            if m:
                p["blocks"][-1] = ["p", f"{m[1]}{{{refs[p['id']]}|{m[2]}}}{m[3]}"]


def manuscripts(built):
    """{book: {"v": {"c.v": [ids]}, "c": {"c": [ids]}}}."""
    found = collections.defaultdict(lambda: {"v": collections.defaultdict(list), "c": collections.defaultdict(list)})
    for m, _ in built:
        if m["type"] != "manuscript":
            continue
        for f in sorted((m["_dir"] / "readings").glob("*.json")):
            for at in json.loads(f.read_text(encoding="utf-8")):
                found[f.stem]["v"][at].append(m["id"])
        f = m["_dir"] / "images.json"
        if not f.exists():
            continue
        images = json.loads(f.read_text(encoding="utf-8"))
        pictured = set()
        for i in images if isinstance(images, list) else images.get("images", []):
            refs = i.get("ref") or []
            pictured.update(tuple(r.split(".")[:2]) for r in ([refs] if isinstance(refs, str) else refs) if "." in r)
        for b, c in sorted(pictured):
            found[b]["c"][c].append(m["id"])
    return found


def headings(out):
    rows = []
    for f in (out / "text" / "bsb").glob("*.extra.json*"):
        data = f.read_bytes()
        d = json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
        book = f.name.split(".")[0]
        rows += [[h, f"{book}.{at}"] for at, hs in d.get("h", {}).items() for h in hs]
    order = {b: i for i, b in enumerate(NAMES)}
    return sorted(rows, key=lambda r: (order.get(r[1].split(".")[0], 99), *map(int, r[1].split(".")[1:])))


def build(out, content, raw, built):
    """Writes data/connections/ and returns its ?v= hash."""
    h = hashlib.sha1()
    folder = out / "connections"

    def pack(path, obj):
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        h.update(data)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(data, 9, mtime=0))
    for b, data in sorted(cited(content, built).items()):
        pack(folder / "cited" / f"{b}.json.gz", data)
    for b, data in sorted(manuscripts(built).items()):
        pack(folder / "manuscripts" / f"{b}.json.gz", data)
    pack(folder / "sigla.json.gz", sigla(content, raw))
    pack(folder / "headings.json.gz", headings(out))
    return h.hexdigest()[:8]
