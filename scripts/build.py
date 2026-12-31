#!/usr/bin/env python3
"""Validate content/ and build small, sharded static JSON into site/data/. Standard library only.

    python3 scripts/build.py                # build
    python3 scripts/build.py --strict       # also fail when a file exceeds --max-file-kb (used in CI)

content/<type>/<id>/meta.json describes each item; see docs/ADMIN.md.
"""
import argparse
import collections
import functools
import gzip
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

from canon import APOCRYPHA, NAMES, OT, ORDER
import checks
import connections
import cleanup
import grammar
import originals
import textnotes
import oldwords
import tags
from convert import LIMIT
from limits import inflate
from lang_rules import ES_CLOSED, ES_FORMS, candidates, fold, hebrew_roots, old_spelling
from searchindex import build as search_index
import xrefs_index
from bundle import bundle
from versify import kjv_counts, overrides_for, to_english

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
TEXT_TYPES = ("bible", "translation", "original")
TYPES = TEXT_TYPES + ("crossrefs", "parallels", "commentary", "map", "manuscript", "lexicon", "lexica", "guide", "sermon", "background", "notes", "wordlist", "people", "timeline", "syntax")
SHARD = 100
TAG = re.compile(r"<[^>]+>")
ERR, WARN = [], []
ALL = hashlib.sha1()
OUT = ROOT / "site" / "data"
PACK = False  # --pack: store the large text shards as .json.gz (see dump_packed)


def dump(path, obj, h=None):
    # book and chapter names come from data files and become file names: none may lead outside the output
    if ".." in path.parts or not path.is_relative_to(OUT):
        sys.exit(f"refusing to write outside {OUT}: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(data)
    ALL.update(data)
    if h is not None:
        h.update(data)
    return data


def dump_packed(path, obj, h=None):
    """Like dump() for a large text shard, but with --pack the file is stored gzipped as <name>.json.gz. The hashes (and so
    the ?v= of the URLs) are taken over the uncompressed JSON, so a packed and a plain build of the same content agree.
    Readers learn which form to ask for from the item's features.packed in the manifest (site/js/core/data.js)."""
    if not PACK:
        return dump(path, obj, h)
    if ".." in path.parts or not path.is_relative_to(OUT) or path.suffix != ".json":
        sys.exit(f"refusing to write: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.with_name(path.name + ".gz").write_bytes(gzip.compress(data, 9, mtime=0))
    ALL.update(data)
    if h is not None:
        h.update(data)
    return data


def clean(s):
    return re.sub(r"\s+", " ", TAG.sub("", s or "")).strip()


def num(s):
    return int(re.match(r"\d+", s).group())


def loose_json(path):
    text = path.read_text(encoding="utf-8")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


# ---- rights and provenance schema ---------------------------------------------------------------------------
# Every content item's meta.json must carry: license (what it is called), source (where it came from, in words),
# source_url (a link, when there is one), attribution (the credit line, required for CC licenses), and optionally
# "rights" to override the derived {read, copy, share, print, redistribute, conditions, line}.
RIGHT_KEYS = ("read", "copy", "share", "print", "redistribute")


def rights_for(m):
    """What a reader may do, derived from the license text unless meta.json gives its own "rights"."""
    low = (m.get("license") or "").lower()
    if isinstance(m.get("rights"), dict):
        return {"conditions": "", "line": "", **m["rights"]}
    if "links only" in low:
        return {**{k: False for k in RIGHT_KEYS}, "read": True, "conditions": "",
                "line": "Nothing is republished here. These are links to the holders' own sites; follow their terms."}
    allyes = {k: True for k in RIGHT_KEYS}
    if re.search(r"by-nc|non-commercial", low):
        return {**allyes, "redistribute": False, "conditions": "credit, non-commercial use only",
                "line": "You may read, copy, share and print this for non-commercial use if you credit it. Do not sell it or include it in a commercial product."}
    if m.get("share_alike") or "by-sa" in low:
        return {**allyes, "conditions": "credit, same license",
                "line": "You may read, copy, share, print and redistribute this if you credit it and release any adapted copy under the same license (CC BY-SA)."}
    if re.search(r"cc by", low):
        return {**allyes, "conditions": "credit",
                "line": "You may read, copy, share, print and redistribute this if you credit the source and say if you changed it (CC BY)."}
    if re.search(r"public domain|cc0", low):
        return {**allyes, "conditions": "",
                "line": "You may read, copy, share, print and redistribute this freely. Credit is not required, but naming the source is good practice."}
    return None


CREDIT_KEYS = ("via", "via_url", "publisher", "publisher_url")  # INFRA-01: who it was obtained through, and the original publisher


def check_credit(m, where):
    """A `via` or `publisher` must come with a web address, so the viewers can always show the link back (site/js/core/credit.js)."""
    for name, url in (("via", "via_url"), ("publisher", "publisher_url")):
        if m.get(name) and not re.match(r"https?://", m.get(url) or ""):
            ERR.append(f"{where}: \"{name}\" needs \"{url}\", a web address that the credit line links to")
        if m.get(url) and not m.get(name):
            ERR.append(f"{where}: \"{url}\" needs \"{name}\" (the text of the link)")


def check_rights(m, where):
    """Build check: every item must record its rights and provenance."""
    if not m.get("license"):
        ERR.append(f"{where}: meta.json needs \"license\" (rights and provenance schema, docs/ADMIN.md)")
    if not (m.get("source") or m.get("source_url")):
        ERR.append(f"{where}: meta.json needs \"source\" (where the content came from) or \"source_url\"")
    if m.get("license") and rights_for(m) is None:
        ERR.append(f"{where}: license {m.get('license')!r} is not one the build understands; add a \"rights\" object with read/copy/share/print/redistribute and a \"line\"")
    if re.search(r"cc by", (m.get("license") or "").lower()) and not m.get("attribution"):
        ERR.append(f"{where}: a CC BY license needs an \"attribution\" credit line")
    if not m.get("source_url"):
        WARN.append(f"{where}: no source_url recorded")
    check_credit(m, where)


def public(m, **extra):
    keys = ("id", "type", "kind", "name", "short", "lang", "license", "source", "description", "order", "bounds",
            "license_url", "attribution", "source_url", "repo_url", "commit", "path", "coverage", "tagging", "note",
            "region", "script", "managed", "gloss_lang", "versification", "partial", "year", "translators", "share_alike", "machine_translation", "license_url_2", "caveat", "absent",
            "help", "daily", "extra_source", "works", "book", "category", "volumes", "features")
    d = {k: m[k] for k in keys if k in m}
    d.update({k: m[k] for k in CREDIT_KEYS if m.get(k)})
    r = rights_for(m)
    if r:
        d["rights"] = r
    d.setdefault("short", m["name"][:12])
    d.update(extra)
    return d


# ---- text (bible / translation / original) -------------------------------------------------------------------
PLACEHOLDER = "dummy verses"  # found standing as Scripture in several source files
# Hosting is a Filebase bucket with 5 GB free storage holding two copies (prod/ and stage/), so one built site may be
# at most 2000 MB (2 x 2000 = 4000 MB, leaving about 1 GB for a deploy that is half finished). A packed build is ~230 MB.
SITE_LIMIT_MB = 2000
WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")  # as site/js/core/text.js
VOCABULARY = {}  # language -> words met in its Bible texts, for the languages that have a word dictionary
HEBREW_TOKENS = collections.Counter()  # (written form, Strong's numbers)
# Strong's numbers of each verse of the Hebrew and Greek, against which a translation's own tags are checked (tags.py)
ORIGINAL_IDS, NATIVE_IDS = {}, {}  # under English verse numbers, and under the original's own


def collect(m, books):
    lang = (m.get("lang") or "").split("-")[0]
    if lang not in VOCABULARY:
        return
    for chapters in books.values():
        for chapter in chapters:
            for verse in chapter:
                if isinstance(verse, list) and lang == "he":
                    for t in verse:
                        HEBREW_TOKENS[(t[0], t[2] if len(t) > 2 else "")] += 1
                elif verse:
                    text = verse if isinstance(verse, str) else " ".join(t[0] for t in verse)
                    VOCABULARY[lang].update(WORD.findall(unicodedata.normalize("NFC", text)))


def read_text(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for b in data["books"]:
        chapters = []
        for ch in b["chapters"]:
            verses = []
            if "content" in ch:  # OSIS verse JSON (convertedJson format)
                n = num(ch["osisID"].split(".")[1])
                for it in ch["content"]:
                    if it.get("type") == "verse":
                        vn = num(it["osisID"].split(".")[2])
                        verses.extend([None] * (vn - len(verses)))
                        verses[vn - 1] = it["text"].strip()
            else:  # tagged-1
                n = ch["n"]
                for v in ch["verses"]:
                    verses.extend([None] * (v["n"] - len(verses)))
                    verses[v["n"] - 1] = v["w"] if "w" in v else v["t"]
            if n == 0:  # a chapter 0 (Sirach's Prologue in Brenton): kept as a one-chapter book of its own, see checks.ZERO
                out[checks.ZERO + b["osisID"]] = [verses]
                continue
            chapters.extend([[]] * (n - len(chapters)))
            chapters[n - 1] = verses
        out[b["osisID"]] = chapters
    return out


def move_red(red, places):
    """Red-letter entries follow their verses when numbering is converted. A verse that lands after other words
    (merged) keeps its ranges, shifted by the words now in front of it."""
    out = {}
    for ref, value in red.items():
        new, offset = places.get(ref, (ref, 0))
        if offset and value == 1:
            value = [[offset, 100000]]
        elif offset:
            value = [[a + offset, z + offset] for a, z in value]
        old = out.get(new)
        out[new] = value if old is None else 1 if 1 in (old, value) else old + value
    return out


# A backtick in a source text is a flattened quote mark ("God`s", "said, `Let light be;`"). It opens a quotation
# when a word follows it and none runs into it; otherwise it closes one or is an apostrophe.
OPENING_QUOTE = re.compile(r'(?<![^\s(\[\-\u2014"\u201c\u2018])`(?=`*[^\s`])')  # "```" after a space closes


def fix_quotes(books):
    fix = lambda s: OPENING_QUOTE.sub("\u2018", s).replace("`", "\u2019") if "`" in s else s  # noqa: E731
    for chapters in books.values():
        for chapter in chapters:
            for i, verse in enumerate(chapter):
                if isinstance(verse, str):
                    chapter[i] = fix(verse)
                else:
                    for token in verse or []:
                        token[0] = fix(token[0])


def add_ids(target, books):
    for ref, ids in tags.verse_ids(books).items():
        target.setdefault(ref, set()).update(ids)


@functools.lru_cache(maxsize=None)
def renderings():
    """{Strong's number: stems of the words the King James renders it by}."""
    out, folder = {}, CONTENT / "lexicon" / "strongs"
    def add(sid, use):
        primary, weak = usage_heads(use)
        out[sid] = {tags.stem(w) for w in primary + weak}
    if (folder / "hebrew.json").exists():
        d = loose_json(folder / "hebrew.json")
        for key, e in d.get("dict", d).items():
            add(f"H{num(key[1:])}", clean(e.get("usage")))
    if (folder / "greek.js").exists():
        for key, e in loose_json(folder / "greek.js").items():
            digits = re.sub(r"\D", "", key)
            if digits:
                add(f"G{int(digits)}", re.sub(r"^:--\s*", "", clean(e.get("kjv_def") or e.get("usage"))))
    return out


def check_source_tags(m, books):
    """A translation's own Strong's numbers: drop the unreliable ones, and stop the build if too much is still wrong."""
    if m["id"] in tags.UNRELIABLE:
        tags.remove_tags(books)
        m.pop("tagging", None)
        print(f"  {m['id']}: the source's Strong's numbers are unreliable, so none are shown")
        return
    lang = (m.get("lang") or "").split("-")[0]
    before, kept, seen, right = tags.filter_tags(books, lang, ORIGINAL_IDS, NATIVE_IDS, renderings())
    if not before:
        return
    if not ORIGINAL_IDS:
        WARN.append(f"{m['type']}/{m['id']}: no tagged Hebrew or Greek text to check its Strong's numbers against, so all were dropped")
    print(f"  {m['id']}: kept {kept * 100 // before}% of the source's {before:,} Strong's numbers"
          + (f"; {right * 100 / seen:.1f}% of {seen:,} test words carry their own" if seen else ""))
    if seen >= 200 and right < tags.FLOOR * seen:
        ERR.append(f"{m['type']}/{m['id']}: Strong's numbers are unreliable (only {right * 100 // seen}% of test words carry their own); "
                   "remove them from the text")


def surface(word):
    """A Greek word as spelled, accents included, for finding the same word in another edition."""
    w = unicodedata.normalize("NFD", word).replace("\u0300", "\u0301")  # grave and acute are the same accent
    return unicodedata.normalize("NFC", "".join(c for c in w if c.isalpha() or unicodedata.combining(c))).lower()


def link_strongs(m, books):
    """An edition whose numbers were linked by dictionary form (SBLGNT) has none where the two editions spell the form
    differently (tis, houtos(s), idou). Such a word takes a number only from the same spelled word in the same verse of
    Nestle 1904, and only when that gives exactly one; a verse without the word takes the number every other verse gave."""
    source = CONTENT / "original" / "nestle1904" / "text.json"
    if not source.exists():
        return
    other = read_text(source)
    by_lemma, left, missing = collections.defaultdict(set), [], 0
    for b, chapters in books.items():
        for c, chapter in enumerate(chapters):
            for v, verse in enumerate(chapter):
                if not isinstance(verse, list):
                    continue
                try:
                    same = other[b][c][v] or []
                except (KeyError, IndexError):
                    same = []
                for t in verse:
                    if len(t) < 5 or t[2]:
                        continue
                    missing += 1
                    ids = {x[2] for x in same if len(x) > 2 and x[2] and surface(x[0]) == surface(t[0])}
                    if len(ids) == 1:
                        t[2] = ids.pop()
                        by_lemma[t[4]].add(t[2])
                    elif not ids:
                        left.append(t)
    for t in left:
        if len(by_lemma.get(t[4], ())) == 1:
            t[2] = next(iter(by_lemma[t[4]]))
    linked = missing - sum(1 for chapters in books.values() for ch in chapters for v in ch if isinstance(v, list)
                           for t in v if len(t) > 4 and not t[2])
    print(f"  {m['id']}: linked {linked:,} of {missing:,} words that had no Strong's number")
    m["note"] = (f"{m.get('note', '')} A further {linked:,} words take their number from the same spelled word in the same verse of "
                 "Nestle 1904 (or, where that verse lacks it, from the number all its other verses give the form).").strip()


def build_text(m, conc):
    f = m["_dir"] / m.get("file", "text.json")
    if not f.exists():
        WARN.append(f"{m['type']}/{m['id']}: {f.name} not found, item skipped")
        return None
    try:
        books = read_text(f)
        raw = read_text(f)
        cleanup.markup(books, m["id"], (m.get("lang") or "").split("-")[0])
        cleanup.psalm_titles(books)
        if m["id"] != "wycliffe":  # its source sets a ` before single words, with no closing mark: kept as it is
            fix_quotes(books)
        # counted before Strong's numbers are linked: how many verses the clean-up changed
        cleaned = sum(a != z for b in raw for x, y in zip(raw[b], books[b]) for a, z in zip(x, y))
        if m["type"] == "original":
            if m.get("tagging") == "bridge":
                link_strongs(m, books)
            add_ids(NATIVE_IDS, books)
    except Exception as e:  # noqa: BLE001
        ERR.append(f"{m['type']}/{m['id']}: cannot read {f.name}: {e}")
        return None
    # Chapter 0 of a book is held beside the book (a one-chapter "book" named checks.ZERO + id) and stored in its shard as "c0";
    # the numbering conversion and the book list know only chapters 1 and up.
    zero = {k: books.pop(k) for k in [k for k in books if k.startswith(checks.ZERO)]}
    for k in zero:
        if k[len(checks.ZERO):] not in books:
            ERR.append(f"{m['type']}/{m['id']}: chapter 0 of {k[len(checks.ZERO):]}, which has no other chapter")
    source = {**books, **zero}  # in the content file's own numbering, for checks.py
    labels, places = {}, {}
    if (f.parent / "labels.json").exists():  # numbers the importer converted itself (Brenton): the source's own verse numbers
        labels = json.loads((f.parent / "labels.json").read_text(encoding="utf-8"))
    if m.get("versification"):
        try:
            books, labels, places = to_english(books, m["versification"], overrides_for(m["id"], books))
        except Exception as e:  # noqa: BLE001
            ERR.append(f"{m['type']}/{m['id']}: cannot convert verse numbering: {e}")
            return None
    if m["type"] == "original":
        add_ids(ORIGINAL_IDS, books)
    else:
        check_source_tags(m, books)
    order = [b for b in ORDER if b in books] + [b for b in books if b not in ORDER]
    with_zero = {**books, **zero}
    holes = [f"{b}.{ci}.{vi}" for b in with_zero for ci, ch in enumerate(with_zero[b], 1) for vi, v in enumerate(ch, 1)
             if isinstance(v, str) and PLACEHOLDER in v.lower()]
    if holes:
        ERR.append(f"{m['type']}/{m['id']}: placeholder text in place of {', '.join(holes[:5])}")
    broken = cleanup.damaged(with_zero)
    if broken:
        ERR.append(f"{m['type']}/{m['id']}: markup or control characters in {len(broken)} verses, e.g. {', '.join(broken[:5])}")
    odd = sum(1 for b in order for ci, ch in enumerate(books[b], 1) if (b, ci) in kjv_counts() and len(ch) != kjv_counts()[(b, ci)])
    if odd > 40 and not m.get("versification"):
        WARN.append(f"{m['type']}/{m['id']}: {odd} chapters have other verse counts than the KJV; set \"versification\" in meta.json")
    h, tagged = hashlib.sha1(), False
    for b in order:
        dump_packed(OUT / "text" / m["id"] / f"{b}.json", {"b": b, "c": books[b], **({"c0": zero[checks.ZERO + b][0]} if checks.ZERO + b in zero else {})}, h)
        for ci, ch in enumerate(books[b], 1):
            for vi, v in enumerate(ch, 1):
                if isinstance(v, list):
                    tagged = tagged or m["type"] == "original" or any(len(t) > 2 and t[2] for t in v)
                    if m["type"] == "original":
                        for t in v:
                            for sid in (t[2].split() if len(t) > 2 else []):
                                refs = conc.setdefault((m["id"], sid[0], (int(sid[1:]) - 1) // SHARD), {}).setdefault(sid, [])
                                ref = f"{b}.{ci}.{vi}"
                                if not refs or refs[-1] != ref:
                                    refs.append(ref)
    bad = sorted({sid for chapters in books.values() for ch in chapters for v in ch if isinstance(v, list)
                  for t in v if len(t) > 2 for sid in t[2].split() if not 0 < int(sid[1:]) <= LIMIT[sid[0]]})
    if bad:
        ERR.append(f"{m['type']}/{m['id']}: {len(bad)} Strong's numbers outside the lexicon, e.g. {', '.join(bad[:5])}")
    feats = {"tagged": tagged, **({"packed": True} if PACK else {}),
             **({"zero": [b for b in order if checks.ZERO + b in zero]} if zero else {})}  # books with a chapter 0 in this text
    red = m["_dir"] / m.get("redfile", "redletter.json")
    if red.exists():
        try:
            r = json.loads(red.read_text(encoding="utf-8"))
            assert isinstance(r, dict)
            r = move_red(r, places)
            dump(OUT / "text" / m["id"] / "red.json", r, h)
            feats["red"] = True
        except Exception as e:  # noqa: BLE001
            ERR.append(f"{m['type']}/{m['id']}: redletter.json invalid ({e})")
    try:
        extra = textnotes.collect(m["id"], books, places) if m.get("managed") == "sources" or m["id"] in textnotes.DONORS else None
    except Exception as e:  # noqa: BLE001
        ERR.append(f"{m['type']}/{m['id']}: cannot read headings and footnotes from its source: {e}")
        extra = None
    if extra:
        for b, d in extra[0].items():
            dump_packed(OUT / "text" / m["id"] / f"{b}.extra.json", d, h)
        feats["extra"] = [b for b in order if b in extra[0]]
        if extra[1]:
            m["extra_source"] = extra[1]
    if labels:
        dump(OUT / "text" / m["id"] / "native.json", labels, h)
        feats["native"] = True
    if m["type"] == "original":
        feats["conc"] = True
    name = f"{m['type']}/{m['id']}"
    site = checks.read_shards(OUT / "text" / m["id"], order)
    ERR.extend(checks.text(name, source, site, places))
    ERR.extend(checks.books_known(name, order))
    ERR.extend(checks.golden(m["id"], site))
    checks.found[m["id"]] = checks.structure(site, cleaned)
    collect(m, with_zero)
    m["_chapters"] = {b: len(books[b]) for b in order}
    m["features_zero"] = feats.get("zero", [])
    return public(m, h=h.hexdigest()[:8], books=order, features=feats)


# ---- other item types ----------------------------------------------------------------------------------------
def build_xrefs(m):
    f = m["_dir"] / m.get("file", "xrefs.json")
    if not f.exists():
        WARN.append(f"crossrefs/{m['id']}: {f.name} not found, item skipped")
        return None
    data, by_book, h = json.loads(f.read_text(encoding="utf-8")), {}, hashlib.sha1()
    for ref, targets in data.items():
        if not re.match(r"^[0-9A-Za-z]+\.\d+\.\d+$", ref) or not isinstance(targets, list):
            WARN.append(f"crossrefs/{m['id']}: skipped malformed entry {ref!r}")
            continue
        by_book.setdefault(ref.split(".")[0], {})[ref] = targets
    for b, d in by_book.items():
        dump(OUT / "xrefs" / m["id"] / f"{b}.json", d, h)
    try:
        extra = xrefs_index.build(data, OUT / "xrefs" / m["id"], h)
    except Exception as e:  # noqa: BLE001
        WARN.append(f"crossrefs/{m['id']}: no reverse index: {e}")
        extra = {}
    return public(m, h=h.hexdigest()[:8], books=sorted(by_book), features={"verses": sum(len(d) for d in by_book.values()), **extra})


def build_parallels(m):
    """Groups of parallel passages (scripts/parallels.py). One file: the pane needs every group a verse is in."""
    f = m["_dir"] / m.get("file", "parallels.json")
    if not f.exists():
        WARN.append(f"parallels/{m['id']}: {f.name} not found, item skipped")
        return None
    data, h = json.loads(f.read_text(encoding="utf-8")), hashlib.sha1()
    for ref in data.get("unmapped", []):
        WARN.append(f"parallels/{m['id']}: no English verse for {ref}")
    dump(OUT / "parallels" / m["id"] / "groups.json", data["groups"], h)
    books = {r.split(".")[0] for g in data["groups"] for member in g for r in member["r"]}
    return public(m, h=h.hexdigest()[:8], books=sorted(books), features={"groups": len(data["groups"])})


def build_commentary(m):
    f = m["_dir"] / m.get("file", "commentary.json")
    if not f.exists():
        WARN.append(f"commentary/{m['id']}: {f.name} not found, item skipped")
        return None
    raw = f.read_bytes()  # the large ones (CCEL) are kept gzipped in content/
    data, h = json.loads(gzip.decompress(raw) if f.suffix == ".gz" else raw), hashlib.sha1()
    for b, chapters in data.items():  # one file per chapter: a full commentary runs to many megabytes per book
        for c, entries in chapters.items():
            dump_packed(OUT / "commentary" / m["id"] / b / f"{c}.json", entries, h)
    chapters, shards, split = search_index(data)  # word index for searching the whole work, sharded like the dictionaries
    dump(OUT / "commentary" / m["id"] / "_search" / "_chapters.json", chapters, h)
    for k, sh in shards.items():
        dump(OUT / "commentary" / m["id"] / "_search" / f"{k}.json", sh, h)
    return public(m, h=h.hexdigest()[:8], books=sorted(data), features={"search": True, "search_split": split, **({"packed": True} if PACK else {})})


# ---- sermons --------------------------------------------------------------------------------------------------
SERMONS_PER_SHARD = 10


def sermon_places(osis):
    """OSIS strings of one sermon -> [(book, c, v, ec, ve)]. v and ve are 0 for "the whole chapter" ("Ps.23", "Isa.40-Isa.41")."""
    out = []
    for ref in osis:
        a, _, z = ref.partition("-")
        b, *x = a.split(".")
        zs = z.split(".") if z else None
        c, v = int(x[0]), int(x[1]) if len(x) > 1 else 0
        ec, ve = (int(zs[1]), int(zs[2]) if len(zs) > 2 else 0) if zs else (c, v)
        out.append((b, c, v, ec, ve))
    return out


def build_sermon(m):
    """Sermons found by Bible passage (docs/ADMIN.md). Content: vol-*.json, each {"vol", "series", "year", "sermons": [...]}.
    Written, all gzipped (read with getPacked): index.json.gz (the list, small), s/NNN.json.gz (the text, ten sermons
    to a file), by/<Book>.json.gz (the sermons on each book: [id, c, v, ec, ve]; v and ve 0 mean a whole chapter)."""
    h, vols, rows, buf, by = hashlib.sha1(), {}, [], {}, collections.defaultdict(set)
    base = OUT / "sermon" / m["id"]

    def pack(path, obj):
        raw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        ALL.update(raw)
        h.update(raw)

    for f in sorted(m["_dir"].glob("vol-*.json")):  # one volume in memory at a time: the whole set is over 100 MB
        vol = json.loads(f.read_text(encoding="utf-8"))
        vols[vol["vol"]] = {"series": vol["series"], "year": vol["year"]}
        for r in vol["sermons"]:
            shard = f"{len(rows) // SERMONS_PER_SHARD:03d}"
            rows.append([r["id"], r["title"], r["vol"], r["ref"] if r["osis"] else None, shard])  # a line that is no reference is not shown as one
            buf[r["id"]] = {"n": r["n"], "quote": r["quote"], "ref": r["ref"], "osis": r["osis"], "blocks": r["blocks"]}
            for b, c, v, ec, ve in sermon_places(r["osis"]):
                by[b].add((c, v, ec, ve, r["id"]))
            if len(rows) % SERMONS_PER_SHARD == 0:
                pack(base / "s" / f"{shard}.json.gz", buf)
                buf = {}
        del vol
    if buf:
        pack(base / "s" / f"{rows[-1][4]}.json.gz", buf)
    if not rows:
        WARN.append(f"sermon/{m['id']}: no vol-*.json files, item skipped")
        return None
    pack(base / "index.json.gz", {"vols": vols, "list": rows})
    for b, entries in by.items():
        pack(base / "by" / f"{b}.json.gz", [[i, c, v, ec, ve] for c, v, ec, ve, i in sorted(entries)])
    print(f"  sermon {m['id']}: {len(rows)} sermons, {sum(1 for r in rows if r[3])} with a text, {len(by)} books indexed")
    return public(m, h=h.hexdigest()[:8], features={"count": len(rows), "per_shard": SERMONS_PER_SHARD, "by": sorted(by)})


def build_background(m):
    """Texts that are not Scripture (scripts/import_background.py): one gzipped file per book and language, and a list
    of the works, books and chapters. Read with getPacked (site/js/viewers/background.js)."""
    h, base, works = hashlib.sha1(), OUT / "background" / m["id"], []

    def pack(path, obj):
        raw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        ALL.update(raw)
        h.update(raw)

    for w in m["works"]:
        entry = {k: w[k] for k in ("id", "title", "warning") if k in w}
        entry["langs"] = {}
        for lang in w["langs"]:
            d = checks.background_doc(m, w, lang)
            books = []
            for i, b in enumerate(d["books"]):
                pack(base / f"{w['id']}.{lang}.{i}.json.gz", {"front": d["front"] if i == 0 else [], "nodes": b["nodes"]})
                books.append([b["n"], b["label"]])
            entry["langs"][lang] = {"url": d["source_url"], "books": books}
        works.append(entry)
    pack(base / "index.json.gz", {"works": works})
    print(f"  background {m['id']}: {len(works)} works")
    return public({k: v for k, v in m.items() if k != "works"}, h=h.hexdigest()[:8])


def build_lexica(m):
    """A fuller lexicon, {"H430": text}, split like Strong's into files of 100 numbers (scripts/extras.py)."""
    h, shards = hashlib.sha1(), collections.defaultdict(dict)
    script = r"[\u0590-\u05ff]+" if m["lang"] == "he" else r"[\u0370-\u03ff\u1f00-\u1fff]+"
    rows = []  # [[number, headword]]: the entry's own Hebrew or Greek word, or its first line where it has none
    for key, text in json.loads(gzip.decompress((m["_dir"] / "entries.json.gz").read_bytes())).items():
        shards[(key[0], (int(key[1:]) - 1) // 100)][key] = text
        first = text.split("\n", 1)[0]
        word = re.search(script, first)
        rows.append([key, word.group(0) if word else first.replace("*", "")])
    # articles and appendices with no Strong's number: "X1", "X2" ... in the book's order, listed after the numbered ones
    others = m["_dir"] / "others.json.gz"
    if others.exists():
        for n, (head, text) in enumerate(json.loads(gzip.decompress(others.read_bytes())), 1):
            shards[("X", (n - 1) // 100)][f"X{n}"] = text
            rows.append([f"X{n}", head])
    dump(OUT / "lexica" / m["id"] / "_index.json", sorted(rows, key=lambda r: (r[0][0], int(r[0][1:]))), h)
    for (letter, n), data in sorted(shards.items()):
        dump(OUT / "lexica" / m["id"] / letter / f"{n:03d}.json", data, h)
    return public(m, h=h.hexdigest()[:8])


def build_guide(m):
    """Pages to read (topics, creeds, daily readings): a contents list, and the pages in the files they name."""
    h, parts = hashlib.sha1(), collections.defaultdict(dict)
    if m["id"] == grammar.GUIDE:  # not in the guide's own folder, which holds only pages
        dump(OUT / "lookup" / m["id"] / "terms.json", grammar.build(), h)
        m = {**m, "features": {"grammar": "grc"}}
    guide = json.loads((m["_dir"] / "guide.json").read_text(encoding="utf-8"))
    if m["id"].startswith("book-obs-") and (CONTENT / "guide" / "book-obs-en" / "guide.json").exists():
        connections.story_links(guide["pages"], json.loads((CONTENT / "guide" / "book-obs-en" / "guide.json").read_text(encoding="utf-8"))["pages"])
    for page in guide["pages"]:
        parts[page["part"]][page["id"]] = page.pop("blocks")
    dump(OUT / "guide" / m["id"] / "index.json", guide, h)
    for part, data in parts.items():
        dump(OUT / "guide" / m["id"] / f"{part}.json", data, h)
    if m["id"] == oldwords.GUIDE and (ROOT / "content" / "bible" / "kjv" / "text.json").exists():
        dump(OUT / "lookup" / m["id"] / "oldwords.json", oldwords.build()[0], h)  # beside the guide: its folder holds only pages
        return public(m, h=h.hexdigest()[:8], features={"oldwords": oldwords.TEXTS})
    return public(m, h=h.hexdigest()[:8])


def build_notes(m):
    """Translators' notes and study notes (scripts/studynotes.py): one gzipped file per book (or one of articles), copied
    byte for byte from content/ and read with getPacked."""
    h, books = hashlib.sha1(), []
    files = sorted(m["_dir"].glob("*.json.gz"))
    if not files:
        WARN.append(f"notes/{m['id']}: no *.json.gz files, item skipped")
        return None
    folder = OUT / "notes" / m["id"]
    folder.mkdir(parents=True, exist_ok=True)
    for f in files:
        data = f.read_bytes()
        (folder / f.name).write_bytes(data)
        ALL.update(data)
        h.update(data)
        if m.get("kind") == "verses":
            books.append(f.name[: -len(".json.gz")])
        elif f.name == "articles.json.gz":
            # the headings alone, so that naming an article does not take every article's text
            articles = json.loads(inflate(data, str(f), 31))
            dump(folder / "titles.json", {k: {"title": a["title"]} for k, a in articles.items()}, h)
    return public(m, h=h.hexdigest()[:8], **({"books": [b for b in ORDER if b in books]} if books else {}))


def build_syntax(m):
    """Word meanings, references and sentence trees for one of the original texts (scripts/syntax.py), one gzipped file per
    chapter in the numbers the site uses: {"w": [verse: words], "s": [[slices, tree]]}. A sentence that runs on into the next
    chapter is in both files. The words are those of the text, moved to the English numbers in the same way (versify.py)."""
    home = CONTENT / "original" / m["text"]
    if not (home / "meta.json").exists():
        WARN.append(f"syntax/{m['id']}: the text {m['text']} is not there, item skipped")
        return None
    text = json.loads((home / "meta.json").read_text(encoding="utf-8"))
    scheme = text.get("versification")
    books = {f.name.split(".")[0]: json.loads(gzip.decompress(f.read_bytes())) for f in m["_dir"].glob("*.json.gz")}
    # every word of the text with its own address, sent through the conversion the text itself goes through
    tags = {b: [[verse and [[t[0], (b, c, v, i)] for i, t in enumerate(verse)] for v, verse in enumerate(ch, 1)] for c, ch in enumerate(chapters, 1)]
            for b, chapters in read_text(home / text.get("file", "text.json")).items() if b in books}
    moved = to_english(tags, scheme, overrides_for(m["text"], tags))[0] if scheme else tags
    moved = {b: [[[t[1] for t in verse or []] for verse in ch] for ch in moved[b]] for b in ORDER if b in moved}
    new = {tag: (b, c, v, i) for b, chapters in moved.items() for c, ch in enumerate(chapters, 1)
           for v, verse in enumerate(ch, 1) for i, tag in enumerate(verse)}

    def target(b, t):
        parts = t.split(".")
        b2, c, v, i = new[(parts[0] if len(parts) == 4 else b, *map(int, parts[-3:]))]
        return f"{c}.{v}.{i}" if b2 == b else f"{b2}.{c}.{v}.{i}"

    def word(tag):
        w = books[tag[0]]["w"][str(tag[1])][tag[2] - 1][tag[3]]
        return w if not w or len(w) < 3 else [*w[:2], *([target(tag[0], t) for t in x] if x else 0 for x in w[2:])]

    h, h_books = hashlib.sha1(), []
    for b, chapters in moved.items():
        trees = collections.defaultdict(list)
        for rows in books[b]["s"].values():
            for slices, tree in rows:
                out = []
                for c, v, first, n in slices:
                    for i in range(first, first + n):
                        _, c2, v2, i2 = new[(b, c, v, i)]
                        if out and out[-1][:2] == [c2, v2] and sum(out[-1][2:]) == i2:
                            out[-1][3] += 1
                        else:
                            out.append([c2, v2, i2, 1])
                for c in {s[0] for s in out}:
                    trees[c].append([out, tree])
        for c, ch in enumerate(chapters, 1):
            data = {"w": [[word(t) for t in verse] for verse in ch], "s": sorted(trees[c], key=lambda r: r[0][0][:3])}
            blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            path = OUT / "syntax" / m["id"] / b / f"{c}.json.gz"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(gzip.compress(blob, 9, mtime=0))
            ALL.update(blob)
            h.update(blob)
        h_books.append(b)
    return public(m, h=h.hexdigest()[:8], books=h_books, text=m["text"])


def build_map(m):
    f = m["_dir"] / m.get("file", "places.json")
    if not f.exists():
        WARN.append(f"map/{m['id']}: {f.name} not found, item skipped")
        return None
    h = hashlib.sha1()
    data = json.loads(f.read_text(encoding="utf-8"))
    for p in data.get("places", []):
        if not all(k in p for k in ("id", "name", "lat", "lon")):
            ERR.append(f"map/{m['id']}: place needs id, name, lat, lon: {p}")
    dump(OUT / "map" / m["id"] / "places.json", data, h)
    # --- map journeys and region outlines (scripts/places_routes.py); delimited so merges stay simple
    jf = m["_dir"] / "journeys.json"
    if jf.exists():
        dump(OUT / "map" / m["id"] / "journeys.json", json.loads(jf.read_text(encoding="utf-8")), h)
    if m.get("regions_from"):  # OpenBible's own outline files, copied byte for byte
        for p in data.get("places", []):
            if p.get("geo"):
                src = (m["_dir"] / m["regions_from"] / p["geo"]).resolve()
                dst = OUT / "map" / m["id"] / "regions" / p["geo"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                h.update(dst.read_bytes())
    # --- end map journeys
    extra = {}
    if m.get("basemap"):
        src = m["_dir"] / m["basemap"]
        if src.exists():
            dst = OUT / "map" / m["id"] / src.name
            shutil.copyfile(src, dst)
            h.update(dst.read_bytes())
            extra["basemapUrl"] = f"data/map/{m['id']}/{src.name}"
        else:
            ERR.append(f"map/{m['id']}: basemap {m['basemap']} not found")
    return public(m, h=h.hexdigest()[:8], **extra)


def build_people(m):
    """people/<id>/: the who's who (scripts/people.py), its index, records and chapter lists, copied byte for byte."""
    h, folder = hashlib.sha1(), OUT / "people" / m["id"]
    folder.mkdir(parents=True, exist_ok=True)
    for f in sorted(m["_dir"].glob("*.json.gz")):
        data = f.read_bytes()
        (folder / f.name).write_bytes(data)
        h.update(gzip.decompress(data))  # so that another zlib gives the same ?v=
        ALL.update(gzip.decompress(data))
    return public(m, h=h.hexdigest()[:8], shard=m["shard"], count=m["count"])


def build_timeline(m):
    """timeline/<id>/events.json.gz: the timeline's events (scripts/timeline.py), copied byte for byte, and sources.json: the works that the manuscripts and translations quote."""
    data = (m["_dir"] / "events.json.gz").read_bytes()
    folder = OUT / "timeline" / m["id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "events.json.gz").write_bytes(data)
    ALL.update(gzip.decompress(data))
    h = hashlib.sha1(gzip.decompress(data))
    dump(folder / "sources.json", m["sources"], h)
    return public(m, h=h.hexdigest()[:8], count=m["count"], volumes=m["volumes"], tracks=m["tracks"])


# A book of transcriptions larger than this is written one file per chapter, and the item's "split" names the chapters.
SPLIT_READINGS_KB = 2000


def dump_readings(folder, book, data, h):
    """Writes <book>.json, or <book>/<chapter>.json for a large book. Returns the chapters when it was split."""
    if len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) <= SPLIT_READINGS_KB * 1024:
        dump(folder / f"{book}.json", data, h)
        return []
    chapters = {}
    for ref, readings in data.items():  # "chapter.verse"
        chapters.setdefault(int(ref.split(".")[0]), {})[ref] = readings
    for c, part in sorted(chapters.items()):
        dump(folder / book / f"{c}.json", part, h)
    return sorted(chapters)


def build_manuscript(m):
    h, extra = hashlib.sha1(), {}
    f = m["_dir"] / "images.json"
    if f.exists():
        dump(OUT / "manuscript" / m["id"] / "images.json", json.loads(f.read_text(encoding="utf-8")), h)
        extra["features"] = {"images": True}
    if (m["_dir"] / "readings").is_dir():  # transcriptions, one file per book (scripts/cntr.py)
        books = sorted((m["_dir"] / "readings").glob("*.json"))
        split = {}
        for f in books:
            chapters = dump_readings(OUT / "manuscript" / m["id"] / "readings", f.stem, json.loads(f.read_text(encoding="utf-8")), h)
            if chapters:
                split[f.stem] = chapters
        extra.update(books=[f.stem for f in books], features={"readings": True})
        if split:
            extra["split"] = split
    if m.get("links"):
        extra["links"] = m["links"]
    return public(m, h=h.hexdigest()[:8], **extra)


# Editorial notes inside a usage list, which are not renderings ("[as such unrepresented in English]").
USAGE_NOTE = re.compile(r"\[(?:as such unrepresented in english|doubtful\.?|defective plural)\]")
# An idiom ("×", or "X" in the Greek list) or a word joined with others ("+"): the word is only part of the rendering.
USAGE_IDIOM = re.compile(r"[×+]|(?:^|\s)x(?=\s)")


def usage_heads(use):
    """Split a KJV usage string into (primary, weak) English rendering words.
    Weak renderings are short parentheticals such as "God (gods)" (long ones are notes and are dropped),
    then the words of idioms and joined phrases."""
    weak, idiom = [], []

    def grab(m):
        for part in m.group(1).split(","):
            part = part.strip().lower()
            if part and not part.startswith("-") and not part.endswith("-"):
                ws = re.findall(r"[a-z]{2,}", part)
                if 0 < len(ws) <= 2:
                    weak.extend(ws)
        return " "

    rest = re.sub(r"\(([^)]*)\)", grab, USAGE_NOTE.sub(" ", use.lower()))
    primary = []
    for part in re.split(r"[,.;]", rest):
        (idiom if USAGE_IDIOM.search(part) else primary).extend(re.findall(r"[a-z]{2,}", part))
    primary = list(dict.fromkeys(primary))
    return primary, list(dict.fromkeys(w for w in weak + idiom if w not in primary))


# A tagged English text used to choose the short meaning of each Greek word. Its absence only makes glosses cruder.
GLOSS_TEXT = ROOT / "content" / "bible" / "webbe"
NOT_A_MEANING = {"of", "and", "also", "be", "it", "one", "the", "to"}  # allowed only when nothing else fits


def english_usage():
    """{Strong's id: Counter of the English words that carry it} in GLOSS_TEXT."""
    counts = {}
    meta = GLOSS_TEXT / "meta.json"
    if not meta.exists():
        return counts
    m = json.loads(meta.read_text(encoding="utf-8"))
    for chapters in read_text(GLOSS_TEXT / m.get("file", "text.json")).values():
        for chapter in chapters:
            for verse in chapter:
                for t in verse if isinstance(verse, list) else []:
                    word = t[0].strip(".,;:!?\"'()[]“”‘’—")
                    for sid in (t[2].split() if len(t) > 2 else []):
                        if word:
                            counts.setdefault(sid, collections.Counter())[word] += 1
    return counts


def greek_gloss(e, primary, weak, seen):
    """Strong's lists KJV renderings alphabetically, so the first one is no guide to the meaning. Prefer the
    commonest English rendering that the lexicon entry itself allows."""
    definition = e.get("def", "").strip()
    quoted = re.findall(r"[a-z]+", " ".join(re.findall(r'"([^"]+)"', definition)).lower())
    allowed = set(primary) | set(weak) | set(quoted) | set(re.findall(r"[a-z]+", re.sub(r"\([^)]*\)", "", definition).lower()))
    total = collections.Counter()
    for w, n in seen.items():
        total[w.lower()] += n
    # "the", "and" and the like are a real meaning when the definition leads with them (the article, "and" itself)
    lead = set(quoted[:1]) | set(re.findall(r"[a-z]+", definition.lower())[:1])
    for skip in (NOT_A_MEANING - lead, set()):
        hits = [w for w, _ in total.most_common() if w in allowed and w not in skip]
        if hits:
            w = hits[0]
            # keep a capital only for names: a word that is rarely written in lower case
            return w if seen[w] * 5 >= total[w] else max((x for x in seen if x.lower() == w), key=seen.get)
    return quoted[0] if quoted else ""


def build_strongs(m):
    files = {"H": m.get("files", {}).get("hebrew", "hebrew.json"), "G": m.get("files", {}).get("greek", "greek.js")}
    entries, gloss, rev, top = {}, {"H": {}, "G": {}}, {}, {"H": 0, "G": 0}
    lemmas = {"H": {}, "G": {}}
    h = hashlib.sha1()
    usage = english_usage()

    def add(L, n, e, raw_gloss=None):
        sid = f"{L}{n}"
        use = e.get("use", "")
        primary, weak = usage_heads(use)
        g = re.sub(r"[×\[\]]", "", re.sub(r"^:--\s*", "", raw_gloss or "")).strip(" .-")
        if not g and L == "G":
            g = greek_gloss(e, primary, weak, usage.get(sid, collections.Counter()))
        g = (g or (primary[0] if primary else (weak[0] if weak else "")))[:28]
        if sid == "H853":
            g = "(object marker)"
        entries.setdefault((L, (n - 1) // SHARD), {})[sid] = {k: v for k, v in e.items() if v}
        if e.get("lemma"):
            lemmas[L][sid] = e["lemma"]
        # every rendering: the list is alphabetical, so any cut drops common words ("word" for logos)
        gloss[L][sid] = [g, e.get("xlit", ""), primary, weak]
        top[L] = max(top[L], n)
        for w in dict.fromkeys(primary + re.findall(r"[a-z]{2,}", g.lower())):
            rev.setdefault(w[:2], {}).setdefault(w, []).append(sid)
        for w in weak:
            if w not in primary:
                rev.setdefault(w[:2], {}).setdefault(w, []).append("~" + sid)

    f = m["_dir"] / files["H"]
    if f.exists():
        d = loose_json(f)
        for key, e in d.get("dict", d).items():
            w = e.get("w", {})
            dm = re.search(r"<def>(.*?)</def>", e.get("meaning", ""), re.S)
            add("H", num(key[1:]), {"lemma": w.get("w"), "xlit": w.get("xlit"), "pron": w.get("pron"), "pos": w.get("pos"),
                                    "src": clean(e.get("source")), "def": clean(e.get("meaning")), "use": clean(e.get("usage"))},
                clean(dm.group(1)) if dm else None)
    f = m["_dir"] / files["G"]
    if f.exists():
        for key, e in loose_json(f).items():
            digits = re.sub(r"\D", "", key)
            if digits:
                add("G", int(digits), {"lemma": e.get("lemma"), "xlit": e.get("translit") or e.get("xlit"),
                                       "src": clean(e.get("derivation")),
                                       "def": clean(e.get("strongs_def") or e.get("def") or e.get("definition")),
                                       "use": re.sub(r"^:--\s*", "", clean(e.get("kjv_def") or e.get("usage")))})
    if not entries:
        WARN.append(f"lexicon/{m['id']}: no Strong's entries found (expected {files['H']} and/or {files['G']}), item skipped")
        return None
    for (L, s), data in entries.items():
        dump(OUT / "lex" / m["id"] / L / f"{s:03d}.json", data, h)
    for L in "HG":
        if gloss[L]:
            dump(OUT / "lex" / m["id"] / f"gloss-{L}.json", gloss[L], h)
        if lemmas[L]:
            dump(OUT / "lex" / m["id"] / f"lemma-{L}.json", lemmas[L], h)
    for k, d in rev.items():
        dump(OUT / "lex" / m["id"] / "rev" / f"{k}.json", d, h)
    print(f"  strongs {m['id']}: H{top['H']} G{top['G']}")
    return public(m, h=h.hexdigest()[:8], features={"max": top})


def build_dictionary(m):
    f = m["_dir"] / m.get("file", "dictionary.json")
    if not f.exists():
        WARN.append(f"lexicon/{m['id']}: {f.name} not found, item skipped")
        return None
    raw, h, shards = json.loads(f.read_text(encoding="utf-8")), hashlib.sha1(), {}
    if isinstance(raw, dict):
        pairs = raw.items()
    else:
        pick = lambda r, ks: next((r[k] for k in ks if k in r), "")  # noqa: E731
        pairs = ((pick(r, ("word", "term", "name")), pick(r, ("definition", "def", "meaning", "text"))) for r in raw)
    for word, d in pairs:
        w = re.sub(r"[^a-z0-9]" if m.get("digits") else r"[^a-z]", "", str(word).lower())
        if w:
            d = d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)
            s = shards.setdefault((w + "__")[:2], {})
            s[w] = s[w] + "\n" + d if w in s else d
    # Common prefixes (e.g. "co") can be large; split any shard over ~400 KB by the first three letters.
    split = {k for k, sh in shards.items() if len(json.dumps(sh, ensure_ascii=False).encode("utf-8")) > 400_000}
    out = {}
    for k, sh in shards.items():
        if k in split:
            for w, d in sh.items():
                out.setdefault((w + "___")[:3], {})[w] = d
        else:
            out[k] = sh
    for k, sh in out.items():
        dump(OUT / "dict" / m["id"] / f"{k}.json", sh, h)
    print(f"  dictionary {m['id']}: {sum(len(sh) for sh in shards.values())} headwords, {len(split)} large prefixes split")
    if m.get("index"):  # headings as printed, with the key each one is filed under
        titles = {}
        for word, _ in (raw.items() if isinstance(raw, dict) else ((r.get("word"), r) for r in raw)):
            key = re.sub(r"[^a-z0-9]" if m.get("digits") else r"[^a-z]", "", str(word).lower())
            if key:
                titles.setdefault(key, str(word))
        dump(OUT / "dict" / m["id"] / "_index.json", sorted(([t, k] for k, t in titles.items())), h)
    return public(m, h=h.hexdigest()[:8], features={"split": sorted(split), **({"index": True} if m.get("index") else {}),
                                  **({"digits": True} if m.get("digits") else {})})


# ---- word dictionaries for other languages -------------------------------------------------------------------
def shards(data, limit=200_000):
    """{prefix: {key: value}}, the prefix growing until a piece is small enough."""
    out, todo = {}, [("", data)]
    while todo:
        prefix, part = todo.pop()
        if prefix and len(json.dumps(part, ensure_ascii=False).encode("utf-8")) <= limit:
            out[prefix] = part
            continue
        groups = {}
        for k, v in part.items():
            if len(k) > len(prefix):
                groups.setdefault(k[: len(prefix) + 1], {})[k] = v
            else:
                out.setdefault(prefix, {})[k] = v
        todo.extend(groups.items())
    return out


def dump_shards(folder, data, h):
    parts = shards(data)
    for prefix, part in parts.items():
        raw = gzip.compress(json.dumps(part, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
        path = folder / ("-".join(f"{ord(c):04x}" for c in prefix) + ".json.gz")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        ALL.update(raw)
        h.update(raw)
    return sorted(parts)


def hebrew_forms(entries):
    """A dictionary arranged by root: find the root of each word of the Hebrew text through its Strong's lemma."""
    path = CONTENT / "lexicon" / "strongs" / "hebrew.json"
    if not path.exists():
        return {}
    lex = loose_json(path)
    lex = lex.get("dict", lex)
    forms, found = {}, {}
    for (written, ids), _ in HEBREW_TOKENS.most_common():
        for sid in ids.split():
            if sid not in found:
                w = lex.get(sid, {}).get("w", {})
                lemma, expand = w.get("w", ""), str(w.get("pos", "")).startswith(("v", "n", "a-"))
                found[sid] = next((r for r in hebrew_roots(lemma, expand) if r in entries), None) if lemma else None
            if found[sid]:
                forms[sid] = [found[sid]]
                keys = forms.setdefault(fold(written, "he"), [])
                if found[sid] not in keys:
                    keys.append(found[sid])
    used = sum(HEBREW_TOKENS.values())
    hit = sum(n for (_, ids), n in HEBREW_TOKENS.items() if any(found.get(s) for s in ids.split()))
    if used:
        print(f"    {hit * 100 // used}% of the words of the Hebrew text lead to an entry")
    return forms


def text_forms(entries, lang, absent=()):
    """{word met in a Bible: [keys]}, for the words whose key is not simply the word itself."""
    alias = {}
    if lang == "pt":
        for k in entries:
            alias.setdefault(old_spelling(k), []).append(k)
    words = VOCABULARY.get(lang, set())
    forms, hit, plain = {}, 0, set()
    for word in sorted(words):
        if word.lower() in absent:
            continue
        key, keys = fold(word, lang), []
        found = candidates(word, lang)
        if lang in ("pt", "es"):
            # (in Spanish a word spelled like a headword may still be an irregular form too: vino, era)
            if (any(e[0].lower() == word.lower() for e in entries.get(key, [])) and not (lang == "es" and key in ES_FORMS
                    and word.lower() not in ES_CLOSED)):
                plain.add(key)  # spelled like a headword: it is that word
                hit += 1
                continue
            if word.lower() != fold(word, lang):  # its accent says it is not the headword that differs only in accents
                found = sorted(found, key=lambda c: c == (key, ""))  # so a verb form comes first
        for cand, pos in found:
            for k in ([cand] if cand in entries else alias.get(old_spelling(cand), []) if lang == "pt" else []):
                if k not in keys and (not pos or any(e[2] == pos for e in entries[k])):
                    keys.append(k)
            if len(keys) >= 3:
                break
        hit += bool(keys)
        if lang == "es" and keys:  # este and esté share a key: keep what each leads to
            keys = list(dict.fromkeys(forms.get(key, []) + keys))
        if keys and keys[:3] != [key]:
            forms[key] = keys[:3]
    for key in plain:  # another spelling sharing the key must not send the headword's own spelling elsewhere
        if lang == "es" and key in forms and key not in ES_CLOSED:  # but envío and envió: show the noun and the verb
            forms[key] = list(dict.fromkeys([key, *forms[key]]))[:3]
        else:
            forms.pop(key, None)
    if words:
        print(f"    {hit * 100 // len(words)}% of the distinct words of the {lang} texts lead to an entry")
    return forms


def build_word_dictionary(m):
    f = m["_dir"] / m["file"]
    if not f.exists():
        WARN.append(f"lexicon/{m['id']}: {f.name} not found, item skipped")
        return None
    lang, entries = m["lang"], {}
    for head, text, pos in json.loads(gzip.decompress(f.read_bytes())):
        key = fold(head, lang)
        if key:
            entries.setdefault(key, []).append([head, text, pos])
        else:
            WARN.append(f"lexicon/{m['id']}: no key for headword {head!r}")
    print(f"  dictionary {m['id']}: {len(entries)} headwords")
    forms = hebrew_forms(entries) if lang == "he" else text_forms(entries, lang, set(m.get("absent", ())))
    for key, keys in forms.items():  # a headword that is also a form of other words must still be reached by typing it
        if key in entries and key not in keys:
            forms[key] = [key, *keys][:3] if lang == "he" else [*keys[:2], key]
    h, folder = hashlib.sha1(), OUT / "dict" / m["id"]
    index = {"e": dump_shards(folder / "e", {k: [e[:2] for e in v] for k, v in entries.items()}, h),
             "f": dump_shards(folder / "f", forms, h) if forms else []}
    dump(folder / "shards.json", index, h)
    return public(m, h=h.hexdigest()[:8], features={"words": True})


def build_wordlist(m):
    """words/<id>/: a secondary dictionary for tapped words (scripts/wiktionary.py), in pieces keyed by the first letters:
    e/<piece>.json.gz {key: [[headword, part of speech, [definitions]]]}, f/<piece>.json.gz {form: [keys]}."""
    f = m["_dir"] / m["file"]
    if not f.exists():
        WARN.append(f"wordlist/{m['id']}: {f.name} not found, item skipped")
        return None
    data = json.loads(gzip.decompress(f.read_bytes()))
    h, folder = hashlib.sha1(), OUT / "words" / m["id"]
    index = {part: dump_shards(folder / part, data[part], h) if data[part] else [] for part in ("e", "f")}
    dump(folder / "shards.json", index, h)
    print(f"  wordlist {m['id']}: {len(data['e'])} headwords")
    return public(m, h=h.hexdigest()[:8])


# ---- works made of whole articles (encyclopedias, lexicons; scripts/articles.py) -------------------------------
ARTICLE_SHARD = 900_000  # bytes of text in one file, before compression


def build_articles(m):
    """articles/<id>/index.json.gz: [[headword, file, Strong's numbers, gloss]] in the order of the source, and
    articles/<id>/NNN.json.gz: {position in that list: text}, consecutive articles, about 1 MB of text to a file."""
    f = m["_dir"] / m["file"]
    if not f.exists():
        WARN.append(f"lexicon/{m['id']}: {f.name} not found, item skipped")
        return None
    h, folder, rows, part, size, n = hashlib.sha1(), OUT / "articles" / m["id"], [], {}, 0, 0

    def pack(name, obj):
        raw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(raw)
        ALL.update(raw)
        h.update(raw)

    for i, (head, numbers, gloss, text) in enumerate(json.loads(gzip.decompress(f.read_bytes()))):
        if part and size + len(text.encode("utf-8")) > ARTICLE_SHARD:
            pack(f"{n:03d}.json.gz", part)
            part, size, n = {}, 0, n + 1
        part[str(i)] = text
        size += len(text.encode("utf-8"))
        rows.append([head, n, " ".join(numbers), gloss])
    pack(f"{n:03d}.json.gz", part)
    pack("index.json.gz", rows)
    print(f"  articles {m['id']}: {len(rows)} articles in {n + 1} files")
    return public(m, h=h.hexdigest()[:8], features={"articles": len(rows)})


# ---- main ----------------------------------------------------------------------------------------------------
def discover():
    items = []
    for f in sorted(CONTENT.glob("*/*/meta.json")):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            ERR.append(f"{f.relative_to(ROOT)}: invalid JSON ({e})")
            continue
        typ, folder = f.parent.parent.name, f.parent.name
        if typ not in TYPES:
            WARN.append(f"{f.parent.relative_to(ROOT)}: unknown type folder, skipped")
        elif not all(m.get(k) for k in ("id", "type", "name")):
            ERR.append(f"{f.relative_to(ROOT)}: needs id, type and name")
        elif m["id"] != folder or m["type"] != typ:
            ERR.append(f"{f.relative_to(ROOT)}: id/type must match its folder ({typ}/{folder})")
        elif not re.match(r"^[a-z0-9_-]+$", m["id"]):
            ERR.append(f"{f.relative_to(ROOT)}: id may only use a-z 0-9 _ -")
        elif any(Path(str(m[k])).name != m[k] for k in ("file", "basemap") if m.get(k)):
            ERR.append(f"{f.relative_to(ROOT)}: file and basemap must be plain file names in the same folder")
        else:
            check_rights(m, str(f.parent.relative_to(ROOT)))
            m["_dir"] = f.parent
            items.append(m)
    return items


def write_shell():
    """List the files the app needs in data/shell.json, for site/sw.js to store for offline use. Everything in site/
    is taken, so a new module cannot be forgotten. The version changes whenever one of them (or the manifest) does."""
    site, h = ROOT / "site", hashlib.sha1()
    files = []
    for p in sorted(site.rglob("*")):
        rel = p.relative_to(site)
        if (p.is_file() and rel.parts[0] != "data" and rel.as_posix() not in ("sw.js", "build-info.json", "_headers")
                and not any(x.startswith(".") for x in rel.parts)):
            files.append(rel.as_posix())
            h.update(f"{rel.as_posix()}\0".encode() + p.read_bytes())
    files.append("data/manifest.json")
    h.update((OUT / "manifest.json").read_bytes())
    dump(OUT / "shell.json", {"version": h.hexdigest()[:12], "files": files})


def main(argv=None):
    global OUT, PACK
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--data-base", default="", help="public address the app loads data/ files from (the bucket copy, e.g. https://host/prod/); empty means next to the page")
    ap.add_argument("--max-file-kb", type=int, default=2500)
    ap.add_argument("--update-structure", action="store_true", help="accept this build's verse counts (scripts/checks.py)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--pack", action="store_true", help="store the large text shards gzipped (.json.gz); the content is identical")
    ap.add_argument("--site-limit-mb", type=int, default=SITE_LIMIT_MB, help="fail when the built site is larger (the deploy uses the default)")
    ap.add_argument("--bundle", action="store_true", help="join small data files (scripts/bundle.py), as the deploy does")
    args = ap.parse_args(argv)
    OUT = Path(args.out)
    PACK = args.pack
    if OUT.exists():
        shutil.rmtree(OUT)

    items, built, conc = discover(), [], {}
    ids = [m["id"] for m in items]
    for dup in {i for i in ids if ids.count(i) > 1}:
        ERR.append(f"duplicate id {dup!r}: every item id must be unique across all types")
    print(f"Building {len(items)} content items")
    ERR.extend(originals.drift())
    words = lambda m: m["type"] == "lexicon" and str(m.get("file", "")).endswith(".json.gz") and m.get("kind") != "articles"  # noqa: E731
    VOCABULARY.clear()
    HEBREW_TOKENS.clear()
    ORIGINAL_IDS.clear()
    NATIVE_IDS.clear()
    renderings.cache_clear()
    checks.found.clear()
    VOCABULARY.update({m["lang"]: set() for m in items if words(m)})
    # originals first, to check other texts' Strong's numbers; word dictionaries last: they need the words of the texts
    for m in sorted(items, key=lambda m: (words(m), m["type"] != "original")):
        t = m["type"]
        if t in TEXT_TYPES:
            r = build_text(m, conc)
        elif t == "crossrefs":
            r = build_xrefs(m)
        elif t == "parallels":
            r = build_parallels(m)
        elif t == "commentary":
            r = build_commentary(m)
        elif t == "map":
            r = build_map(m)
        elif t == "manuscript":
            r = build_manuscript(m)
        elif t == "lexica":
            r = build_lexica(m)
        elif t == "guide":
            r = build_guide(m)
        elif t == "sermon":
            r = build_sermon(m)
        elif t == "background":
            r = build_background(m)
        elif t == "notes":
            r = build_notes(m)
        elif t == "wordlist":
            r = build_wordlist(m)
        elif t == "people":
            r = build_people(m)
        elif t == "timeline":
            r = build_timeline(m)
        elif t == "syntax":
            r = build_syntax(m)
        elif m.get("kind") == "articles":
            r = build_articles(m)
        elif words(m):
            r = build_word_dictionary(m)
        elif m.get("kind") == "strongs":
            r = build_strongs(m)
        elif m.get("kind") == "dictionary":
            r = build_dictionary(m)
        else:
            ERR.append(f"lexicon/{m['id']}: kind must be 'strongs' or 'dictionary'")
            r = None
        if r:
            built.append((m, r))
            if t in TEXT_TYPES:
                print(f"  {t} {m['id']}: {len(r['books'])} books{', word-tagged' if r['features']['tagged'] else ''}")

    for (oid, L, s), data in conc.items():
        dump_packed(OUT / "conc" / oid / L / f"{s:03d}.json", data)

    ERR.extend(checks.shards(OUT, built))
    ERR.extend(checks.source_audits())
    errors, warnings = checks.compare_baseline(args.update_structure)
    ERR.extend(errors)
    WARN.extend(warnings)

    order = {t: i for i, t in enumerate(TYPES)}
    built.sort(key=lambda x: (order[x[0]["type"]], x[0].get("order", 99), x[0]["name"]))
    # Book list: the text with the most canonical (66-book) books defines the order and chapter counts, so a Latin
    # Vulgate or a Bible with deuterocanonical books does not decide it for everyone. Books found only in other
    # texts (deuterocanon, extras) are appended after the canon in a fixed order.
    texts = [m for m, _ in built if "_chapters" in m]
    books = []
    if texts:
        def canon_count(m):
            return sum(1 for b in m["_chapters"] if b in NAMES)
        rank = {t: i for i, t in enumerate(TEXT_TYPES)}
        primary = max(texts, key=lambda m: (canon_count(m), -rank[m["type"]], len(m["_chapters"]) == canon_count(m)))
        chapters = dict(primary["_chapters"])
        usual = dict(chapters)
        for m in texts:  # a chapter only some editions print (Daniel 13, Esther 11) must still be reachable
            for b, n in m["_chapters"].items():
                chapters[b] = max(chapters.get(b, 0), n)
                usual.setdefault(b, n)
        names = {**NAMES, **APOCRYPHA}
        known = [b for b in ORDER if b in chapters] + [b for b in APOCRYPHA if b in chapters]
        known += sorted(b for b in chapters if b not in known)
        books = [{"id": b, "name": names.get(b, b), "ch": chapters[b], "t": "OT" if b in OT else ("NT" if b in NAMES else "AP"),
                  **({"plan": usual[b]} if chapters[b] > usual[b] else {}),  # reading plans keep to the usual chapters
                  # the texts that have a chapter 0 of this book (Sirach: Brenton). Only these make "Sir 0" a chapter.
                  **({"zero": z} if (z := [m["id"] for m in texts if b in m["features_zero"]]) else {})}
                 for b in known]
    else:
        ERR.append("No Bible text found: the content/ folders have their meta.json but no data files. Run: bash scripts/migrate_from_old_repo.sh (copies from the old repo), or add a text with python3 scripts/admin.py add bible ...")
    base = args.data_base.strip()
    if base and not re.match(r"^https://[^/\s]+/(\S*/)?$", base):
        sys.exit(f"--data-base must be an https address ending with /, got {base!r}")
    joined = connections.build(OUT, CONTENT, ROOT / "sources", built)
    ALL.update(joined.encode())
    if args.bundle and not ERR:  # last: the checks and connections.py read the files one by one
        bundle(OUT, [r for _, r in built])
    dump(OUT / "manifest.json", {"build": ALL.hexdigest()[:8], "connections": joined, **({"dataBase": base} if base else {}), "books": books, "items": [r for _, r in built]})
    write_shell()

    files = sorted(((p.stat().st_size, p) for p in OUT.rglob("*") if p.is_file()), reverse=True) if OUT.exists() else []
    if files:
        print(f"\n{len(files)} files, {sum(s for s, _ in files) / 1e6:.1f} MB uncompressed. Largest:")
        for size, p in files[:4]:
            print(f"  {size / 1024:8.0f} KB  {p.relative_to(OUT)}")
    total = sum(s for s, _ in files) / 1e6
    if total > args.site_limit_mb:
        ERR.append(f"the site is {total:.0f} MB; over {args.site_limit_mb} MB, prod/ and stage/ no longer fit together in the 5 GB bucket")
    for w in WARN:
        print("warning:", w)
    for e in ERR:
        print("ERROR:", e)
    if ERR:
        sys.exit(1)
    # OpenBible's region outlines are kept whole, unmodified and fetched one at a time, so they are exempt from the budget
    files = [f for f in files if "regions" not in f[1].relative_to(OUT).parts[:3] or f[1].relative_to(OUT).parts[0] != "map"]
    if args.strict and files and files[0][0] > args.max_file_kb * 1024:
        sys.exit(f"File over {args.max_file_kb} KB budget: {files[0][1].relative_to(OUT)}")


if __name__ == "__main__":
    main()
