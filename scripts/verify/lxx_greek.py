#!/usr/bin/env python3
"""Check content/original/grcbrent against eBible's raw USFX in sources/ebible-grcbrent/, verse by verse (standard library only).

    python3 scripts/verify/lxx_greek.py            exit 1 on any failure; prints the numbers
    python3 scripts/verify/lxx_greek.py --report   also prints every chapter that differs from the English Brenton

The raw file is read here with regular expressions, not with the importer's XML reader.

1. publisher: 52 books (36 Old Testament and 16 others) and 22,561 `<v>` elements in the 36 Old Testament books (the figure
   eBible's catalogue gives, docs/BIBLES.md); the zip is the SHA-256 pinned in config/sources.d/LANG-02.json.
2. conservation: every raw verse, placed by import_brenton.place() as the English Brenton is placed, is found in order inside
   the built verse, every built verse is exactly the raw verses placed in it joined by one space, and every raw word outside
   titles is in the built text (the opening sentence of Lamentations is the only text outside a verse that is kept).
3. labels: labels.json is the Greek number of every verse whose number changed, recomputed from the raw file.
4. words: no verse has a Latin letter or a digit; every verse is in NFC.
5. named places: Ecclesiastes, Nehemiah, Daniel and Esther are present; raw Exodus 20:13 reads "Οὐ μοιχεύσεις" (the Greek
   order of the commandments; on the site it is verse 14, labelled 20:13).
6. against the English Brenton (content/bible/brenton, from eBible's englxxup): the raw files have the same chapters and verse
   labels; every chapter of the Greek is a chapter of the English one; the chapters whose verse numbers differ are those listed
   in config/verify/lxx_greek.json, each with its cause; for every verse in both, the Greek number kept as label is the one
   the English text has (except the listed ones). Psalms and Jeremiah: verse counts per chapter.
"""
import hashlib
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import import_brenton as ib  # noqa: E402
import versify  # noqa: E402
from canon import USFM_TO_OSIS  # noqa: E402

RAW = ROOT / "sources" / "ebible-grcbrent" / "grcbrent_usfx.xml"
ZIP = ROOT / "sources" / "ebible-grcbrent" / "grcbrent_usfx.zip"
OUT = ROOT / "content" / "original" / "grcbrent"
ENGLISH = ROOT / "content" / "bible" / "brenton"
ENGLISH_RAW = ROOT / "sources" / "brenton"
CONFIG = ROOT / "config" / "verify" / "lxx_greek.json"
HEADING = re.compile(r'<(?:toc|h|id)\b[^>]*>.*?</(?:toc|h|id)>|<(?:p|s)\b[^>]*(?:sfm|style)="(?:mt|is|s)"[^>]*>.*?</(?:p|s)>', re.S)
PUBLISHER = {"books": 52, "ot_books": 36, "ot_verses": 22561}


def raw_books(text):
    """[(USFM id, [(chapter, label, text)], words outside verses and titles)] read with regular expressions."""
    out = []
    for code, body in re.findall(r'<book id="(\w+)">(.*?)</book>', text, re.S):
        body = HEADING.sub(" ", body)
        verses, chap, cur, loose = [], 0, None, []
        for m in re.finditer(r'<c id="(\d+)"\s*/>|<v id="([^"]+)"[^>]*/>|<(ve)\s*/>|<[^>]+>|([^<]+)', body):
            if m[1]:
                chap, cur = int(m[1]), None
            elif m[2]:
                cur = [chap, m[2], ""]
                verses.append(cur)
            elif m[3]:
                cur = None
            elif m[4]:
                s = html.unescape(m[4])
                if cur is not None:
                    cur[2] += s
                elif s.strip():
                    loose.append(s)
        norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
        out.append((code, [(c, lab, norm(t)) for c, lab, t in verses if norm(t)], [norm(x) for x in loose]))
    return out


def english_raw():
    return {usfm: [(c, lab) for c, lab, _ in v] for usfm, v in (ib.parse(f) for f in sorted(ENGLISH_RAW.glob("*.usfm"))) if usfm != "INT"}


def tagged(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    return {(b["osisID"], c["n"], v["n"]): v["t"] for b in d["books"] for c in b["chapters"] for v in c["verses"]}


def main(report=False):
    bad = []

    def fail(msg):
        bad.append(msg)
        print("FAIL", msg)

    text = RAW.read_text(encoding="utf-8-sig")
    books = raw_books(text)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    pinned = json.loads((ROOT / "config" / "sources.d" / "LANG-02.json").read_text(encoding="utf-8"))["repos"]["ebible-grcbrent"]["ref"]
    if hashlib.sha256(ZIP.read_bytes()).hexdigest() != pinned:
        fail("the zip in sources/ebible-grcbrent is not the pinned file")

    # 1. publisher
    ot = [b for b in re.findall(r'<book id="(\w+)">(.*?)</book>', text, re.S)][:PUBLISHER["ot_books"]]
    ot_verses = sum(len(re.findall(r'<v id="', body)) for _, body in ot)
    total_v = len(re.findall(r'<v id="', text))
    print(f"publisher: {len(books)} books ({PUBLISHER['ot_books']} Old Testament: {ot[0][0]} to {ot[-1][0]}), {ot_verses:,} v in the Old Testament books, {total_v:,} v in all")
    if len(books) != PUBLISHER["books"] or ot_verses != PUBLISHER["ot_verses"] or ot[-1][0] != "MAL":
        fail(f"publisher counts differ: {len(books)} books, {ot_verses} Old Testament verses")

    built = tagged(OUT / "text.generated.json")
    labels = json.loads((OUT / "labels.json").read_text(encoding="utf-8"))
    moves = versify.table("lxx")

    # 2 and 3. conservation and labels
    expect, own, rawwords, loose_kept = {}, {}, 0, []
    for usfm, verses, loose in books:
        book = USFM_TO_OSIS.get(usfm)
        if not book:
            fail(f"book id {usfm} is not known")
            continue
        pro = ib.prologue(usfm, [(c, lab) for c, lab, _ in verses])
        # text outside a verse that is not a title: only the opening of Lamentations 1 (it goes in front of the next verse)
        lead = " ".join(loose)
        if loose:
            loose_kept.append((usfm, lead[:40]))
        for i, (c, lab, t) in enumerate(verses):
            if i == 0 and lead:
                t = lead + " " + t
            rawwords += len(t.split())
            key = ib.place(moves, usfm, book, c, int(re.match(r"\d+", lab)[0]), pro.get((c, lab)))
            expect.setdefault(key, []).append(t)
            own.setdefault(key, []).append((c, lab))
    if [u for u, _ in loose_kept] != ["LAM"]:
        fail(f"text outside verses that is not a title: {loose_kept}")
    builtwords = sum(len(t.split()) for t in built.values())
    wrong = [k for k in set(expect) | set(built) if " ".join(expect.get(k, [])) != built.get(k)]
    print(f"conservation: {len(expect):,} verses expected, {len(built):,} built, {len(wrong)} differ; {rawwords:,} raw words, {builtwords:,} built")
    if wrong or rawwords != builtwords:
        fail(f"verse text differs from the raw file: {sorted(wrong)[:5]}")
    want = {}
    for (b, c, v), refs in own.items():
        nums = [(rc, int(re.match(r"\d+", rl)[0])) for rc, rl in refs]
        if set(nums) != {(c, v)} or any(rl != str(v) for _, rl in refs):
            f, z = refs[0], refs[-1]
            lab = f"{f[0]}:{f[1]}" + ("" if z == f else f"–{z[1]}" if z[0] == f[0] else f"–{z[0]}:{z[1]}")
            want[f"{b}.{c}.{v}"] = lab
    print(f"labels: {len(labels):,} in labels.json, {len(want):,} recomputed")
    if want != labels:
        fail(f"labels differ: {sorted(set(want.items()) ^ set(labels.items()))[:5]}")

    # 4. letters, digits, normalisation
    latin = [k for k, t in built.items() if re.search(r"[A-Za-z0-9]", t)]
    nfc = [k for k, t in built.items() if not unicodedata.is_normalized("NFC", t)]
    print(f"words: {len(latin)} verses with a Latin letter or digit, {len(nfc)} not in NFC")
    if latin or nfc:
        fail(f"Latin letters, digits or non-NFC text in {latin[:5] + nfc[:5]}")

    # 5. named places
    chapters = {}
    for (b, c, v) in built:
        chapters.setdefault(b, set()).add(c)
    for b, n in (("Eccl", 12), ("Neh", 13), ("Dan", 12), ("Esth", 10), ("Ps", 150), ("Jer", 52)):
        if max(chapters.get(b, {0})) != n or len(chapters.get(b, ())) != n:
            fail(f"{b} should have chapters 1 to {n}: {sorted(chapters.get(b, ()))[:3]}")
    raw_exod = next(v for u, v, _ in books if u == "EXO")
    r1320 = next(t for c, lab, t in raw_exod if (c, lab) == (20, "13"))
    here = next(k for k, lab in labels.items() if k.startswith("Exod.20.") and lab == "20:13")
    print(f"named places: Eccl, Neh, Dan, Esth, Ps 150 chapters, Jer 52 chapters present; raw Exod 20:13 = {r1320!r}, built as {here}")
    if r1320 != "Οὐ μοιχεύσεις." or built[tuple([here.split(".")[0], 20, int(here.split(".")[2])])] != r1320:
        fail("raw Exodus 20:13 is not 'Οὐ μοιχεύσεις.' or is not built where the label says")

    # 6. against the English Brenton
    eng = tagged(ENGLISH / "text.json")
    elabels = json.loads((ENGLISH / "labels.json").read_text(encoding="utf-8"))
    graw, eraw = {u: [(c, lab) for c, lab, _ in v] for u, v, _ in books}, english_raw()
    same_raw = sorted(u for u in graw if graw[u] == eraw.get(u))
    print(f"raw labels: {len(same_raw)} of {len(graw)} books have the same chapters and verse labels as the English raw file; "
          f"the others: {', '.join(sorted(set(graw) - set(same_raw)))}")
    gch, ech = {(b, c) for b, c, _ in built}, {(b, c) for b, c, _ in eng}
    if gch - ech:
        fail(f"chapters the English Brenton does not have: {sorted(gch - ech)[:5]}")
    differ = {}
    for ch in sorted(gch & ech):
        g = {v for b, c, v in built if (b, c) == ch}
        e = {v for b, c, v in eng if (b, c) == ch}
        if g != e:
            differ[f"{ch[0]}.{ch[1]}"] = {"greek_only": sorted(g - e), "english_only": sorted(e - g)}
    listed = config["chapters"]
    for k, d in differ.items():
        if k not in listed or listed[k]["greek_only"] != d["greek_only"] or listed[k]["english_only"] != d["english_only"]:
            fail(f"{k} differs from the English Brenton and is not listed as it is: {d}")
        if report:
            print("  ", k, d, listed.get(k, {}).get("cause", ""))
    for k in listed:
        if k not in differ and k.split(".")[0] + "." + k.split(".")[1] not in differ:
            fail(f"{k} is listed in config/verify/lxx_greek.json but no longer differs")
    english_only_chapters = sorted(ech - gch)
    if [f"{b}.{c}" for b, c in english_only_chapters] != config["english_only_chapters"]:
        fail(f"chapters only in the English Brenton: {english_only_chapters}")
    common = [k for k in built if k in eng]
    same = sum(1 for k in common if labels.get(".".join(map(str, k))) == elabels.get(".".join(map(str, k))))
    odd = [k for k in common if labels.get(".".join(map(str, k))) != elabels.get(".".join(map(str, k)))]
    unexplained = [k for k in odd if ".".join(map(str, k)) not in config["labels"]]
    print(f"English Brenton: {len(gch & ech)} of {len(gch)} Greek chapters are in the English; {len(differ)} of them have other verse numbers "
          f"({sum(len(d['greek_only']) for d in differ.values())} verses only in the Greek, {sum(len(d['english_only']) for d in differ.values())} only in the English, "
          f"{len(english_only_chapters)} English chapter only: Prov 30); {len(common):,} verses in both, {same:,} with the same Greek label, "
          f"{len(odd)} with another ({len(unexplained)} unexplained)")
    if unexplained:
        fail(f"labels that differ from the English Brenton and are not listed: {unexplained[:5]}")
    kjv = versify.kjv_counts()
    for b in ("Ps", "Jer"):
        have = {c: sum(1 for (bb, cc, v) in built if (bb, cc) == (b, c)) for c in chapters[b]}
        eq = sum(1 for c, n in have.items() if n == kjv.get((b, c)))
        eeng = sum(1 for c, n in have.items() if n == sum(1 for (bb, cc, v) in eng if (bb, cc) == (b, c)))
        print(f"{b}: {len(have)} chapters; verse count equals the KJV in {eq}, equals the English Brenton in {eeng}")
        if eeng != len(have) and b == "Jer":
            fail(f"{b}: counts differ from the English Brenton")
    print("lxx_greek:", "OK" if not bad else f"{len(bad)} failure(s)")
    return len(bad)


if __name__ == "__main__":
    sys.exit(1 if main("--report" in sys.argv) else 0)
