#!/usr/bin/env python3
"""What the grammar terms of a parsed Greek word mean, in the words of a published primer (config/grammar-terms.json).

    python3 scripts/grammar.py      # list the terms and the paragraphs that explain them

The paragraphs are taken from the book in content/guide/ as they stand; nothing is written or shortened here.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TERMS = json.loads((ROOT / "config" / "grammar-terms.json").read_text(encoding="utf-8"))
GUIDE = TERMS["guide"]


def paragraphs(guide):
    """{number: [paragraph, ...]}: the one that begins '§ 48. ' and those that follow it before the next number or heading."""
    out = {}
    for page in guide["pages"]:
        at = None
        for block in page["blocks"]:
            text = block[1] if block[0] == "p" and isinstance(block[1], str) else ""
            m = re.match(r"§ (\d+)\. ", text)
            at = int(m[1]) if m else at if text else None
            if at and (m or at in out):
                out.setdefault(at, []).append(text)
    return out


def build(guide=None):
    """{term: [paragraph, ...]}. A number the book does not have stops the build."""
    guide = guide or json.loads((ROOT / "content" / "guide" / GUIDE / "guide.json").read_text(encoding="utf-8"))
    found = paragraphs(guide)
    return {term: [t for n in numbers for t in found[n]] for term, numbers in TERMS["terms"].items()}


if __name__ == "__main__":
    for term, texts in build().items():
        print(term, *(f"\n    {t}" for t in texts))
    sys.exit(0)
