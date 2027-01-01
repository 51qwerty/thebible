"""The CCEL books and sermon collections of scripts/ccel_books.py against their raw files, paragraph by paragraph.

    python3 scripts/verify/ccel_library.py [id ...]

Reads the raw XML with its own reader (scripts/verify/ccel.py's), not the importer's. For a book, every paragraph and
footnote outside the divisions left out must stand in content/, and nothing else may. Sermon collections leave out
front matter, so the check is that everything in content/ is in the file and that only the left-out divisions are missing.
"""
import base64
import collections
import gzip
import hashlib
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# scripts/verify/ccel.py and scripts/ccel.py share a name: the importers must find scripts/, the reader is loaded by path
sys.path = [p for p in sys.path if Path(p or ".").resolve() != ROOT / "scripts" / "verify"]
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location("verify_ccel", ROOT / "scripts" / "verify" / "ccel.py")
verify_ccel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify_ccel)

# a reference the importer marked: the words printed are what is compared
LINKED = re.compile(r"\{(?:[1-3])?[A-Za-z]+\.\d+(?:\.\d+(?:-\d+)?)?\|([^{}]*)\}")
# a book with pictures and raised letters (ccel_books "pictures"): its marks, taken off before the words are compared
PICTURE = re.compile(r"\{img\|data:image/png;base64,([A-Za-z0-9+/]+=*)\}")
RAISED = re.compile(r"\{([\^_])\|([^{}]*)\}")
SPACES = re.compile("\u2003|&emsp;|&#8195;|&#x2003;")


def cut(text, titles):
    """The raw ThML without the divisions whose title matches `titles`, nested ones included."""
    kept, pos, depth, level = [], 0, 0, None
    for m in re.finditer(r"<(/?)(div[1-6])\b([^>]*?)(/?)>", text):
        if m.group(4):
            continue
        title = re.search(r'\btitle="([^"]*)"', m.group(3))
        if level is None:
            if not m.group(1) and title and titles.match(" ".join(__import__("html").unescape(title.group(1)).split()).rstrip(".")):
                kept.append(text[pos:m.start()])
                level, depth = m.group(2), 1
        elif m.group(2) == level:
            depth += -1 if m.group(1) else 1
            if not depth:
                level, pos = None, m.end()
    kept.append(text[pos:])
    return "".join(kept)


# an empty footnote inside another one would end the outer one early for the reader below
EMPTY_NOTE = re.compile(r"<note\b[^>]*>\s*(?:<p\b[^>]*/>\s*)*</note>")


def key(s):
    """A paragraph as letters and digits and punctuation only: italics marks, bullets and line breaks do not count."""
    return "".join(s.replace("\u2022", "").replace("\u2217", "*").split())


def unmark(text):
    return RAISED.sub(r"\2", PICTURE.sub("", text))


def check_marks(spec, texts, xml):
    """Every picture, raised and lowered letter of the kept divisions is in the pages, and no other. Footnotes stand after
    their paragraph, so the order differs and the counts of each picture and each raised word are compared."""
    folder = ROOT / "sources" / "ccel" / (spec["work"].replace("/", "--") + "-pictures")
    # two files can hold the same picture: compare what is drawn, not the file's name
    want = collections.Counter((folder / src.rsplit("/", 1)[-1]).read_bytes() for src in re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', xml))
    got = collections.Counter(base64.b64decode(m) for t in texts for m in PICTURE.findall(t))
    plain = lambda t: "".join(html.unescape(re.sub(r"<[^>]+>", "", t)).split()).replace("*", "").replace("\u2217", "")  # noqa: E731
    errs = [] if want == got else [f"pictures: {sum(want.values())} in the file, {sum(got.values())} in the pages"]
    counts = [f"{sum(want.values())} pictures"]
    for tag, mark in (("sup", "^"), ("sub", "_")):
        a = collections.Counter(plain(x) for x in re.findall(rf"<{tag}\b[^>]*(?<!/)>(.*?)</{tag}>", xml, re.S))
        b = collections.Counter(plain(x) for t in texts for m, x in RAISED.findall(PICTURE.sub("", t)) if m == mark)
        a.pop("", None)
        b.pop("", None)
        counts.append(f"{sum(a.values())} {tag}")
        if a != b:
            errs.append(f"{tag}: differ, only in the file {list((a - b).items())[:8]}, only in the pages {list((b - a).items())[:8]}")
    print(f"  marks: {', '.join(counts)}")
    return errs


def check(spec_id, spec, kind):
    import ccel_books
    errs, raws, notes, pins, xml = [], [], [], [], ""
    titles = ccel_books.OWN.pattern + (f"|{spec['skip']}" if spec.get("skip") else "")
    for work in spec.get("works") or [spec["work"]]:
        slug = work.replace("/", "--")
        pin = json.loads((ROOT / "config" / "ccel" / f"{slug}.json").read_text(encoding="utf-8"))
        data = gzip.decompress((ROOT / "sources" / "ccel" / f"{slug}.xml.gz").read_bytes())
        if hashlib.sha256(data).hexdigest() != pin["sha256"]:
            errs.append(f"{work}: raw file differs from the pinned SHA-256")
        kept = cut(SPACES.sub(" ", EMPTY_NOTE.sub("", data.decode("utf-8"))), re.compile(titles, re.I))
        xml += kept[kept.find("<ThML.body"):]
        r, n = verify_ccel.raw_paragraphs(kept)
        raws += r
        notes += n
        pins.append(pin)
    d = ROOT / "content" / ("guide" if kind == "book" else "sermon") / spec_id
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    url = pins[0]["work_url"] if len(pins) == 1 else pins[0]["work_url"].rsplit("/", 1)[0]
    if meta.get("source_url") != url or url.replace("https://", "") not in meta.get("attribution", "") \
            or (len(pins) > 1 and [v["url"] for v in meta.get("volumes", [])] != [p["work_url"] for p in pins]):
        errs.append("meta.json lacks the credit and link to CCEL")
    texts = []
    if kind == "book":
        for page in json.loads((d / "guide.json").read_text(encoding="utf-8"))["pages"]:
            for what, value in page["blocks"]:
                texts += [LINKED.sub(r"\1", c) for row in value for c in row] if what == "table" else [LINKED.sub(r"\1", value)]
    else:
        for f in sorted(d.glob("vol-*.json")):
            for s in json.loads(f.read_text(encoding="utf-8"))["sermons"]:
                texts += [b[-1].replace("*", "") for b in s["blocks"]]
    if spec.get("pictures"):
        errs += check_marks(spec, texts, xml)
        texts = [unmark(t) for t in texts]
    got = collections.Counter(key(p) for t in texts for p in re.split("\n\n|\u2003", t) if key(p))
    want = collections.Counter(key(p.replace("*", "")) for p in raws if key(p))
    whole, raw_whole = "".join(key(t) for t in texts), "".join(want.elements())
    # a paragraph the two readers cut differently is still there, whole, in the other side's running text
    missing = [p for p in want - got if p not in whole]
    in_notes = "".join(key(n.replace("*", "")) for n in notes)  # the later paragraphs of a footnote of several
    extra = [p for p in got - want if p not in raw_whole and p not in in_notes and not re.fullmatch(r"\[[^\]]{0,6}\].*", p)]
    lost = [n for n in notes if key(n.replace("*", "")) not in whole]
    print(f"{spec_id}: raw {sum(want.values())} paragraphs, {len(notes)} footnotes; missing {len(missing)}, "
          f"not in the raw file {len(extra)}, footnotes missing {len(lost)}")
    errs += [f"missing: {p[:100]!r}" for p in missing[:8]] + [f"not in raw: {p[:100]!r}" for p in extra[:8]]
    errs += [f"footnote missing: {p[:100]!r}" for p in lost[:5]]
    for e in errs:
        print("  FAIL", e)
    return not errs


def main(ids=None):
    import ccel_books
    all_ = {**{k: (v, "book") for k, v in ccel_books.BOOKS.items()}, **{k: (v, "sermon") for k, v in ccel_books.SERMONS.items()}}
    ok = all([check(i, *all_[i]) for i in ids or all_])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
