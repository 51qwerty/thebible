#!/usr/bin/env python3
"""Verse-text duplicate checker (DUP-01). Run it before importing a Bible that might repeat a loaded one.

    python3 scripts/verify/duplicates.py CANDIDATE [--format F] [--versification S] [--against id,id] [--top N]
    python3 scripts/verify/duplicates.py --loaded [id,id,...]     every loaded Bible against every other (self-test)

CANDIDATE is any file the importers read: USFX, Zefania or OSIS XML, a scrollmapper JSON file, a content file
(`text.json`, `text.generated.json`), or with --format a directory format (fordham-json, freebible-json, morphhb).

Both sides are put in English verse numbering with the site's own converter (`versify.to_english`), using the
loaded text's `versification` and the one given by --versification for the candidate. A verse is then folded: Unicode
NFKC, case folded, and everything that is not a letter, digit or combining mark dropped (white space, punctuation,
brackets, dashes, quote marks). Verses are equal when the folded strings are equal; near when they are not equal but
their folded text is at least 95% alike (difflib ratio). The --loaded run looks for near verses only in pairs
that are at least 5% equal, for speed.

Figures, for each loaded Bible: `equal` / `near` are counts of the candidate's non-empty verses; `share` is
equal / candidate verses (a candidate verse the other text lacks counts as not equal); `overlap` is the share among the
verses both texts have; `cover` is the part of the candidate's verses the other text has.

Verdict (the threshold is OPEN_BIBLE.md, "Check each import", step 5):
  DUPLICATE  share >= 98%: the same text. Skip it, or record the figure in `note`.
  SUBSET     overlap >= 98% over 100 or more verses but share is lower: one text is part of the other.
  NEAR       (equal + near) / candidate >= 90%: probably the same edition with spelling or markup changes. Review by hand.
  distinct   anything lower.
"""
import argparse
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
import convert  # noqa: E402
import versify  # noqa: E402

DUPLICATE, NEAR_SHARE, NEAR_RATIO, SUBSET_MIN = 0.98, 0.90, 0.95, 100
CONTENT = ROOT / "content" / "bible"


# ---- reading -------------------------------------------------------------------------------------------------------
def _num(s):
    m = re.search(r"\d+", s)
    return int(m.group()) if m else 0


def lists_from_json(data):
    """{book: [chapter [verse text or None]]} from a content file (tagged-1, or OSIS verse JSON), as build.read_text does."""
    out = {}
    for b in data["books"]:
        chapters = []
        for ch in b["chapters"]:
            verses = []
            if "content" in ch:
                n = _num(ch["osisID"].split(".")[1])
                for it in ch["content"]:
                    if it.get("type") == "verse":
                        vn = _num(it["osisID"].split(".")[2])
                        verses.extend([None] * (vn - len(verses)))
                        verses[vn - 1] = it["text"].strip()
            else:
                n = ch["n"]
                for v in ch["verses"]:
                    verses.extend([None] * (v["n"] - len(verses)))
                    verses[v["n"] - 1] = convert.render(v["w"]) if "w" in v else v["t"]
            if n < 1:
                continue  # a chapter 0 (the Sirach prologue in brenton) is outside the numbering compared here
            chapters.extend([[]] * (n - len(chapters)))
            chapters[n - 1] = verses
        out[b["osisID"]] = chapters
    return out


def read_candidate(path, fmt=None):
    """The candidate's books as {book: [chapters [verses]]}, in the file's own numbering."""
    path = Path(path)
    if path.is_dir():
        fn = {"fordham-json": convert.fordham_to_tagged, "freebible-json": convert.freebible_to_tagged,
              "morphhb": convert.morphhb_to_tagged}.get(fmt)
        if not fn:
            sys.exit(f"{path} is a folder: give --format fordham-json, freebible-json or morphhb")
        return lists_from_json(fn(path))
    head = path.read_bytes()[:4096].decode("utf-8", "ignore").lstrip("﻿ \r\n\t")
    if fmt in ("usfx", "zefania", "osis") or head.startswith("<"):
        return lists_from_json(convert.convert_bible(path, fmt if fmt in ("usfx", "zefania", "osis") else None)[0])
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict) and data.get("books") and "name" in data["books"][0]:
        return lists_from_json(convert.scrollmapper_to_tagged(path))
    if isinstance(data, dict) and data.get("books") and "osisID" in data["books"][0]:
        return lists_from_json(data)
    sys.exit(f"{path}: not a format the importers read")


def flatten(books):
    return {(b, c, v): t for b, chs in books.items() for c, vs in enumerate(chs, 1) for v, t in enumerate(vs, 1)
            if isinstance(t, str) and any(ch.isalnum() for ch in t)}


def english(books, scheme, text_id=None):
    if scheme:
        books = versify.to_english(books, scheme, versify.overrides_for(text_id or "", books))[0]
    return flatten(books)


def loaded(ids=None):
    """{id: {(book, chapter, verse): text}} of the Bibles in content/bible, in English numbering."""
    out = {}
    for d in sorted(CONTENT.iterdir()):
        f = next((d / n for n in ("text.json", "text.generated.json") if (d / n).exists()), None)
        if not f or (ids and d.name not in ids):
            continue
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        out[d.name] = english(lists_from_json(json.loads(f.read_text(encoding="utf-8"))), meta.get("versification"), d.name)
    missing = set(ids or ()) - set(out)
    if missing:
        sys.exit(f"not loaded: {', '.join(sorted(missing))}")
    return out


# ---- comparing -----------------------------------------------------------------------------------------------------
def fold(s):
    s = unicodedata.normalize("NFKC", s).casefold()
    return "".join(ch for ch in unicodedata.normalize("NFC", s) if ch.isalnum() or unicodedata.category(ch)[0] == "M")


def folded(verses):
    return {k: f for k, t in verses.items() if (f := fold(t))}


def alike(a, b):
    """True when two folded verses are at least NEAR_RATIO alike."""
    if abs(len(a) - len(b)) > 0.1 * max(len(a), len(b)):
        return False
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return m.real_quick_ratio() >= NEAR_RATIO and m.quick_ratio() >= NEAR_RATIO and m.ratio() >= NEAR_RATIO


def compare(cand, other, near=True, near_min_equal=0.0):
    """Compare two folded {ref: text} maps. Returns the figures for one pair. Near verses are only looked for when at
    least `near_min_equal` of the candidate's verses are equal (a speed gate for the all-pairs run)."""
    n = len(cand)
    shared = [k for k in cand if k in other]
    equal = sum(cand[k] == other[k] for k in shared)
    near = near and equal >= near_min_equal * n
    close = sum(1 for k in shared if near and cand[k] != other[k] and alike(cand[k], other[k]))
    over = len(shared)
    r = {"verses": n, "overlap": over, "equal": equal, "near": close,
         "share": equal / n if n else 0.0, "overlap_share": equal / over if over else 0.0,
         "near_share": (equal + close) / n if n else 0.0, "cover": over / n if n else 0.0}
    r["verdict"] = verdict(r)
    return r


def verdict(r):
    if r["share"] >= DUPLICATE:
        return "DUPLICATE"
    if r["overlap"] >= SUBSET_MIN and r["overlap_share"] >= DUPLICATE:
        return "SUBSET"
    if r["near_share"] >= NEAR_SHARE:
        return "NEAR"
    return "distinct"


def check(cand_verses, library, near=True, skip=None):
    """Compare a candidate ({ref: text}, English numbering) with each text of `library`; best match first."""
    cand = folded(cand_verses)
    rows = []
    for tid, verses in library.items():
        if tid == skip:
            continue
        rows.append({"id": tid, **compare(cand, folded(verses), near)})
    return sorted(rows, key=lambda r: (-r["near_share"], -r["share"], r["id"]))


def table(rows, top=10):
    out = [f"{'loaded text':16}{'verses':>8}{'overlap':>9}{'equal':>8}{'near':>7}{'share':>8}{'overlap%':>9}{'cover':>7}  verdict"]
    for r in rows[:top]:
        out.append(f"{r['id']:16}{r['verses']:8}{r['overlap']:9}{r['equal']:8}{r['near']:7}{r['share']:8.1%}"
                   f"{r['overlap_share']:9.1%}{r['cover']:7.0%}  {r['verdict']}")
    return "\n".join(out)


def loaded_pairs(ids=None, near=True):
    lib = loaded(ids)
    fl = {k: folded(v) for k, v in lib.items()}
    rows = []
    for a in fl:
        for b in fl:
            if a < b:
                x = compare(*sorted((fl[a], fl[b]), key=len), near=near, near_min_equal=0.05)
                x["a"], x["b"] = (a, b) if len(fl[a]) <= len(fl[b]) else (b, a)
                rows.append(x)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("candidate", nargs="?")
    ap.add_argument("--format", help="usfx, zefania, osis, fordham-json, freebible-json or morphhb (default: detect)")
    ap.add_argument("--versification", help="the candidate's verse numbering: org, vul, wlc, org+vul (default: English)")
    ap.add_argument("--against", help="comma separated loaded ids (default: every loaded Bible)")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--no-near", action="store_true", help="count equal verses only (faster)")
    ap.add_argument("--loaded", nargs="?", const="", metavar="IDS", help="compare the loaded Bibles with each other")
    ap.add_argument("--min-share", type=float, default=0.5, help="with --loaded, list pairs whose near_share is at least this")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.loaded is not None:
        rows = loaded_pairs([i for i in a.loaded.split(",") if i], near=not a.no_near)
        rows = sorted((r for r in rows if r["near_share"] >= a.min_share), key=lambda r: (-r["near_share"], r["a"], r["b"]))
        if a.json:
            print(json.dumps(rows, indent=1))
        else:
            print(f"{'smaller text':16}{'other text':16}{'verses':>8}{'equal':>8}{'near':>7}{'share':>8}{'overlap%':>9}  verdict")
            for r in rows:
                print(f"{r['a']:16}{r['b']:16}{r['verses']:8}{r['equal']:8}{r['near']:7}{r['share']:8.1%}{r['overlap_share']:9.1%}  {r['verdict']}")
        return 0
    if not a.candidate:
        ap.error("give a candidate file, or --loaded")
    cand = english(read_candidate(a.candidate, a.format), a.versification)
    lib = loaded([i for i in a.against.split(",") if i] if a.against else None)
    rows = check(cand, lib, near=not a.no_near)
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        print(f"{a.candidate}: {len(cand):,} non-empty verses")
        print(table(rows, a.top))
        best = rows[0] if rows else None
        if best:
            print(f"best match: {best['id']} ({best['share']:.1%} equal, {best['near_share']:.1%} equal or near) -> {best['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
