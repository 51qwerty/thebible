#!/usr/bin/env python3
"""Spurgeon's sermons (New Park Street Pulpit and Metropolitan Tabernacle Pulpit) -> content/sermon/spurgeon/.
Standard library only.

    python3 scripts/import_spurgeon.py fetch [--from DIR]   keep the raw source, unmodified, under sources/spurgeon/
    python3 scripts/import_spurgeon.py convert              sources/ -> content/sermon/spurgeon/vol-NN.json
    python3 scripts/import_spurgeon.py verify               compare content/ with sources/ again, from the raw files
    python3 scripts/import_spurgeon.py all                  convert, then verify

Source: https://github.com/lyteword/chspurgeon-sermons, commit e119f87bf728b36b04aa738cd723c004ccce25da, CC0 1.0
(see docs/SOURCES.md). One markdown file per sermon (some hold two or three numbers), in volume-N/.

What convert does to the text, and nothing else (the full list is in docs/SOURCES.md as well):
  N1  the front matter (--- ... ---) and the "# Sermon N | Title" line are read into fields (id, number, title)
  N2  a block is the lines between blank lines. A block whose lines begin with ">" is a quotation ("q"): the ">" and
      one following space are removed and the lines kept, joined with "\\n". Where only the later lines of a block
      have the mark (a verse of poetry whose first line lacks it), it is removed from them too: it is never printed text
  N3  "##" or "###" begins a heading ("h", level, text); every other block is a paragraph ("p")
  N4  white space at the end of a line is removed (the markdown hard break, two spaces) and runs of blank lines count as one
  N5  the quotation at the head of the sermon is split into the text as printed ("quote") and its last line, the
      reference as printed ("ref"); the reference is also read into OSIS ("osis") by spurgeon_refs.py
Nothing is reworded, respelled, modernised or corrected. Inline markdown (*emphasis*, \\ escapes) is kept as the source
has it; the viewer shows it.
"""
import argparse
import hashlib
import io
import json
import random
import re
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spurgeon_refs import parse_reference  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "spurgeon"
OUT = ROOT / "content" / "sermon" / "spurgeon"
REPO, COMMIT = "lyteword/chspurgeon-sermons", "e119f87bf728b36b04aa738cd723c004ccce25da"
TARBALL = f"https://codeload.github.com/{REPO}/tar.gz/{COMMIT}"
SERIES = {"New Park Street Pulpit": range(1, 7), "Metropolitan Tabernacle Pulpit": range(7, 64)}


# ---- fetch ----------------------------------------------------------------------------------------------------
def sums(folder):
    return "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}\n"
                   for p in sorted(folder.rglob("*")) if p.is_file() and p.name not in ("SHA256SUMS", "SOURCE.txt"))


def inside(name):
    """Whether an archive name stays below the folder it is unpacked into."""
    return not Path(name).is_absolute() and ".." not in Path(name).parts


def fetch(src=None):
    """Copy every file of the repository (not .git) byte for byte; with --from, from a checkout at COMMIT."""
    if RAW.exists():
        shutil.rmtree(RAW)
    RAW.mkdir(parents=True)
    if src:
        for p in sorted(Path(src).rglob("*")):
            if p.is_file() and ".git" not in p.relative_to(src).parts:
                (RAW / p.relative_to(src)).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, RAW / p.relative_to(src))
    else:
        with urllib.request.urlopen(TARBALL, timeout=120) as r:
            data = r.read()
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for member in tar:
                name = member.name.split("/", 1)[1] if "/" in member.name else ""
                if member.isfile() and name and inside(name):
                    (RAW / name).parent.mkdir(parents=True, exist_ok=True)
                    (RAW / name).write_bytes(tar.extractfile(member).read())
    (RAW / "SOURCE.txt").write_text(
        f"Spurgeon sermons, markdown edition. Files are byte for byte as in the upstream repository.\n"
        f"Repository: https://github.com/{REPO}\nCommit: {COMMIT}\nArchive: {TARBALL}\n"
        "Licence: CC0 1.0 Universal (LICENSE in this folder). SHA256SUMS lists every other file.\n", encoding="utf-8")
    (RAW / "SHA256SUMS").write_text(sums(RAW), encoding="utf-8")
    print(f"kept {sum(1 for _ in RAW.rglob('*.md'))} markdown files in {RAW.relative_to(ROOT)}")


# ---- convert --------------------------------------------------------------------------------------------------
def sermon_files():
    def key(p):
        return (int(re.search(r"volume-(\d+)", p.parent.name).group(1)), p.name)
    return sorted((p for p in RAW.glob("volume-*/sermon[-_]*.md")), key=key)


def blocks_of(text):
    """Blocks of lines between blank lines, each line without trailing white space (N4)."""
    return [[l.rstrip() for l in b.split("\n")] for b in re.split(r"\n[ \t]*\n", text.strip("\n")) if b.strip()]


def front_matter(raw):
    m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
    if not m:
        raise ValueError("no front matter")
    return dict(re.findall(r'^(\w+):\s*"?(.*?)"?\s*$', m.group(1), re.M)), raw[m.end():]


# A verse line the file ran into the paragraph before it (sermon 3316), quotation mark and all: the mark is taken out.
RUN_ON = ("> The sinner is a sacred thing,", "The sinner is a sacred thing,")


def parse_file(path):
    raw = path.read_text(encoding="utf-8").replace(*RUN_ON)
    fm, body = front_matter(raw)
    bl = blocks_of(body)
    head = bl.pop(0)
    m = re.fullmatch(r"# Sermon (.+?) \| (.+)", head[0]) if len(head) == 1 else None
    if not m:
        raise ValueError(f"{path}: unexpected title line {head!r}")
    number, title = m.groups()
    sid = re.sub(r"^sermon[-_]", "", path.stem)
    out = []
    for lines in bl:
        if all(l.startswith(">") for l in lines):
            out.append(["q", "\n".join(re.sub(r"^> ?", "", l) for l in lines)])
        elif re.match(r"#{2,6} ", lines[0]) and len(lines) == 1:
            out.append(["h", len(lines[0]) - len(lines[0].lstrip("#")), lines[0].lstrip("#").strip()])
        else:
            out.append(["p", "\n".join(re.sub(r"^> ?", "", l) for l in lines)])
    rec = {"id": sid, "n": number, "title": title, "vol": int(path.parent.name.split("-")[1]), "src": path.relative_to(RAW).as_posix()}
    # N5: a quotation straight after the title line is the text of the sermon, its last line the reference
    quote = ref = None
    if out and out[0][0] == "q" and "\n" in out[0][1]:
        *text, ref = out.pop(0)[1].split("\n")
        quote = "\n".join(text)
    note = []
    if fm.get("title") and fm["title"].replace('\\"', '"').replace("\u2014", "|").split("|", 1)[-1].strip() != title:
        note.append("title in front matter differs")
    osis = parse_reference(ref) if ref else None
    rec.update({"quote": quote, "ref": ref, "osis": osis or [], "blocks": out})
    return rec, note


def volume_info(v):
    fm, _ = front_matter((RAW / f"volume-{v}" / "_index.md").read_text(encoding="utf-8"))
    series = next(s for s, r in SERIES.items() if v in r)
    return {"vol": v, "series": series, "year": fm.get("year", "")}


def convert():
    if not (RAW / "SHA256SUMS").exists():
        sys.exit("run fetch first")
    by_vol, problems, seen = {}, [], set()
    for p in sermon_files():
        try:
            rec, note = parse_file(p)
        except ValueError as e:
            problems.append(str(e))
            continue
        if rec["id"] in seen:
            problems.append(f"duplicate id {rec['id']}")
        seen.add(rec["id"])
        rec["note"] = note
        by_vol.setdefault(rec["vol"], []).append(rec)
    if OUT.exists():
        for f in OUT.glob("vol-*.json"):
            f.unlink()
    OUT.mkdir(parents=True, exist_ok=True)
    unindexed, total = [], 0
    for v, recs in sorted(by_vol.items()):
        recs.sort(key=lambda r: (int(re.match(r"\d+", r["id"]).group()), r["id"]))
        for r in recs:
            r["note"] and problems.append(f"{r['id']}: {'; '.join(r['note'])}")
            del r["note"]
            if not r["osis"]:
                unindexed.append({"id": r["id"], "n": r["n"], "title": r["title"], "vol": v, "ref": r["ref"],
                                  "why": "no reference line under the text" if not r["ref"] else "reference not read with confidence"})
        total += len(recs)
        (OUT / f"vol-{v:02d}.json").write_text(
            json.dumps({**volume_info(v), "sermons": recs}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "unindexed.json").write_text(json.dumps(unindexed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "conversion-notes.json").write_text(json.dumps(sorted(problems), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    label_meta()
    print(f"{total} sermons in {len(by_vol)} volumes; {len(unindexed)} not indexed by passage; {len(problems)} notes")


def label_meta():
    """The denomination shown under the preacher's name in the library; the rest of meta.json is left as it is."""
    path = OUT / "meta.json"
    if path.exists():
        meta = json.loads(path.read_text(encoding="utf-8"))
        meta["category"] = "Baptist"
        path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---- verify ---------------------------------------------------------------------------------------------------
def render(rec):
    """The sermon's body as markdown again, to be compared with the raw file (N2 to N5 undone)."""
    parts = []
    if rec["quote"] is not None:
        parts.append("\n".join("> " + l for l in (rec["quote"] + "\n" + rec["ref"]).split("\n")))
    for b in rec["blocks"]:
        if b[0] == "q":
            parts.append("\n".join("> " + l if l else ">" for l in b[1].split("\n")))
        elif b[0] == "h":
            parts.append("#" * b[1] + " " + b[2])
        else:
            parts.append(b[1])
    return "\n\n".join(parts)


def canonical(raw):
    """The raw file's body with only N1 and N4 applied, written independently of parse_file."""
    body = raw.replace(*RUN_ON).split("\n---\n", 1)[1]
    body = re.sub(r"^# Sermon .* \| .*\n", "", body.lstrip("\n"), count=1)
    lines = [l.rstrip() for l in body.split("\n")]
    text = "\n".join(lines).strip("\n")
    blocks = re.sub(r"\n{2,}", "\n\n", text).split("\n\n")
    # N2: in a block that does not begin with the quotation mark, a later line's mark is markup all the same
    return "\n\n".join(b if b.startswith(">") else b.replace("\n> ", "\n").replace("\n>", "\n") for b in blocks)  # "\n\n" + whitespace-only lines were stripped above


def words(s):
    return re.sub(r"(?m)^(>|#{1,6})(?= |$)", " ", s).split()


def verify(sample=200, seed=1892):
    files, errors = sermon_files(), []
    recs = {}
    for f in sorted(OUT.glob("vol-*.json")):
        for r in json.loads(f.read_text(encoding="utf-8"))["sermons"]:
            recs[r["src"]] = r
    sums_ok = (RAW / "SHA256SUMS").read_text(encoding="utf-8") == sums(RAW)
    if not sums_ok:
        errors.append("sources/spurgeon differs from its SHA256SUMS")
    if len(files) != len(recs):
        errors.append(f"{len(files)} source files but {len(recs)} sermons")
    stats = {"sermons": len(recs), "paragraphs": 0, "words": 0, "exact": 0, "word_exact": 0}
    for p in files:
        rel = p.relative_to(RAW).as_posix()
        r = recs.get(rel)
        if not r:
            errors.append(f"{rel}: not in content/")
            continue
        raw = p.read_text(encoding="utf-8")
        canon = canonical(raw)
        mine = render(r)
        # every sermon: the same words in the same order, and the same number of blocks, paragraphs and quotations
        if words(canon) != words(mine):
            errors.append(f"{rel}: word sequence differs from the source")
        else:
            stats["word_exact"] += 1
        n = len(canon.split("\n\n")) if canon else 0
        if n != len(r["blocks"]) + (r["quote"] is not None):
            errors.append(f"{rel}: {n} blocks in the source, {len(r['blocks']) + (r['quote'] is not None)} stored")
        stats["paragraphs"] += sum(1 for b in r["blocks"] if b[0] == "p")
        stats["words"] += len(words(mine))
    # a sample: the stored text, put back as markdown, equals the source to the character (after N1 and N4)
    keys = sorted(recs)
    for rel in random.Random(seed).sample(keys, min(sample, len(keys))):
        raw = (RAW / rel).read_text(encoding="utf-8")
        if canonical(raw) != render(recs[rel]):
            errors.append(f"{rel}: stored text differs from the source after N1 and N4")
        else:
            stats["exact"] += 1
    print(json.dumps(stats))
    for e in errors[:40]:
        print("MISMATCH:", e)
    if errors:
        print(f"{len(errors)} mismatches")
        sys.exit(1)
    print(f"verified: {stats['word_exact']} of {len(files)} sermons match word for word, {stats['exact']} of the {min(sample, len(keys))} sampled match character for character")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "convert", "verify", "all"))
    ap.add_argument("--from", dest="src")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.src)
    if a.cmd in ("convert", "all"):
        convert()
    if a.cmd in ("verify", "all"):
        verify()
