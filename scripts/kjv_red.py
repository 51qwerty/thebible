#!/usr/bin/env python3
"""Red letters for the King James Version (content/bible/kjv), whose own source file marks no words of Jesus.

They come from the marks of another file of the same translation: the open-bibles KJV (kjv-ob), already imported. Its
text is not used. The two files have the same words in all but a few verses (spellings such as "Nicolaitans" and
"see it" printed as "seeit"); there a whole marked verse stays whole, and a partly marked one is paired word by word.

  python3 scripts/kjv_red.py            write content/bible/kjv/redletter.json
Run it again after kjv-ob is imported again. Standard library only.
"""
import difflib
import json
from pathlib import Path

from convert import LETTERWORD

ROOT = Path(__file__).resolve().parent.parent
BIBLES = ROOT / "content" / "bible"


def words(text):
    return [w.lower().replace("’", "'") for w in LETTERWORD.findall(text)]


def transfer(marks, theirs, ours):
    """The ranges of `marks` (indexes into the words `theirs`) as ranges of the words `ours`; 1 is the whole verse."""
    if marks == 1:
        return 1
    red = {i for a, z in marks for i in range(a, z)}
    if theirs == ours:
        hit = red
    else:
        hit = set()
        for op, a, z, c, d in difflib.SequenceMatcher(a=theirs, b=ours, autojunk=False).get_opcodes():
            if op == "equal":
                hit |= {c + i - a for i in range(a, z) if i in red}
            elif red.issuperset(range(a, z)) and z > a:  # other words in place of marked ones ("see it" for "seeit")
                hit |= set(range(c, d))
    spans = []
    for i in sorted(hit):
        if spans and spans[-1][1] == i:
            spans[-1][1] += 1
        else:
            spans.append([i, i + 1])
    return 1 if len(hit) == len(ours) else spans


def verses(data):
    """{"Matt.5.3": text} of either content format."""
    out = {}
    for b in data["books"]:
        for ch in b["chapters"]:
            if "content" in ch:  # OSIS verse JSON, the kjv file
                for it in ch["content"]:
                    if it.get("type") == "verse":
                        out[it["osisID"]] = it["text"]
            else:
                for v in ch["verses"]:
                    out[f"{b['osisID']}.{ch['n']}.{v['n']}"] = v["t"] if "t" in v else " ".join(t[0] for t in v["w"])
    return out


def main():
    load = lambda p: json.loads((BIBLES / p).read_text(encoding="utf-8"))  # noqa: E731
    ours, theirs = verses(load("kjv/text.json")), verses(load("kjv-ob/text.generated.json"))
    out, differ = {}, []
    for ref, marks in load("kjv-ob/redletter.generated.json").items():
        if ref not in ours:
            raise SystemExit(f"{ref} is marked in kjv-ob but is not a verse of kjv")
        a, b = words(theirs[ref]), words(ours[ref])
        if a != b:
            differ.append(ref)
        value = transfer(marks, a, b)
        if value:
            out[ref] = value
    (BIBLES / "kjv" / "redletter.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"kjv: {len(out)} red-letter verses; words differ from kjv-ob in {len(differ)}: {', '.join(differ)}")


if __name__ == "__main__":
    main()
