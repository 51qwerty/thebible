#!/usr/bin/env python3
"""Check content/lexicon/lsj and the Ancient Greek word list against their raw sources, and measure what they add.

    python3 scripts/verify/lsj.py          # entry counts and text checks, then the coverage of Josephus and the Fathers
    python3 scripts/verify/lsj.py --quick  # without the coverage

1. Entries: a plain text scan of each raw XML file (not the XML parser the importer uses) counts the <entryFree> tags and
   reads their key attributes; both must equal the entries and headwords in content/lexicon/lsj, file by file.
2. Beta code: the importer's converter is checked on pairs written out by hand, and no ASCII beta-code letters may be left
   in a Greek headword.
3. Folding: accents, breathings, capitals and the three sigmas fold to one key (Python here; the same pairs are in
   tests/wordlookup.test.mjs for fold.js).
4. Coverage: the share of the words of the Greek text of Josephus and the Apostolic Fathers that lead to an answer, before
   (forms that also occur in the Greek New Testament, the only Greek data the site had) and after (LSJ, directly or through the
   lemma that Wiktionary gives for the form, or Wiktionary's own entry).
"""
import collections
import gzip
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lsj  # noqa: E402
from lang_rules import fold  # noqa: E402

GREEK = re.compile("[\u0370-\u03ff\u1f00-\u1fff]")  # a word counts only if it is written in Greek letters (the files also hold markers)
PAIRS = {"lo/gos": "λόγος", "*)aqhnai/wn": "Ἀθηναίων", "*(/omhron": "Ὅμηρον", "tw=|d'": "τῷδ’", "ei)s": "εἰς", "o(/ti": "ὅτι",
         "a)lla\\": "ἀλλὰ", "ai)gupti/ois": "αἰγυπτίοις", "yuxh/": "ψυχή", "*s": "Σ", "s1": "σ", "ou)rano/s": "οὐρανός",
         "pa/ntes": "πάντες", "ta_": "τᾱ", "*a)/lfa": "Ἄλφα", "i)/dia": "ἴδια", "ui(o/s": "υἱός", "qeo/s": "θεός", "pneu=ma": "πνεῦμα"}
FOLD = [("Λόγος", "λογοσ"), ("λόγοσ", "λογοσ"), ("ΛΌΓΟΣ", "λογοσ"), ("λόγος", "λογοσ"), ("ὁ", "ο"), ("Ἀθηναίων", "αθηναιων"),
        ("τῷδ’", "τωδ"), ("ἀλλʼ", "αλλ"), ("πᾶσιϲ", "πασισ"), ("πᾶσις", "πασισ"), ("ἔστιν", "εστιν"), ("ᾅδης", "αδησ")]


def check(ok, what, ERR):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        ERR.append(what)


def entries(ERR):
    rows = json.loads(gzip.decompress((ROOT / "content/lexicon/lsj/dictionary.json.gz").read_bytes()))
    heads, at, total = [h for h, _, _ in rows], 0, 0
    for name in lsj.XML:
        raw = lsj.read(name).decode("utf-8")
        keys = [re.sub(r"\d+$", "", html.unescape(k)) for k in re.findall(r'<entryFree\b[^>]*?\bkey="([^"]*)"', raw)]
        n = len(re.findall(r"<entryFree\b", raw))
        same = [lsj.beta(k) for k in keys] == heads[at:at + n]
        at += n
        total += n
        check(n == len(keys) and same, f"{name}: {n} entries, headwords equal in order", ERR)
    check(total == len(rows), f"all files: {total} entries in the source, {len(rows)} in content/lexicon/lsj", ERR)
    ascii_left = [h for h in heads if re.search(r"[A-Za-z]", h)]
    print(f"      {len(ascii_left)} headwords with a Latin letter left, e.g. {ascii_left[:6]}")
    check(len(ascii_left) < 100, "fewer than 100 headwords keep a Latin letter (source keys that are not beta code)", ERR)
    check(all(t.strip() for _, t, _ in rows), "no entry has empty text", ERR)
    check(not any("\x00" in t for _, t, _ in rows), "no layout marker left in the text", ERR)
    return rows


def coverage():
    sys.path.insert(0, str(ROOT / "scripts"))
    import wiktionary
    rows = json.loads(gzip.decompress((ROOT / "content/lexicon/lsj/dictionary.json.gz").read_bytes()))
    lsj_keys = {fold(h, "grc") for h, _, _ in rows}
    words = json.loads(gzip.decompress((ROOT / "content/wordlist/wiktionary-grc/words.json.gz").read_bytes()))
    ent, links = words["e"], words["f"]
    nt = set()
    for kind in ("original",):
        for meta in sorted((ROOT / "content" / kind).glob("*/meta.json")):
            m = json.loads(meta.read_text(encoding="utf-8"))
            if m.get("lang") == "grc" and m["id"] in ("nestle1904", "sblgnt"):
                for f in meta.parent.rglob("*.json*"):
                    if f != meta:
                        data = f.read_bytes()
                        for s in wiktionary.strings(json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)):
                            nt.update(k for k in (fold(w, "grc") for w in wiktionary.WORD.findall(unicodedata.normalize("NFC", s))) if GREEK.search(k))
    result = {}
    for group in ("josephus", "apostolic-fathers"):
        tokens = collections.Counter()
        for f in sorted((ROOT / "content/background" / group).glob("*.grc.json")):
            for s in wiktionary.strings(json.loads(f.read_text(encoding="utf-8")).get("books", [])):
                tokens.update(k for k in (fold(w, "grc") for w in wiktionary.WORD.findall(unicodedata.normalize("NFC", s))) if GREEK.search(k))
        result[group] = tokens
    both = result["josephus"] + result["apostolic-fathers"]

    def answered(k):
        lemmas = links.get(k, [])
        return k in lsj_keys or any(x in lsj_keys for x in lemmas)

    def table(tokens, label):
        run, distinct = sum(tokens.values()), len(tokens)
        rows = {"before: forms in the New Testament": lambda k: k in nt,
                "after: LSJ, directly or through a lemma": answered,
                "after: LSJ or Wiktionary's own entry": lambda k: answered(k) or k in ent or bool(links.get(k)),
                "after, with the New Testament forms and Strong's": lambda k: answered(k) or k in ent or bool(links.get(k)) or k in nt}
        print(f"\n{label}: {run} running words, {distinct} distinct")
        for name, test in rows.items():
            r = sum(n for k, n in tokens.items() if test(k))
            d = sum(1 for k in tokens if test(k))
            print(f"  {name:55s} running {r * 100 / run:5.1f}%   distinct {d * 100 / distinct:5.1f}%")

    table(result["josephus"], "Josephus (Greek)")
    table(result["apostolic-fathers"], "Apostolic Fathers (Greek)")
    table(both, "Both together")
    print(f"\n({len(lsj_keys)} LSJ keys, {len(ent)} Wiktionary Ancient Greek headwords, {len(links)} forms with a lemma)")


def main():
    ERR = []
    for beta_code, want in PAIRS.items():
        check(lsj.beta(beta_code) == want, f"beta {beta_code!r} -> {want!r}", ERR)
    for word, key in FOLD:
        check(fold(word, "grc") == key, f"fold {word!r} -> {key!r}", ERR)
    entries(ERR)
    if "--quick" not in sys.argv:
        coverage()
    if ERR:
        sys.exit(f"{len(ERR)} check(s) failed")


if __name__ == "__main__":
    main()
