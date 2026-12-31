#!/usr/bin/env python3
"""Prove on the real data that staging loses nothing (docs/HOSTING_DESIGN.md, A3). No network, no keys.

  flock /tmp/thebible-build.lock python3 scripts/stage_prove.py [--work NEW_OR_EMPTY_FOLDER]

1. push the locked packs into a local folder that stands in for the bucket, and push again (nothing to upload);
2. pull them into an empty tree and compare every file of content/ and sources/ with the original, byte for byte;
3. build (--strict) the original tree, recording every file of the repository the build opens, and build the pulled
   tree (with copies of scripts/, config/ and site/); compare the two outputs byte for byte.
It needs about 3 GB of free disk and two builds' time. The work folder is kept, so it can be looked at."""
import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import stage

ROOT = Path(__file__).resolve().parent.parent

# Run build.py with an audit hook that notes every file opened below the repository.
RECORD = """
import json, os, runpy, sys
root, out, argv = sys.argv[1], sys.argv[2], sys.argv[3:]
seen = set()
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.path.realpath(os.fsdecode(args[0]))
        if p.startswith(root + os.sep):
            seen.add(os.path.relpath(p, root))
sys.addaudithook(hook)
sys.path.insert(0, os.path.join(root, "scripts"))
sys.argv = [os.path.join(root, "scripts", "build.py")] + argv
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    names = sorted(seen)
    with open(out, "w") as f:
        json.dump(names, f)
"""


class FolderStore:
    """The four S3 calls stage.py makes, kept in a local folder."""

    def __init__(self, folder):
        self.folder, self.uploads = Path(folder), 0

    def list_objects_v2(self, Bucket, Prefix="", ContinuationToken=None):
        keys = [(p.relative_to(self.folder).as_posix(), p.stat().st_size) for p in self.folder.rglob("*") if p.is_file()]
        return {"Contents": [{"Key": k, "Size": n} for k, n in sorted(keys) if k.startswith(Prefix)], "IsTruncated": False}

    def upload_file(self, Filename, Bucket, Key, ExtraArgs=None):
        target = self.folder / Key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Filename, target)
        self.uploads += 1

    def get_object(self, Bucket, Key):
        return {"Body": open(self.folder / Key, "rb")}


def files_below(folder):
    return {p.relative_to(folder).as_posix(): p for p in Path(folder).rglob("*")
            if p.is_file() and not stage.is_junk(p.name) and "__pycache__" not in p.parts}


def compare(a, b, what):
    """Both folders must hold the same names with the same bytes."""
    x, y = files_below(a), files_below(b)
    if set(x) != set(y):
        sys.exit(f"FAILED {what}: only in the original {sorted(set(x) - set(y))[:10]}, only in the copy {sorted(set(y) - set(x))[:10]}")
    differ = [n for n in sorted(x) if not filecmp.cmp(x[n], y[n], shallow=False)]
    if differ:
        sys.exit(f"FAILED {what}: {len(differ)} files differ, such as {differ[:10]}")
    size = sum(p.stat().st_size for p in x.values())
    print(f"SAME {what}: {len(x)} files, {size / 1e6:.1f} MB, byte for byte", flush=True)


def build(command, what):
    print(f"building {what} ...", flush=True)
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if r.returncode:
        sys.exit(f"FAILED to build {what}:\n{r.stdout[-4000:]}")
    print("\n".join(line for line in r.stdout.splitlines() if " files, " in line))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", help="new or empty folder; default: a new temporary folder")
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix="stage-prove-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        sys.exit(f"{work} is not empty")
    print(f"work folder: {work}")
    store, tree = FolderStore(work / "store"), work / "tree"
    entries = stage.read_lock(ROOT / stage.LOCK)

    stage.push(store, ROOT, "local", entries)
    first = store.uploads
    stage.push(store, ROOT, "local", entries)
    if store.uploads != first:
        sys.exit("FAILED: the second push uploaded again")
    tree.mkdir()
    stage.pull(store, "local", entries, tree)
    for top in stage.TOPS:
        compare(ROOT / top, tree / top, f"{top}/")

    skip = shutil.ignore_patterns("__pycache__", ".DS_Store", "data")
    for name in ("scripts", "config", "site"):
        shutil.copytree(ROOT / name, tree / name, ignore=skip)
    record = work / "opened.json"
    build([sys.executable, "-c", RECORD, str(ROOT), str(record), "--strict", "--out", str(work / "data-original")], "the original tree")
    build([sys.executable, str(tree / "scripts" / "build.py"), "--strict", "--out", str(work / "data-pulled")], "the pulled tree")
    compare(work / "data-original", work / "data-pulled", "build output")

    locked = {f"{e['path']}/{name}" for e in stage.items_of(entries) for name, _ in stage.item_files(ROOT, e["path"])}
    opened = [n for n in json.loads(record.read_text()) if (ROOT / n).is_file()]
    inside = [n for n in opened if n.split("/")[0] in stage.TOPS]
    missed = [n for n in inside if n not in locked]
    if missed:
        sys.exit(f"FAILED: the build read files that are not staged: {missed[:20]}")
    print(f"the build opened {len(inside)} files under content/ and sources/, all of them staged")
    other = [n for n in opened if n.split("/")[0] not in stage.TOPS and not n.endswith((".py", ".pyc"))]
    sizes = {n: (ROOT / n).stat().st_size for n in other}
    print(f"other files of the repository the build opened: {len(other)}, {sum(sizes.values()) / 1e6:.1f} MB; the largest:")
    for n in sorted(sizes, key=sizes.get, reverse=True)[:5]:
        print(f"  {sizes[n] / 1e3:8.0f} KB  {n}")
    print(f"PROVED. Remove {work} when you are done with it.")


if __name__ == "__main__":
    main()
