#!/usr/bin/env python3
"""Keep only the parts of a CCEL file that may be published, before it is stored in this repository.

    python3 scripts/ccel_trim.py robertson_at/word    # downloads the file, checks it, cuts it, pins the cut file

A. T. Robertson's Word Pictures in the New Testament is one file at CCEL, but only volumes 1 to 3 (Matthew, Mark, Luke,
Acts; 1930) and volume 4 (the Epistles of Paul; 1931, from 2027-01-01) are public domain in the United States. Volumes 5
and 6 (John, Hebrews to Revelation; 1932, 1933) were renewed. So the other books are cut out before the file is kept: each whole `<div1>` goes, and every
byte that stays is the file's own. The pin records the SHA-256 of the file as downloaded and of the file as kept.
"""
import gzip
import hashlib
import json
import re
import sys

import ccel

NOTE = "CCEL has given permission for its public-domain works, asking for references back to its site (owner, 2026-12-25)."
# the divisions (div1 titles) that are kept
KEEP = {"robertson_at/word": ("Title Page", "Preface", "Matthew", "Mark", "Luke", "Acts",
                             "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians", "Philippians", "Colossians",
                             "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus", "Philemon")}


def cut(data, keep):
    """`data` without every <div1> whose title is not in `keep`."""
    out, at, seen = [], 0, []
    for m in re.finditer(rb'<div1\b[^>]*?\btitle="([^"]*)"[^>]*>', data):
        end = data.index(b"</div1>", m.end()) + len(b"</div1>")
        title = m[1].decode("utf-8")
        if title in keep:
            seen.append(title)
        else:
            out.append(data[at:m.start()])
            at = end
    if sorted(seen) != sorted(keep):
        raise ccel.CcelError(f"expected the divisions {keep}, found {seen}")
    out.append(data[at:])
    return b"".join(out)


def trim(work, data, date=None):
    """Write the cut file and its pin. `data` is the file as downloaded."""
    original = hashlib.sha256(data).hexdigest()
    pin_file = ccel.pin_path(work)
    old = json.loads(pin_file.read_text(encoding="utf-8")) if pin_file.exists() else {}
    if old.get("original_sha256", original) != original:
        raise ccel.CcelError(f"{work}: the download differs from the file first cut; review before re-pinning")
    kept = cut(data, KEEP[work])
    rights = ccel.rights_of(kept)
    if ccel.tier_of(rights) != "A":
        raise ccel.CcelError(f"{work}: the file says {rights!r}")
    pin = {"work": work, "work_url": ccel.work_url(work), "file_url": ccel.file_url(work),
           "sha256": hashlib.sha256(kept).hexdigest(), "bytes": len(kept), "original_sha256": original,
           "original_bytes": len(data), "kept_divisions": list(KEEP[work]),
           "rights": rights, "tier": "A", "date_fetched": old.get("date_fetched") or date}
    ccel.raw_path(work).write_bytes(gzip.compress(kept, 9, mtime=0))
    pin_file.write_text(json.dumps(pin, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{work}: kept {len(kept) / 1e6:.1f} of {len(data) / 1e6:.1f} MB")


if __name__ == "__main__":
    import datetime
    for w in sys.argv[1:] or sys.exit(__doc__):
        with ccel.Fetcher() as f:
            body = f.thml(ccel.file_url(w))
        trim(w, body, datetime.date.today().isoformat())
