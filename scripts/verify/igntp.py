#!/usr/bin/env python3
"""Check content/manuscript/igntp-transcriptions/ against the raw files, read a second time by another route.

The raw XML is read here as a stream of tags, not with the importer's code. For every manuscript and verse it compares
the Greek letters in order, and the number of uncertain letters, supplied stretches, gaps and corrections.
"""
import collections
import json
import lzma
import re
import sys
import tarfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "igntp"
OUT = ROOT / "content" / "manuscript" / "igntp-transcriptions" / "readings"
TOKEN = re.compile(r"<!--.*?-->|<(/?)([A-Za-z]+)([^>]*?)(/?)>|([^<]+)", re.S)
NOT_TEXT = {"note", "fw", "num"}


def greek(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if "\u0370" <= c <= "\u03ff" and c.isalpha())


def source(book, shown_sigla):
    """{(siglum, "c.v"): [[letters, counts]]} for the manuscripts that are shown."""
    out = collections.defaultdict(list)
    with tarfile.open(RAW / f"{book}.tar.xz") as t:
        for member in t:
            sig = re.sub(r"^(NT_GRC_|14_)|(_\w+)?\.xml$", "", member.name)
            if sig not in shown_sigla:
                continue
            text = t.extractfile(member).read().decode("utf-8")
            previous = None
            for attrs, body in re.findall(r"<ab\b([^>]*)(?<!/)>(.*?)</ab>", text, re.S):
                n = re.search(r'\bn="(?:\w+\.|B\d+K)(\d+)[.V](\d+)"', attrs)
                if not n:
                    continue
                letters, count, hidden = [], collections.Counter(), []
                for close, tag, a, empty, chars in TOKEN.findall(body):
                    if chars:
                        if not hidden:
                            letters.append(chars)
                            if count["_unclear"]:
                                count["dots"] += sum(not c.isspace() for c in chars)
                        continue
                    if not tag:
                        continue
                    if close:
                        if hidden and hidden[-1] == tag:
                            hidden.pop()
                        elif tag == "unclear" and not hidden:
                            count["_unclear"] -= 1
                        continue
                    if hidden:
                        if not empty and tag == hidden[-1]:
                            hidden.append(tag)
                    elif tag in NOT_TEXT or (tag == "ex" and re.search(r'rend="\s*[¯‾̅ϗ]', a)):
                        if not empty:
                            hidden.append(tag)
                            if tag == "ex" and "ϗ" in a:  # shown as the scribe's sign for "kai"
                                letters.append("ϗ")
                    elif tag in ("gap", "supplied", "app"):
                        count[tag] += 1
                    elif tag == "unclear" and not empty:
                        count["_unclear"] += 1
                count.pop("_unclear", None)
                word = greek("".join(letters))
                if not word:
                    continue
                key = (sig, f"{int(n[1])}.{int(n[2])}")
                adjoining, previous = previous == key, key
                if 'part="F"' in attrs and adjoining:
                    out[key][-1][0] += word
                    out[key][-1][1] += count
                else:
                    out[key].append([word, count])
    return out


def main():
    problems, total = [], collections.Counter()
    for f in sorted(OUT.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        shown = collections.defaultdict(list)
        for ref, rows in data.items():
            for sig, text in ((s, t) for sigla, t in rows for s in sigla.split(", ")):
                plain = re.sub(r"(?:or, |in the commentary, )?(?:first hand|first corrector|second corrector|third corrector|corrector\w*): |nothing(?=[;⟩])", "", text)
                got = collections.Counter(app=text.count("⟨"), dots=text.count("\u0323"), supplied=text.count("["), gap=text.count("⋯"))
                shown[sig, ref].append([greek(plain), +got])
        src = source(f.stem, {s for s, _ in shown})
        for key in sorted(set(src) | set(shown)):
            a, b = src.get(key, []), shown.get(key, [])
            if len(a) != len(b):
                problems.append(f"{f.stem} {key}: {len(a)} in the source, {len(b)} shown")
                continue
            for (letters, count), (letters2, count2) in zip(a, b):
                if letters != letters2:
                    problems.append(f"{f.stem} {key}: letters differ: {letters[:40]} / {letters2[:40]}")
                elif +count != count2:
                    problems.append(f"{f.stem} {key}: signs differ: {dict(+count)} / {dict(count2)}")
                total.update(count)
                total["readings"] += 1
                total["letters"] += len(letters)
    print(dict(total))
    print(f"{len(problems)} problems")
    print("\n".join(problems[:25]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
