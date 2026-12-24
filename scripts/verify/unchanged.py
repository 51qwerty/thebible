#!/usr/bin/env python3
"""After running the importers again, fail unless content/ is what is committed. Standard library and git only.

    python3 scripts/sources.py import --force && python3 scripts/sword.py import && python3 scripts/dictionaries.py import
    python3 scripts/calvin.py import && python3 scripts/rashi.py import
    python3 scripts/verify/unchanged.py

A packed file may differ from the committed one byte for byte (another zlib) as long as it unpacks to the same.
"""
import gzip
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def main():
    changed = []
    for entry in git("status", "--porcelain", "-z", "--untracked-files=all", "--", "content").decode().split("\0"):
        if not entry:
            continue
        state, path = entry[:2], entry[3:]
        if state == " M" and path.endswith(".gz") and gzip.decompress(git("show", f"HEAD:{path}")) == gzip.decompress((ROOT / path).read_bytes()):
            continue
        changed.append(entry)
    if changed:
        print("\n".join(changed[:40]))
        sys.exit(f"{len(changed)} file(s) in content/ are not what the importers make from sources/. "
                 "Run the importers and commit the result; do not edit content/ by hand.")
    print("content/ is what the importers make")


if __name__ == "__main__":
    main()
