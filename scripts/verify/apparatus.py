#!/usr/bin/env python3
"""Check content/commentary/sblgnt-apparatus against sources/sblgnt-apparatus/*.txt (standard library only).

Counts, per book, the entry headings ("Matthew 1:5", "Mark 1:1-3") and the note lines under them in the raw file with its own
reader, and compares: every heading with at least one note is one built entry at that chapter and verse range, every note
line (after the leading verse number or bullet, which are not part of the note) is one paragraph of that entry, in order, and
no built entry or paragraph is left over. Exit 1 on any difference.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HEAD = re.compile(r"^(?:\d )?[A-Za-z ]+? (\d+):(\d+)(?:[-–](\d+))?$")
LEAD = re.compile(r"^(?:\d+:\d+|\d+[a-z]?)\s+|^•\s*")  # as the importer: a verse range such as "7–8 " is left in (8 notes)


def main():
    built = json.loads((ROOT / "content/commentary/sblgnt-apparatus/commentary.json").read_text(encoding="utf-8"))
    bad, headings, notes, entries = [], 0, 0, 0
    seen = set()
    for f in sorted((ROOT / "sources/sblgnt-apparatus").glob("*.txt")):
        book, raw, cur = f.stem, [], None
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            m = HEAD.match(line)
            if m:
                cur = (m[1], int(m[2]), int(m[3] or m[2]), [])
                raw.append(cur)
                headings += 1
            elif cur and line:
                cur[3].append(line)
        kept = []
        for c, vs, ve, lines in raw:
            body = [LEAD.sub("", x, count=1).strip() for x in lines]
            body = [x for x in body if x]
            notes += len(body)
            if body:
                kept.append((c, vs, ve, body))
        have = [(c, e["vs"], e["ve"], e["text"].split("\n\n")) for c, es in built.get(book, {}).items() for e in es]
        seen.add(book)
        entries += len(have)
        if sorted(kept, key=lambda x: (int(x[0]), x[1], x[2], x[3])) != sorted(have, key=lambda x: (int(x[0]), x[1], x[2], x[3])):
            bad.append(f"{book}: {len(kept)} raw entries with notes, {len(have)} built, or their notes differ")
    for b in built:
        if b not in seen:
            bad.append(f"{b}: built but no raw file")
    print(f"apparatus: {len(seen)} books, {headings} headings, {notes} notes in the raw files, {entries} built entries, {len(bad)} failures")
    for b in bad:
        print("  FAIL", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
