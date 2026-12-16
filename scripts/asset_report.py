#!/usr/bin/env python3
"""Count what a deploy would upload and check it against the Workers Free limits (per Worker version).

  asset_report.py [DIR]     (default: site)

Prints files, size, average size and headroom; exit 1 over 20,000 files or with any file over 25 MiB."""
import os
import sys

MAX_FILES, WARN_FILES, MAX_BYTES = 20000, 18000, 25 * 1024 * 1024
SKIP_NAMES = {".DS_Store", ".assetsignore"}  # not uploaded (site/.assetsignore)
SKIP_DIRS = {"__pycache__"}


def sizes(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f not in SKIP_NAMES and not f.endswith(".pyc"):
                p = os.path.join(folder, f)
                yield os.path.relpath(p, root).replace(os.sep, "/"), os.path.getsize(p)


def report(root, log=print):
    found = list(sizes(root))
    n, total = len(found), sum(s for _, s in found)
    if not n:
        log(f"::error::no files under {root}")
        return 1
    log(f"Files: {n:,} of {MAX_FILES:,} (headroom {MAX_FILES - n:,}). Size: {total / 1e6:.1f} MB, average {total / n / 1e3:.1f} KB.")
    log(f"Largest: " + ", ".join(f"{p} {s / 1e6:.2f} MB" for p, s in sorted(found, key=lambda x: -x[1])[:3]))
    bad = 0
    for p, s in found:
        if s > MAX_BYTES:
            log(f"::error::{p} is {s / 1048576:.1f} MiB, over the 25 MiB limit")
            bad = 1
    if n > MAX_FILES:
        log(f"::error::{n:,} files is over the limit of {MAX_FILES:,} per Worker")
        bad = 1
    elif n > WARN_FILES:
        log(f"::warning::{n:,} files: close to the limit of {MAX_FILES:,}")
    return bad


if __name__ == "__main__":
    sys.exit(report(sys.argv[1] if len(sys.argv) > 1 else "site"))
