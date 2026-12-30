#!/usr/bin/env python3
"""Check content/syntax/ against the raw MACULA files, read a second way (as plain text, not with the importer's reader).

    python3 scripts/verify/syntax.py

For every verse: the meanings are the upstream ones, in order and complete; every reference leads to a word with the letters
of the word upstream names; every word is in its sentence's tree once; and every subject, verb, object ... of the tree holds
the same words as upstream. What is left out on purpose is counted. The Greek raw files are not in git (config/syntax.json
says why), so without them the Greek is checked only against its text.
"""
import collections
import gzip
import hashlib
import html
import json
import re
import sys
import tarfile
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from canon import ORDER  # noqa: E402

ROLES = ("S", "V", "VC", "O", "O2", "IO", "P", "PP", "ADV")
TAG = re.compile(r"<(/?)Node\b([^>]*?)(/?)>")
ATTRIBUTE = re.compile(r'([\w:]+)="([^"]*)"')


@lru_cache(maxsize=None)
def bare(s):
    return "".join(c for c in unicodedata.normalize("NFD", html.unescape(s)).lower() if c.isalpha()).replace("ς", "σ")


def ref(i):
    i = re.sub(r"\D", "", i)
    return ORDER[int(i[:2]) - 1], int(i[2:5]), int(i[5:8])


def archive(key, name, want, failed):
    files = []
    with tarfile.open(ROOT / "sources" / key / name, mode="r:xz") as tar:
        for m in tar:
            files.append((m.name, tar.extractfile(m).read()))
    lines = "".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in sorted(files))
    if hashlib.sha256(lines.encode()).hexdigest() != want["sha256"] or len(files) != want["files"]:
        failed.append(f"{key}/{name}: not the pinned files")
    return [d.decode("utf-8") for _, d in files]


def raw(key, pin, failed):
    """-> {verse: [(letters, meaning)]}, {verse: Counter of (kind, letters of the word meant)}, {verse: Counter of (role, letters)}"""
    glosses, references = {}, []
    if key == "macula-hebrew":
        for line in archive(key, "glosses.tar.xz", pin["files"]["glosses.tar.xz"], failed)[0].split("\n"):
            row = line.rstrip("\r").split("\t")
            glosses[row[0]] = row[2] if len(row) > 2 else ""
        for text in re.findall(r"<node\b[^>]*>", archive(key, "annotations.tar.xz", pin["files"]["annotations.tar.xz"], failed)[0]):
            a = dict(ATTRIBUTE.findall(text))
            references.append((a["morphId"], a))
    words, order, roles = collections.defaultdict(list), collections.defaultdict(str), collections.defaultdict(collections.Counter)
    for text in archive(key, "nodes.tar.xz", pin["files"]["nodes.tar.xz"], failed):
        stack = []
        for close, attributes, alone in TAG.findall(text):
            if not close:
                a = dict(ATTRIBUTE.findall(attributes))
                stack.append((a, []))
            if not close and a.get("morphId"):
                i = a["morphId"]
                words[ref(i)].append((i, bare(a.get("Unicode", "")), html.unescape(glosses.get(i, "") if glosses else a.get("Gloss", "")).strip()))
                order[re.sub(r"\D", "", i)[:11]] = ""
                for _, held in stack:
                    held.append((i, bare(a.get("Unicode", ""))))
                if not glosses:
                    references.append((i, a))
            if close or alone:
                a, held = stack.pop()
                held = [h for h in held if h[1]]
                if a.get("Cat") in ROLES and held and stack:  # the outermost S is the sentence, not a subject
                    roles[ref(min(h[0] for h in held))][(a["Cat"], "".join(sorted("".join(h[1] for h in held))))] += 1
    for v in words.values():
        v.sort()
    whole = collections.defaultdict(str)
    for v in words.values():
        for i, letters, _ in v:
            whole[re.sub(r"\D", "", i)[:11]] += letters
    meant = collections.defaultdict(collections.Counter)
    for i, a in references:
        for kind, name in (("subject", "SubjRef"), ("refers", "Ref")):
            for t in {re.sub(r"\D", "", x)[:11] for x in re.split(r"[;\s]+", a.get(name) or "") if x.strip()}:
                meant[ref(i)][(kind, ref(t), whole.get(t, ""))] += 1
    return words, meant, roles


def flat(tree):
    """The words (and parts) of a tree, in its order."""
    for c in tree[1:]:
        if isinstance(c, int):
            yield c, 0
        elif isinstance(c[0], int):
            yield tuple(c)
        else:
            yield from flat(c)


def nodes(tree, top=True):
    if not top and tree[0] in ROLES:
        yield tree
    for c in tree[1:]:
        if isinstance(c, list) and isinstance(c[0], str):
            yield from nodes(c, False)


def main():
    failed = []
    for key, pin in json.loads((ROOT / "config" / "syntax.json").read_text(encoding="utf-8")).items():
        name = "text.generated.json" if pin["text"] == "wlc" else "text.json"
        site = json.loads((ROOT / "content" / "original" / pin["text"] / name).read_text(encoding="utf-8"))
        text = {(b["osisID"], c["n"], v["n"]): [bare(w[0]) for w in v["w"]] for b in site["books"] for c in b["chapters"] for v in c["verses"]}
        have = all((ROOT / "sources" / key / f).exists() for f in pin["files"])
        up = raw(key, pin, failed) if have else None
        n = collections.Counter()
        bad = collections.defaultdict(list)
        for book in {r[0] for r in text}:
            d = json.loads(gzip.decompress((ROOT / "content" / "syntax" / key / f"{book}.json.gz").read_bytes()))
            seen = set()
            treed = {(book, c, v) for rows in d["s"].values() for slices, _ in rows for c, v, _, _ in slices}
            for at in (r for r in text if r[0] == book):
                row = d["w"][str(at[1])][at[2] - 1]
                n["verses"] += 1
                if len(row) != len(text[at]):
                    bad["another number of words"].append(at)
                    continue
                for w, letters in zip(row, text[at]):
                    if w and len(w) > 1 and w[1] and w[1][-1] != len(letters):
                        bad["parts do not make up the word"].append(at)
                if 0 in row:
                    n["verses with a word left out"] += 1
                if not up:
                    continue
                parts = [x for w in row if w and w[0] for x in (w[0] if isinstance(w[0], list) else [w[0]]) if x]
                extra = "".join(text[at]) != "".join(x for _, x, _ in up[0][at]) and at not in treed
                if 0 not in row and extra:  # upstream has a word more: one that is read and not written
                    n["verses where MACULA has a word more"] += 1
                    left = iter(" ".join(g for _, _, g in up[0][at] if g).split())
                    if not all(x in left for g in parts for x in g.split()):
                        bad["other meanings"].append(at)
                elif 0 not in row:
                    n["verses compared word for word"] += 1
                    if " ".join(parts) != " ".join(g for _, _, g in up[0][at] if g):
                        bad["other meanings"].append(at)
                    if "".join(text[at]) != "".join(x for _, x, _ in up[0][at]):
                        bad["other letters"].append(at)
                got = collections.Counter()
                for w in row:
                    for kind, targets in zip(("subject", "refers"), w[2:] if w else ()):
                        for t in targets or ():
                            *other, c, v, i = t.split(".")
                            to = (other[0] if other else book, int(c), int(v))
                            got[(kind, to, text[to][int(i)])] += 1
                            n["references"] += 1
                want = {(k, to) for k, to, _ in up[1][at]}
                if any((k, to) not in want or not any(k == a and to == b and x.startswith(w) for a, b, x in up[1][at]) for k, to, w in got):
                    bad["a reference to another word"].append(at)
                if 0 not in row:
                    lost = sum(up[1][at].values()) - sum(got.values())
                    n["references upstream that are left out, in those verses"] += max(lost, 0)
            for rows in d["s"].values():
                for slices, tree in rows:
                    n["trees"] += 1
                    words = [(book, c, v, i) for c, v, first, k in slices for i in range(first, first + k)]
                    leaves = list(flat(tree))
                    if len(set(leaves)) != len(leaves) or {x[0] for x in leaves} != set(range(len(words))) or seen & set(words):
                        bad["a tree without every word once"].append(words[0])
                        continue
                    seen.update(words)
                    if not up or any(d["w"][str(c)][v - 1][i] == 0 for _, c, v, i in words):
                        continue
                    def spelled(x):
                        w, (b, c, v, i) = text[words[x[0]][:3]][words[x[0]][3]], words[x[0]]
                        ends = (d["w"][str(c)][v - 1][i] + [0])[1] if len(d["w"][str(c)][v - 1][i]) > 1 else 0
                        return w[(ends[x[1] - 1] if x[1] else 0):ends[x[1]]] if ends else w
                    n["trees compared by role"] += 1
                    mine = collections.Counter((t[0], "".join(sorted("".join(spelled(x) for x in flat(t))))) for t in nodes(tree))
                    first = collections.Counter()
                    for at in {w[:3] for w in words}:
                        first += up[2][at]
                    if mine - first:
                        bad["a role with other words"].append(words[0][:3])
                    n["subjects, verbs, objects and so on"] += sum(mine.values())
            missing = [r for r in text if r[0] == book and not {(*r, i) for i in range(len(text[r]))} <= seen]
            n["verses without a tree"] += len(missing)
        if up:
            total = sum(sum(c.values()) for c in up[2].values())
            n["the same, upstream (all verses)"] = total
        print(f"{key}: {'compared with the raw files' if up else 'raw files not here, compared with the text only'}")
        for k, x in n.items():
            print(f"  {x:>7,} {k}")
        for k, x in bad.items():
            failed.append(f"{key}: {k}: {len(x)}, e.g. {x[:3]}")
    for f in failed:
        print("FAILED", f)
    return len(failed)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
