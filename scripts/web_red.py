#!/usr/bin/env python3
"""Red letters for the early World English Bible (content/bible/web), whose own source file marks no words of Jesus.

They come from the marks of the open-bibles WEB (web-ob), a later edition of the same translation. Its text is not used.
A verse it marks entirely is marked entirely, whatever the difference in wording. A verse it marks in part is marked
only where both editions have the same words throughout; otherwise it is left unmarked.

  python3 scripts/web_red.py            write content/bible/web/redletter.json
Run it again after web-ob is imported again. Standard library only.
"""
import json

from build import OPENING_QUOTE
from kjv_red import BIBLES, transfer, verses, words


def carry(marks, theirs, ours):
    """`marks` of the words `theirs` for the words `ours`, or None for a partly marked verse worded differently."""
    if marks == 1:
        return 1
    return transfer(marks, theirs, ours) if theirs == ours else None


def main():
    load = lambda p: json.loads((BIBLES / p).read_text(encoding="utf-8"))  # noqa: E731
    fix = lambda s: OPENING_QUOTE.sub("\u2018", s).replace("`", "\u2019")  # noqa: E731  (as the build shows the text)
    ours, theirs = verses(load("web/text.json")), verses(load("web-ob/text.generated.json"))
    out, left = {}, 0
    marked = load("web-ob/redletter.generated.json")
    for ref, marks in marked.items():
        value = carry(marks, words(theirs[ref]), words(fix(ours[ref]))) if ref in ours else None
        if value:
            out[ref] = value
        else:
            left += 1
    (BIBLES / "web" / "redletter.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"web: {len(out)} of {len(marked)} red-letter verses carried over, {left} left unmarked")


if __name__ == "__main__":
    main()
