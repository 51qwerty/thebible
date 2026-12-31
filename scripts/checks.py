"""Checks build.py runs on what it has written (docs/DATA_VERIFICATION.md, stages S2, S3 and S5). Standard library only.

They read the shards back from disk and compare them with content/, so a verse that is dropped, repeated, altered or
put in the wrong order on the way fails the build. Nothing here imports the importers, versify.py or cleanup.py.

Verse counts that differ from the King James are listed in config/verify/structure.json. After a change that is meant
to move or remove verses, look at the differences and run:

    python3 scripts/build.py --update-structure
"""
import collections
import gzip
import json
from pathlib import Path

from canon import APOCRYPHA, NAMES, ORDER

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "config" / "verify" / "structure.json"
KJV = ROOT / "sources" / "versification" / "eng.json"
# Hebrew verses that divide inside an English verse: the only verses allowed to be shown in two places
SPLIT = {"1Kgs.18.34", "1Kgs.20.3", "1Kgs.22.21", "Isa.63.19", "Ps.13.6"}
# Greek editions end 2 Corinthians 13 at verse 13; the chapter is compared as a whole
WHOLE_CHAPTERS = {("2Cor", 13)}
# USFM codes of the 66 books in order, to read the King James verse counts
USFM = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL "
        "AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB "
        "JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()

# Verses read by a person once: the guard against a renumbering that is consistently off (stage S6)
GOLDEN = ROOT / "config" / "verify" / "golden.json"

# Chapter 0 (the Prologue of Sirach in Brenton). In memory it is a one-chapter "book" named ZERO + id; in a shard it is the
# book's "c0" (chapters 1 and up stay in "c", at index chapter - 1). Only texts that have one say so (features.zero).
ZERO = "0:"

found = {}  # text id -> what differs from the King James in the text just built


def kjv_counts():
    table = json.loads(KJV.read_text(encoding="utf-8"))["maxVerses"]
    counts = {(book, c): int(n) for code, book in zip(USFM, ORDER) for c, n in enumerate(table[code], 1)}
    counts.update({("3John", 1): 14, ("Rev", 12): 17})
    return counts


def chars(verse):
    """A verse's characters without white space."""
    if not verse:
        return ""
    if not isinstance(verse, str):
        verse = "".join(t[0] + (t[1] if len(t) > 1 else "") for t in verse)
    return "".join(verse.split())


def _chapters(books):
    """(book, chapter number, verses) in reading order: a ZERO book is chapter 0 of the book it names, read before chapter 1."""
    for b, chapters in books.items():
        if b.startswith(ZERO):
            continue
        if ZERO + b in books:
            yield b, 0, books[ZERO + b][0]
        for c, chapter in enumerate(chapters, 1):
            yield b, c, chapter
    for b, chapters in books.items():  # chapter 0 of a book that has no other chapter
        if b.startswith(ZERO) and b[len(ZERO):] not in books:
            yield b[len(ZERO):], 0, chapters[0]


def _verses(books):
    for b, c, chapter in _chapters(books):
        for v, verse in enumerate(chapter, 1):
            if verse is not None:
                yield b, c, v, chars(verse)


def read_json(path):
    """A shard written by build.dump (path as given) or build.dump_packed (the same name plus .gz)."""
    gz = path.with_name(path.name + ".gz")
    if gz.exists():
        return json.loads(gzip.decompress(gz.read_bytes()).decode("utf-8"))
    return json.loads(path.read_text(encoding="utf-8"))


def read_shards(folder, books):
    out = {}
    for b in books:
        data = read_json(folder / f"{b}.json")
        out[b] = data["c"]
        if "c0" in data:
            out[ZERO + b] = [data["c0"]]
    return out


def text(item, source, site, places):
    """Errors in one text. `source` holds the verses in the content file's own numbering (after cleanup), `site` what
    was read back from the shards, `places` {own ref: (English ref, offset)} where the numbering was converted."""
    errors = []
    have = {(b, c, v): s for b, c, v, s in _verses(site)}
    before = collections.Counter()
    for *_, s in _verses(source):
        before.update(s)
    after = collections.Counter()
    for s in have.values():
        after.update(s)
    if before != after:
        errors.append(f"characters lost {''.join((before - after).elements())[:40]!r} or gained "
                      f"{''.join((after - before).elements())[:40]!r} between content/ and the shards")

    last, seen = {}, {}  # per book: the latest place; per place: how far into it the verses before have reached
    wrong, disorder = [], []
    for b, c, v, s in _verses(source):
        ref = f"{b}.{c}.{v}"
        if (b, c) in WHOLE_CHAPTERS and places:
            continue
        new = places.get(ref, (ref, 0))[0] if places else ref
        eb, ec, ev = new.rsplit(".", 2)
        key = (eb, int(ec), int(ev))
        hay, start = have.get(key, ""), seen.get(key, 0)
        at = hay.find(s, start)
        if at < 0 and ref in SPLIT:
            hay += have.get((key[0], key[1], key[2] + 1), "") or have.get((key[0], key[1] + 1, 1), "")
            at = hay.find(s)
        if at < 0:
            wrong.append(f"{ref} at {new}")
        else:
            seen[key] = at + len(s)
        if key < last.get(eb, key):
            disorder.append(f"{ref} at {new}")
        last[eb] = max(key, last.get(eb, key))
    for b, c in WHOLE_CHAPTERS:
        a, z = (("".join(chars(v) for v in x[b][c - 1]) if b in x and len(x[b]) >= c else "") for x in (source, site))
        if a != z:
            wrong.append(f"{b} {c}")
    if wrong:
        errors.append(f"{len(wrong)} verses are not where their number says, e.g. {', '.join(wrong[:5])}")
    if disorder:
        errors.append(f"{len(disorder)} verses are out of order, e.g. {', '.join(disorder[:5])}")
    return [f"{item}: {e}" for e in errors]


def golden(item, site):
    errors = []
    for text_id, ref, start in json.loads(GOLDEN.read_text(encoding="utf-8")) if GOLDEN.exists() else []:
        if text_id == item:
            book, c, v = ref.rsplit(".", 2)
            try:
                chapter = site[book][int(c) - 1] if int(c) else site[ZERO + book][0]  # chapter 0 is held beside its book
                verse = chapter[int(v) - 1]
            except (KeyError, IndexError):
                verse = None
            if not chars(verse).startswith("".join(start.split())):
                errors.append(f"{item}: {ref} should begin {start!r}")
    return errors


def structure(site, cleaned):
    """What differs from the King James: verses missing or added per chapter, the other books' verse counts, and how
    many verses the clean-up changed."""
    zero = {b[len(ZERO):]: sum(1 for v in ch[0] if v) for b, ch in site.items() if b.startswith(ZERO)}
    site = {b: ch for b, ch in site.items() if not b.startswith(ZERO)}
    counts, out = kjv_counts(), {"books": " ".join(site), "cleaned": cleaned, "differs": {}, "other": {}}
    if zero:  # only a text with a chapter 0 has this key, so no other text can gain one unnoticed
        out["zero"] = zero
    for b, chapters in site.items():
        if b not in NAMES:
            out["other"][b] = [sum(1 for v in ch if v) for ch in chapters]
            continue
        for c in range(1, max(len(chapters), max(n for x, n in counts if x == b)) + 1):
            chapter = chapters[c - 1] if c <= len(chapters) else []
            here = {v for v, verse in enumerate(chapter, 1) if verse}
            want = set(range(1, counts.get((b, c), 0) + 1))
            if here != want:
                out["differs"][f"{b}.{c}"] = " ".join(x for x in (_ranges("-", want - here), _ranges("+", here - want)) if x)
    return out


def _ranges(sign, numbers):
    out = []
    for n in sorted(numbers):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return " ".join(f"{sign}{a}" if a == z else f"{sign}{a}..{z}" for a, z in out)


def books_known(item, order):
    errors = [f"{item}: unknown book {b!r}" for b in order if b not in NAMES and b not in APOCRYPHA]
    canon = [b for b in order if b in NAMES]
    if canon != [b for b in ORDER if b in canon]:
        errors.append(f"{item}: books are not in canonical order")
    return errors


def compare_baseline(update):
    """(errors, warnings) from the structure found in this build against the committed list."""
    old = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    if update:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps(dict(sorted(found.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return [], []
    errors, warnings = [], []
    for item, now in sorted(found.items()):
        was = old.get(item)
        if was is None:
            warnings.append(f"{item}: not in config/verify/structure.json, so its verse counts are not checked "
                            "(build.py --update-structure)")
            continue
        for part in ("books", "cleaned"):
            if was[part] != now[part]:
                errors.append(f"{item}: {part} changed from {str(was[part])[:80]!r} to {str(now[part])[:80]!r}")
        for part in ("differs", "other", "zero"):
            was.setdefault(part, {})
            keys = sorted(k for k in set(was[part]) | set(now.get(part, {})) if was[part].get(k) != now.get(part, {}).get(k))
            if keys:
                errors.append(f"{item}: verse numbers changed in {len(keys)} places, e.g. "
                              + ", ".join(f"{k} ({was[part].get(k)} -> {now.get(part, {}).get(k)})" for k in keys[:4]))
    return errors, warnings


# ---- shards ---------------------------------------------------------------------------------------------------
def _files(folder):
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} if folder.exists() else set()


def _packed(folder):
    out, keys = {}, 0
    for p in folder.glob("*.json.gz"):
        part = json.loads(gzip.decompress(p.read_bytes()))
        prefix = "".join(chr(int(x, 16)) for x in p.name[: -len(".json.gz")].split("-"))
        stray = [k for k in part if not k.startswith(prefix)]
        keys += len(part) + len(stray)
        out.update({k: v for k, v in part.items() if k not in stray})
    return out, keys


def _gz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def _place(osis):
    """"Rev.14.4" -> (14, 4, 14, 4); "Ps.23" -> (23, 0, 23, 0); "Isa.40-Isa.41" -> (40, 0, 41, 0): v and ve 0 are a whole chapter."""
    a, _, z = osis.partition("-")
    x = a.split(".")[1:]
    c, v = int(x[0]), int(x[1]) if len(x) > 1 else 0
    y = z.split(".")[1:] if z else None
    return (c, v, int(y[0]), int(y[1]) if len(y) > 1 else 0) if y else (c, v, c, v)


def sermons(folder, m, r, name):
    """The packed sermon files, unpacked, must hold exactly what content/ holds: every sermon in the list, its text
    unchanged, and one entry in the passage index for every passage that was read (and no other). One volume of
    content/ and one text file are in memory at a time."""
    errors, osis, places, order = [], {}, collections.Counter(), []
    index = _gz(folder / "index.json.gz")
    rows = {x[0]: x for x in index["list"]}
    cached = (None, None)
    for f in sorted(m["_dir"].glob("vol-*.json")):
        for s in json.loads(f.read_text(encoding="utf-8"))["sermons"]:
            order.append(s["id"])
            osis[s["id"]] = s["osis"]
            for ref in s["osis"]:
                places[ref.split(".")[0]] += 1
            x = rows.get(s["id"])
            if not x or x[1] != s["title"] or x[2] != s["vol"]:
                errors.append(f"{name}: sermon {s['id']} is missing from the list or its title or volume differs")
                continue
            if cached[0] != x[4]:
                cached = (x[4], _gz(folder / "s" / f"{x[4]}.json.gz"))
            if cached[1].get(s["id"]) != {"n": s["n"], "quote": s["quote"], "ref": s["ref"], "osis": s["osis"], "blocks": s["blocks"]}:
                errors.append(f"{name}: sermon {s['id']} differs from content/ after packing")
    if [x[0] for x in index["list"]] != order:
        errors.append(f"{name}: the list is not the sermons of content/, in order ({len(rows)} against {len(order)})")
    held = sum(len(_gz(p)) for p in (folder / "s").glob("*.json.gz"))
    if held != len(order):
        errors.append(f"{name}: text files hold {held} sermons, content/ {len(order)}")
    found = collections.Counter()
    for p in (folder / "by").glob("*.json.gz"):
        book = p.name[: -len(".json.gz")]
        entries = _gz(p)
        found[book] = len(entries)
        for i, c, v, ec, ve in entries:
            if (c, v, ec, ve) not in {_place(o) for o in osis.get(i, []) if o.split(".")[0] == book}:
                errors.append(f"{name}: {i} is listed under {book} at {c}:{v}, which its text does not name")
                break
    for b, n in places.items():
        if not found[b] or found[b] > n:
            errors.append(f"{name}: {b} has {found[b]} entries in the passage index, content/ names {n} passages")
    if sorted(found) != r["features"]["by"]:
        errors.append(f"{name}: the books in the passage index differ from the manifest")
    return errors


def background_doc(m, w, lang):
    """One work of a background item in one language, from content/ (the large ones are gzipped there)."""
    f = m["_dir"] / f"{w['id']}.{lang}.{w.get('ext', 'json')}"
    return json.loads(gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes())


def background(folder, m, name):
    """The packed books must hold exactly what content/ holds, book for book."""
    errors, want = [], {"index.json.gz"}
    for w in m["works"]:
        for lang in w["langs"]:
            d = background_doc(m, w, lang)
            for i, b in enumerate(d["books"]):
                f = f"{w['id']}.{lang}.{i}.json.gz"
                want.add(f)
                if not (folder / f).exists() or _gz(folder / f) != {"front": d["front"] if i == 0 else [], "nodes": b["nodes"]}:
                    errors.append(f"{name}: {f} differs from content/")
    if _files(folder) != want:
        errors.append(f"{name}: files differ from the list of works: {sorted(_files(folder) ^ want)[:5]}")
    return errors


def shards(out, items):
    """Errors in the written files: each must be expected, and together they must hold what content/ holds.
    `items` is [(meta with _dir, manifest entry)]."""
    errors, conc = [], collections.defaultdict(dict)
    packed = {m["id"] for m, r in items if r.get("features", {}).get("packed")}
    for m, r in items:
        name, i = f"{m['type']}/{m['id']}", m["id"]
        if m["type"] in ("bible", "translation", "original"):
            gz = ".gz" if r["features"].get("packed") else ""
            expected = {f"{b}.json{gz}" for b in r["books"]}
            expected |= {f"{f}.json" for f, key in (("red", "red"), ("native", "native")) if r["features"].get(key)}
            expected |= {f"{b}.extra.json{gz}" for b in r["features"].get("extra", [])}  # headings and footnotes
            if _files(out / "text" / i) != expected:
                errors.append(f"{name}: files differ from the book list: {sorted(_files(out / 'text' / i) ^ expected)[:5]}")
            if m["type"] == "original":
                for b, c, chapter in _chapters(read_shards(out / "text" / i, r["books"])):
                    for v, verse in enumerate(chapter, 1):
                        for t in verse if isinstance(verse, list) else []:
                            for sid in (t[2].split() if len(t) > 2 else []):
                                conc[(i, sid[0])].setdefault(sid, set()).add(f"{b}.{c}.{v}")
        elif m["type"] == "commentary":
            f = m["_dir"] / m.get("file", "commentary.json")
            data = json.loads(gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes())
            gz = ".gz" if r["features"].get("packed") else ""
            want = {f"{b}/{c}.json{gz}": e for b, chapters in data.items() for c, e in chapters.items()}
            folder = out / "commentary" / i
            have = {f for f in _files(folder) if not f.startswith("_search/")}  # the search index is built, not content
            if have != set(want):
                errors.append(f"{name}: chapter files differ from content/: {sorted(have ^ set(want))[:5]}")
            elif any(read_json(folder / f.removesuffix(".gz")) != e for f, e in want.items()):
                errors.append(f"{name}: a chapter file differs from content/")
        elif m["type"] == "notes":
            want = {f.name: f.read_bytes() for f in m["_dir"].glob("*.json.gz")}
            have = {f: (out / "notes" / i / f).read_bytes() for f in _files(out / "notes" / i)}
            titles = have.pop("titles.json", None)  # built from the articles, for the works that have them
            if "articles.json.gz" in want:
                articles = json.loads(gzip.decompress(want["articles.json.gz"]))
                if titles is None or json.loads(titles) != {k: {"title": a["title"]} for k, a in articles.items()}:
                    errors.append(f"{name}: titles.json does not give the articles' titles")
            elif titles is not None:
                errors.append(f"{name}: titles.json without articles")
            if have != want:
                errors.append(f"{name}: the files differ from content/: {sorted(set(want) ^ set(have))[:5]}")
        elif m["type"] == "sermon":
            errors += sermons(out / "sermon" / i, m, r, name)
        elif m["type"] == "background":
            errors += background(out / "background" / i, m, name)
        elif m["type"] == "parallels":
            data = json.loads((m["_dir"] / m.get("file", "parallels.json")).read_text(encoding="utf-8"))
            if json.loads((out / "parallels" / i / "groups.json").read_text(encoding="utf-8")) != data["groups"]:
                errors.append(f"{name}: groups.json differs from content/")
        elif m["type"] == "crossrefs":
            data = json.loads((m["_dir"] / m.get("file", "xrefs.json")).read_text(encoding="utf-8"))
            got = {}
            for f in sorted(x for x in _files(out / "xrefs" / i) if "/" not in x):  # not by/
                part = json.loads((out / "xrefs" / i / f).read_text(encoding="utf-8"))
                errors += [f"{name}: {ref} is in the file for {f}" for ref in part if ref.split(".")[0] + ".json" != f]
                got.update(part)
            if got != data:
                errors.append(f"{name}: the files do not add up to content/ ({len(data)} entries, {len(got)} written)")
        elif m["type"] == "people":
            want = {f.name: f.read_bytes() for f in m["_dir"].glob("*.json.gz")}
            have = {f: (out / "people" / i / f).read_bytes() for f in _files(out / "people" / i)}
            if have != want:
                errors.append(f"{name}: the files differ from content/: {sorted(set(want) ^ set(have))[:5]}")
        elif m["type"] == "timeline":
            if (out / "timeline" / i / "events.json.gz").read_bytes() != (m["_dir"] / "events.json.gz").read_bytes():
                errors.append(f"{name}: events.json.gz differs from content/")
        elif m["type"] == "syntax":
            errors += syntax(out, i, r, name)
        elif r.get("features", {}).get("articles"):
            want = json.loads(gzip.decompress((m["_dir"] / m["file"]).read_bytes()))
            folder = out / "articles" / i
            rows = json.loads(gzip.decompress((folder / "index.json.gz").read_bytes()))
            got = {}
            for f in sorted({row[1] for row in rows}):
                got.update(json.loads(gzip.decompress((folder / f"{f:03d}.json.gz").read_bytes())))
            if ([[x[0], " ".join(x[1]), x[2]] for x in want] != [[x[0], x[2], x[3]] for x in rows]
                    or got != {str(n): x[3] for n, x in enumerate(want)}):
                errors.append(f"{name}: the files do not add up to content/")
        elif m["type"] == "wordlist":
            data = json.loads(gzip.decompress((m["_dir"] / m["file"]).read_bytes()))
            for part in ("e", "f"):
                got = _packed(out / "words" / i / part)[0] if data[part] else {}
                if got != data[part]:
                    errors.append(f"{name}: the {part} pieces do not add up to content/")
        elif r.get("features", {}).get("words"):
            want = collections.Counter((h, t) for h, t, _ in json.loads(gzip.decompress((m["_dir"] / m["file"]).read_bytes())))
            got, keys = _packed(out / "dict" / i / "e")
            missing = sum(want.values()) - sum(len(v) for v in got.values())
            extra = sum((collections.Counter((h, t) for v in got.values() for h, t in v) - want).values())
            if keys != len(got) or extra or not 0 <= missing <= 5:  # a headword of punctuation only has no key
                errors.append(f"{name}: shards do not add up to content/ ({missing} missing, {extra} altered)")
    for (oid, lang), refs in conc.items():
        got = {}
        for f in (out / "conc" / oid / lang).glob("*"):
            if not f.name.endswith(".json.gz" if oid in packed else ".json"):
                errors.append(f"conc/{oid}: unexpected file {f.name}")
                continue
            part = read_json(f.with_name(f.name.removesuffix(".gz")))
            errors += [f"conc/{oid}: {sid} is in the wrong file" for sid in part if (int(sid[1:]) - 1) // 100 != int(f.name.split(".")[0])]
            got.update({sid: set(v) for sid, v in part.items()})
        if got != refs:
            errors.append(f"conc/{oid}/{lang}: the concordance differs from one made from the text shards")
    return errors


def syntax(out, i, r, name):
    """Every verse has as many words as in the text it belongs to, and every reference and tree names words that exist."""
    errors = []
    for b, chapters in read_shards(out / "text" / r["text"], r["books"]).items():
        lengths = {(c, v): len(verse or []) for c, ch in enumerate(chapters, 1) for v, verse in enumerate(ch, 1)}
        for c, ch in enumerate(chapters, 1):
            d = json.loads(gzip.decompress((out / "syntax" / i / b / f"{c}.json.gz").read_bytes()))
            if [len(v) for v in d["w"]] != [len(v or []) for v in ch]:
                errors.append(f"{name}: {b} {c} does not have the words of {r['text']}")
            for t in (t for v in d["w"] for w in v if w for x in w[2:] if x for t in x):
                *other, tc, tv, ti = t.split(".")
                if not other and int(ti) >= lengths.get((int(tc), int(tv)), 0):
                    errors.append(f"{name}: {b} {c} names {t}, which is not there")
            errors += [f"{name}: a sentence of {b} {c} runs past its verse" for slices, _ in d["s"]
                       if any(s[2] + s[3] > lengths.get((s[0], s[1]), 0) for s in slices)]
    return errors[:5]


# ---- audits of the importers against the raw sources (scripts/verify/*.py), the cheap ones ---------------------------------
def source_audits():
    """Errors from re-reading the raw files of Brenton, the Byzantine text, the Textus Receptus, the SBLGNT apparatus, Calvin
    and Rashi, the background texts and the study notes against content/."""
    import contextlib
    import importlib.util
    import io
    errors = []
    for name in ("brenton", "byz", "tr", "apparatus", "background", "notes", "commentaries", "ccel", "lxx_greek", "tyndale", "ccel_daily", "people", "timeline", "syntax"):
        spec = importlib.util.spec_from_file_location(f"audit_{name}", ROOT / "scripts" / "verify" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            spec.loader.exec_module(mod)
            failed = mod.main()
        if failed:
            errors.append(f"verify/{name}: {buf.getvalue().strip().splitlines()[-1][:200]} (python3 scripts/verify/{name}.py)")
    return errors
