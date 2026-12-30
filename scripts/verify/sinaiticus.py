#!/usr/bin/env python3
"""Check content/manuscript/codex-sinaiticus-text/ against the raw transcription, read a second time by another route.

The raw file is read here as a stream of tags, not with the importer's code. For every verse imported it compares the
letters, the number of uncertain letters, supplied stretches, gaps and corrections, and every word of the text.
"""
import collections
import gzip
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "codex-sinaiticus" / "sinaiticus_full_v195.xml.gz"
OUT = ROOT / "content" / "manuscript" / "codex-sinaiticus-text" / "readings"
TAG = re.compile(r"<(/?)([A-Za-z]+)([^>]*?)(/?)>|([^<]+)")
NOT_BOOKS = {"FRAG", "BARN", "HERM"}
NT = set("MATT MARK LUKE JOHN ROM 1COR 2COR GAL EPH PHIL COL 1THESS 2THESS 1TIM 2TIM TITUS PHLM HEB ACTS JAS 1PET 2PET "
         "1JOHN 2JOHN 3JOHN JUDE REV".split())


def greek(s):
    """The Greek letters of a string, without accents or other marks."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if "\u0370" <= c <= "\u03ff" and c.isalpha())


def source():
    """{verse id: what the raw file holds}, for the books that are imported."""
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8")
    verses = {}
    for m in re.finditer(r'<ab\b[^>]*xml:id="(V-B\d+K\d+V\w+?-\d+-(\w+)(?:-\w+)?)"[^>]*?(?<!/)>(.*?)</ab>', text, re.S):
        ident, code, body = m.groups()
        if code in NOT_BOOKS or code in NT:
            continue
        found = collections.Counter()
        # take out what is not shown: page and column marks, the margins and the notes (which may stand inside one another)
        body = re.sub(r'<(?:pb|cb|handShift)\b[^>]*/>|<seg\b[^>]*type="margin"[^>]*/>', "", body)
        body = re.sub(r'<seg\b[^>]*type="margin"[^>]*(?<!/)>.*?</seg>', "", body, flags=re.S)
        body = re.sub(r"<note\b[^>]*/>", "", body)
        count = 1
        while count:
            body, count = re.subn(r"<note\b[^>]*>(?:(?!<note\b).)*?</note>", "", body, flags=re.S)
        # a word divided between two lines is one word, and inside one <w> a new line never parts the letters
        body = re.sub(r'\s*(<lb\b[^>]*break="no"[^>]*/>)\s*(?=<w n="\d+-2")', r"\1", body)
        body = re.sub(r"<w\b[^>]*(?<!/)>.*?</w>", lambda w: re.sub(r"\s*(<lb\b[^>]*/>)\s*", r"\1", w[0]), body, flags=re.S)
        # a word the file writes in two halves (n="16-1", "16-2") with a mark between them
        body = re.sub(r'</w>(\s*<pc\b[^>]*>[^<]*</pc>\s*<lb\b[^>]*/>)<w n="\d+-2"[^>]*>', r"\1", body)
        letters, words, stack, word = [], [], [], None
        for close, tag, attrs, empty, chars in TAG.findall(body):
            hidden = any(h for _, h in stack)
            if chars:
                if not hidden:
                    chars = html.unescape(chars)
                    letters.append(chars)
                    if word is not None:
                        word.append(chars)
                    if any(t == "unclear" for t, _ in stack):
                        found["dots"] += sum(not c.isspace() for c in chars)
                continue
            if close:
                name, was_hidden = stack.pop()
                if name != tag:
                    raise SystemExit(f"{ident}: tags do not nest")
                if tag == "w" and word is not None and not was_hidden:
                    words.extend(greek(x) for x in "".join(word).split())
                    word = None
                continue
            hide = (tag == "note" or (tag == "seg" and 'type="margin"' in attrs)
                    or (tag == "ex" and re.search(r'rend="[¯ϗ]"', attrs)))
            if not hidden and not hide:
                if tag == "supplied":
                    found["supplied"] += 1
                elif tag == "gap":
                    found["gaps"] += 1
                elif tag == "app":
                    found["corrections"] += 1
                elif tag == "w" and not empty:
                    word = []
                elif tag == "ex" and "rend=" in attrs:
                    raise SystemExit(f"{ident}: unknown abbreviation")
            if not hidden and hide and tag == "ex":
                sign = re.search(r'rend="(.)"', attrs)[1]
                letters.append(sign)
                if word is not None:
                    word.append(sign)
            if not empty:
                stack.append((tag, hide))
        verses[ident] = (code, greek("".join(letters)), found, [w for w in words if w])
    return verses


def main():
    src = source()
    sys.path.insert(0, str(ROOT / "scripts"))
    shown = [r for f in sorted(OUT.glob("*.json")) for vs in json.loads(f.read_text(encoding="utf-8")).values() for _, r in vs]
    pool = collections.defaultdict(list)
    for r in shown:
        plain = re.sub(r"first hand: |corrector[^:⟨⟩;]*: |unnamed corrector: |(?<=[⟨ ])[A-Za-z0-9*]+: |nothing(?=[;⟩])", "", r)
        pool[greek(plain)].append((r, plain))
    problems, total = [], collections.Counter()
    for ident, (code, letters, found, words) in src.items():
        if not letters and not found["gaps"]:
            continue
        if not pool.get(letters):
            problems.append(f"{ident}: no imported verse has these letters")
            continue
        r, plain = pool[letters].pop(0)
        got = collections.Counter(dots=r.count("\u0323"), supplied=r.count("["), gaps=r.count("⋯"), corrections=r.count("⟨"))
        for k in ("dots", "supplied", "gaps", "corrections"):
            if got[k] != found[k]:
                problems.append(f"{ident}: {k}: {found[k]} in the source, {got[k]} shown")
            total[k] += found[k]
        tokens = collections.Counter(greek(t) for t in re.split(r"[\s⟨⟩;]+", plain))
        missing = collections.Counter(words) - tokens
        if missing:
            problems.append(f"{ident}: words not shown whole: {list(missing)[:4]}")
        total["verses"] += 1
        total["letters"] += len(letters)
        total["words"] += len(words)
    left = sum(map(len, pool.values()))
    if left:
        problems.append(f"{left} imported verses match no verse of the source")
    print(dict(total))
    print(f"{len(problems)} problems")
    print("\n".join(problems[:40]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
