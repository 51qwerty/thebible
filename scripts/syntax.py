#!/usr/bin/env python3
"""Published word meanings, who a word refers to, and sentence trees for the Hebrew and Greek texts (Clear Bible's MACULA).

    python3 scripts/syntax.py fetch     # download the pinned commits (config/syntax.json) into sources/
    python3 scripts/syntax.py import    # convert sources/ into content/syntax/ (no network)

The site's own texts (content/original/wlc and nestle1904) are read and never changed. A word of MACULA is attached to the
site's word only where the letters are the same; in a verse where MACULA reads another form (mostly the other one of a
written and a read form), that word gets no meaning and no reference. Check with python3 scripts/verify/syntax.py.

Left out on purpose: the word senses and domains of the United Bible Societies, which MACULA holds "with permission". The
Hebrew comes from the upstream files that do not have them. The Greek files have them (Nestle1904/nodes, attributes LN and
LexDomain), so those raw files are not in git: config/syntax.json has their SHA-256, and fetch downloads them.

content/syntax/<id>/<Book>.json.gz, in the text's own verse numbers:
    {"w": {"<chapter>": [verse: [word, ...]]}, "s": {"<chapter>": [[slices, tree], ...]}}
    word    0 (MACULA reads another form here), or [meaning, ends, subject, refers]; empty fields at the end are left out
            meaning   the published gloss, or a list with one for each part of a Hebrew word ("in", "beginning")
            ends      for a word of several parts, how many of its letters come before the end of each part
            subject   the words that are the subject of this verb; refers: the words this word (or its ending) stands for,
                      each "chapter.verse.word", words counted from 0; "Book.chapter.verse.word" in another book
    slices  [[chapter, verse, first word, number of words], ...]: the words of the sentence, in the order of the text
    tree    [category, child, ...]; a child is a tree, a word's place in the sentence, or [place, part] for part of a word.
            Categories are MACULA's own (CL clause, S subject, V verb, O object ...). A step with one child is folded into it.
A sentence is listed in the chapter it begins in. A verse whose words are divided differently from the site's has no tree.
Standard library only.
"""
import collections
import difflib
import functools
import gzip
import hashlib
import io
import json
import lzma
import re
import shutil
import sys
import tarfile
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinned  # noqa: E402
from canon import ORDER  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PINS = ROOT / "config" / "syntax.json"
OUT = ROOT / "content" / "syntax"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
# The categories that say what a part does in its clause. The others say only what kind of phrase it is.
RANK = {b: i for i, b in enumerate(ORDER)}
ROLES = {"S", "V", "VC", "O", "O2", "IO", "P", "PP", "ADV"}


# ---- download --------------------------------------------------------------------------------------------------
def pack(files, target):
    """Many small files as one .tar.xz that comes out the same every time. The files inside are byte for byte."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for f in files:
            info = tarfile.TarInfo(f.name)
            info.size = f.stat().st_size
            with f.open("rb") as h:
                tar.addfile(info, h)
    target.write_bytes(lzma.compress(buffer.getvalue(), preset=6))


def digest(files):
    """One SHA-256 for a set of files: of the lines "<sha256>  <name>", sorted by name."""
    lines = [f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files)]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def fetch():
    for key, pin in json.loads(PINS.read_text(encoding="utf-8")).items():
        raw = ROOT / "sources" / key
        raw.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as t:
            pinned.clone(pin["url"], pin["commit"], t)
            shutil.copyfile(Path(t) / "LICENSE.md", raw / "LICENSE.md")
            for name, part in pin["files"].items():
                files = sorted(Path(t).glob(part["path"]))
                got = digest([(f.name, f.read_bytes()) for f in files])
                if got != part["sha256"]:
                    sys.exit(f"{key}/{name}: {len(files)} files, digest {got}, expected {part['sha256']}")
                pack(files, raw / name)
        print(f"{key}: {len(pin['files'])} archives")


def members(key, name):
    """(file name, bytes) of every file in an archive of sources/<key>/."""
    with tarfile.open(ROOT / "sources" / key / name, mode="r:xz") as tar:
        return [(m.name, tar.extractfile(m).read()) for m in tar if m.isfile()]


# ---- the two texts ---------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def letters(s):
    """A word as bare letters, to see whether two editions have the same word."""
    return "".join(c for c in unicodedata.normalize("NFD", s).lower() if unicodedata.category(c)[0] == "L").replace("ς", "σ")


def site_words(item):
    name = "text.generated.json" if item == "wlc" else "text.json"
    data = json.loads((ROOT / "content" / "original" / item / name).read_text(encoding="utf-8"))
    return {(b["osisID"], c["n"], v["n"]): [w[0] for w in v["w"]] for b in data["books"] for c in b["chapters"] for v in c["verses"]}


@functools.lru_cache(maxsize=None)
def place(morph):
    """'010010010012' (Hebrew, with a digit for the part) or '40001001002' (Greek) -> (book, chapter, verse, word)."""
    d = re.match(r"[on]?(\d{11})", morph).group(1)
    return ORDER[int(d[:2]) - 1], int(d[2:5]), int(d[5:8]), int(d[8:11])


def leaves(node):
    return [n for n in node.iter("Node") if n.get("morphId")]


def read(key):
    """-> (sentences: [root Node], words: {(book, chapter, verse, word): [part: {id, text, gloss, subject, refers}]})"""
    sentences, words, gloss, notes = [], collections.defaultdict(list), {}, {}
    if key == "macula-hebrew":
        for line in members(key, "glosses.tar.xz")[0][1].decode("utf-8").splitlines():
            row = line.split("\t")
            gloss[row[0]] = row[2] if len(row) > 2 else ""
        for n in ET.fromstring(members(key, "annotations.tar.xz")[0][1]):
            notes[n.get("morphId")] = n
    for _, data in members(key, "nodes.tar.xz"):
        for tree in ET.fromstring(data).iter("Tree"):
            root = tree.find("Node")
            sentences.append(root)
            for n in leaves(root):
                i = n.get("morphId")
                a = notes.get(i, {}) if key == "macula-hebrew" else n
                split = lambda v: re.findall(r"\d{11,}", v or "")  # noqa: E731
                words[place(i)].append({"id": i, "text": n.get("Unicode") or "", "gloss": (gloss.get(i, "") if key == "macula-hebrew" else n.get("Gloss") or "").strip(),
                                        "subject": split(a.get("SubjRef")), "refers": split(a.get("Ref"))})
    for parts in words.values():
        parts.sort(key=lambda p: p["id"])
    return sentences, words


# ---- conversion ------------------------------------------------------------------------------------------------
def pieces(parts):
    """The parts of one upstream word, for each word of the text it stands for: upstream counts a name of two words
    (Tubal-cain) as one. Such a name's meaning goes with its first word."""
    out = [[]]
    for p in parts:
        for n, text in enumerate(re.split(r"[\s\u05be]+", p["text"].strip(" \u05be"))):
            if n:
                out.append([])
            out[-1].append({**p, "text": text} if not n else {**p, "text": text, "gloss": "", "subject": [], "refers": []})
    return out


def fold(node, leaf):
    """An upstream tree without the steps that have a single child: a phrase around one word, a role around one phrase."""
    if node.get("morphId"):
        return leaf(node)
    children = [c for c in (fold(n, leaf) for n in node.findall("Node")) if c is not None]
    if not children:
        return None
    cat = node.get("Cat")
    if len(children) == 1:
        only = children[0]
        if not isinstance(only, list) or isinstance(only[0], int):  # a word
            return [cat, only] if cat in ROLES or cat == "CL" else only
        if cat not in ROLES and not (cat == "CL" and only[0] in ROLES):  # a clause of one verb stays a clause
            return only
        if only[0] not in ROLES and only[0] != "CL":  # the subject is a noun phrase: say only that it is the subject
            return [cat, *only[1:]]
    return [cat, *children]


def ordered(tree):
    """Children in the order of the text (upstream lists some Greek particles after the phrase they stand in)."""
    if not isinstance(tree, list) or isinstance(tree[0], int):
        return tree, (tree if isinstance(tree, list) else [tree, 0])
    parts = sorted((ordered(c) for c in tree[1:]), key=lambda x: x[1])
    return [tree[0], *(p[0] for p in parts)], parts[0][1]


def convert(key, pin):
    text = site_words(pin["text"])
    sentences, words = read(key)
    count = collections.Counter()
    # from here a word is (book, chapter, verse, word, piece)
    words = {(*k, x): piece for k, parts in words.items() for x, piece in enumerate(pieces(parts))}
    verses = collections.defaultdict(list)  # (book, chapter, verse) -> its (word, piece) numbers upstream
    for k in sorted(words, key=lambda k: (RANK[k[0]], *k[1:])):
        if any(letters(p["text"]) for p in words[k]):
            verses[k[:3]].append(k[3:])
    if set(verses) != set(text):
        sys.exit(f"{key}: the verses are not those of {pin['text']}")
    where, same, whole = {}, set(), set()  # upstream word -> place in the site's verse; words with the same letters; verses that line up
    for ref, numbers in verses.items():
        theirs = ["".join(letters(p["text"]) for p in words[(*ref, *n)]) for n in numbers]
        ours = [letters(w) for w in text[ref]]
        count["verses"] += 1
        if len(ours) == len(theirs):
            whole.add(ref)
            pairs = [(i, i) for i in range(len(ours))]
        else:
            count["verses divided differently"] += 1
            blocks = difflib.SequenceMatcher(None, theirs, ours, autojunk=False).get_matching_blocks()
            pairs = [(m.a + i, m.b + i) for m in blocks for i in range(m.size)]
        for i, j in pairs:
            where[(*ref, *numbers[i])] = j
            if theirs[i] == ours[j]:
                same.add((*ref, *numbers[i]))
        count["verses the same"] += ours == theirs

    def target(home, ids):
        out = []
        for i in ids:
            at = (*place(i), 0)
            b, c, v = at[:3]
            if at not in same:
                count["references to a word that is not in the site's text"] += 1
                continue
            t = f"{c}.{v}.{where[at]}"
            t = t if b == home else f"{b}.{t}"
            if t not in out:
                out.append(t)
        return out

    books, slot = {}, collections.defaultdict(list)  # slot: upstream part id -> [(its word, number of the part in it, parts)]
    for ref, ours in text.items():
        chapters = books.setdefault(ref[0], {"w": {}, "s": {}})["w"].setdefault(str(ref[1]), [])
        chapters.extend([[]] * (ref[2] - len(chapters)))
        chapters[ref[2] - 1] = [0] * len(ours)
        count["words"] += len(ours)
    for at, parts in words.items():
        if at not in where:
            continue
        real = [p for p in parts if letters(p["text"])]  # an article that is only heard in the vowel has no letters of its own
        silent = [p for p in parts if not letters(p["text"])]
        for n, p in enumerate(real):
            slot[p["id"]].append((at, n, len(real)))
        if at not in same:
            continue
        ends, total = [], 0
        for p in real:
            total += len(letters(p["text"]))
            ends.append(total)
        glosses = [p["gloss"] for p in real]
        for p in silent:  # its meaning goes in front of the part it belongs to
            after = next((n for n, r in enumerate(real) if r["id"] > p["id"]), None)
            if p["gloss"] and after is not None:
                glosses[after] = f"{p['gloss']} {glosses[after]}".strip()
                count["meanings of a part without letters"] += 1
            elif p["gloss"]:
                count["meanings of a part without letters, left out"] += 1
        entry = [0 if not any(glosses) else glosses[0] if len(real) == 1 else glosses, ends if len(real) > 1 else 0,
                 target(at[0], [i for p in parts for i in p["subject"]]), target(at[0], [i for p in parts for i in p["refers"]])]
        while entry and not entry[-1]:
            entry.pop()
        count["words with a meaning"] += any(glosses)
        count["words with a subject"] += len(entry) > 2 and bool(entry[2])
        count["words that refer to another"] += len(entry) > 3
        books[at[0]]["w"][str(at[1])][at[2] - 1][where[at]] = [x or 0 for x in entry]
    count["words MACULA reads otherwise"] = sum(w == 0 for b in books.values() for c in b["w"].values() for v in c for w in v)

    for root in sentences:
        count["sentences"] += 1
        at = sorted({at for n in leaves(root) for at, _, _ in slot.get(n.get("morphId"), [])}, key=lambda k: (RANK[k[0]], *k[1:3], where[k]))
        if not at or any(k[:3] not in whole for k in at) or len({k[0] for k in at}) != 1:
            count["sentences without a tree"] += 1
            continue
        position = {k: i for i, k in enumerate(at)}
        slices = []
        for k in at:
            (c, v), i = k[1:3], where[k]
            if slices and slices[-1][:2] == [c, v] and sum(slices[-1][2:]) == i:
                slices[-1][3] += 1
            else:
                slices.append([c, v, i, 1])

        def leaf(node):
            found = [position[at] if of == 1 else [position[at], n] for at, n, of in slot.get(node.get("morphId"), [])]
            return None if not found else found[0] if len(found) == 1 else ["np", *found]
        tree = fold(root, leaf)
        if isinstance(tree, int) or isinstance(tree[0], int):  # one word is a whole sentence
            tree = ["CL", tree]
        books[at[0][0]]["s"].setdefault(str(at[0][1]), []).append([slices, ordered(tree)[0]])
        count["trees"] += 1

    out = OUT / key
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for b, data in books.items():
        for rows in data["s"].values():
            rows.sort(key=lambda r: r[0][0])
        blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (out / f"{b}.json.gz").write_bytes(gzip.compress(blob, 9, mtime=0))
    meta = {"id": key, "type": "syntax", **pin["meta"], "text": pin["text"], "source_url": f"{pin['url'].removesuffix('.git')}/tree/{pin['commit']}",
            "repo_url": pin["url"].removesuffix(".git"), "commit": pin["commit"]}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(key)
    for k, n in count.items():
        print(f"  {n:>7,} {k}")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "fetch":
        fetch()
    elif command == "import":
        for k, p in json.loads(PINS.read_text(encoding="utf-8")).items():
            convert(k, p)
    else:
        sys.exit(__doc__)
