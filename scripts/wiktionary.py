#!/usr/bin/env python3
"""Secondary dictionaries from Wiktionary (CC BY-SA), used where the printed dictionaries have no entry.

  wiktionary.py fetch [LANG ...]   download Wiktextract's extracts (several GB) and keep the lines of the site's languages
  wiktionary.py import [LANG ...]  build content/wordlist/wiktionary-<lang>/ for the words that occur in the site's texts

`fetch` writes complete, unchanged lines to wiktionary-cache/ (gitignored) and records each download in
config/wiktionary.json. `import` keeps the complete lines it used in sources/wiktionary/.

Languages with their own Wiktextract edition get definitions in that language; the others come from the English edition,
so their definitions are in English."""
import gzip
import hashlib
import io
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lang_rules import fold  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "wiktionary-cache"
CONFIG = ROOT / "config" / "wiktionary.json"
BASE = "https://kaikki.org/dictionary/"
NATIVE = ["es", "pt", "de", "ru", "it", "nl", "pl", "cs", "ja", "ko", "vi", "fr", "el"]
ENGLISH = ["en", "he", "hu", "sv", "da", "nb", "nn", "sw", "chr", "tl", "la"]  # read from the English edition
# Also from the English edition, added later: a download and pin of their own, so the earlier pin stays as it was.
MORE = ["eo", "hi", "hr", "uk", "fi", "sr", "is", "et", "zh", "yo", "ht", "pa", "my", "ar", "fa", "bn",
        "enm", "haw", "lt", "sk", "ln", "ur", "ceb", "tw", "gu"]
GREEK = ["grc"]  # Ancient Greek: its own extract from the English edition (LOOK-01)
GREEK_URL = BASE + "Ancient%20Greek/kaikki.org-dictionary-AncientGreek.jsonl"
# Norwegian entries aren't split by written standard; Croatian and Serbian are filed as Serbo-Croatian, Twi also as Akan
ALSO = {"nb": ["no"], "nn": ["no"], "hr": ["sh"], "sr": ["sh"], "tw": ["ak"]}


class Hashing(io.RawIOBase):
    """The download as a stream, hashed as it is read."""
    def __init__(self, raw):
        self.raw, self.sha, self.size = raw, hashlib.sha256(), 0

    def readable(self):
        return True

    def readinto(self, b):
        data = self.raw.read(len(b))
        b[:len(data)] = data
        self.sha.update(data)
        self.size += len(data)
        return len(data)


def edition(name, url, langs):
    """Stream one extract and split the lines of `langs` into wiktionary-cache/<lang>.jsonl.gz."""
    CACHE.mkdir(exist_ok=True)
    wanted = {code: lang for lang in langs for code in [lang, *ALSO.get(lang, [])]}
    outs = {lang: gzip.open(CACHE / f"{lang}.part", "wb", compresslevel=1) for lang in langs}
    counts = dict.fromkeys(langs, 0)
    req = urllib.request.Request(url, headers={"User-Agent": "dictionary-build-script"})
    with urllib.request.urlopen(req, timeout=120) as r:
        stream = Hashing(r)
        modified, expected = r.headers.get("Last-Modified"), r.headers.get("Content-Length")
        plain = io.BufferedReader(stream, 1 << 20)
        with (plain if not url.endswith(".gz") else gzip.GzipFile(fileobj=plain)) as lines:  # per-language extracts are not packed
            for line in lines:
                code = json.loads(line).get("lang_code")
                if code in wanted:
                    for lang in {code} & set(langs) or [x for x in langs if code in ALSO.get(x, [])]:
                        outs[lang].write(line)
                        counts[lang] += 1
    for f in outs.values():
        f.close()
    if expected and stream.size != int(expected):
        raise OSError(f"{name}: read {stream.size} of {expected} bytes")
    for lang in langs:
        (CACHE / f"{lang}.part").rename(CACHE / f"{lang}.jsonl.gz")
    pins = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    pins[name] = {"url": url, "bytes": stream.size, "sha256": stream.sha.hexdigest(), "last_modified": modified, "lines": counts}
    CONFIG.write_text(json.dumps(pins, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{name}: {counts}", flush=True)


# ---- import ------------------------------------------------------------------------------------------------------
TEXTS = ("bible", "translation", "original", "commentary", "guide", "sermon", "background", "notes")
NAMES = {"en": "English", "es": "Spanish", "pt": "Portuguese", "de": "German", "ru": "Russian", "it": "Italian", "nl": "Dutch",
         "pl": "Polish", "cs": "Czech", "ja": "Japanese", "ko": "Korean", "vi": "Vietnamese", "he": "Hebrew", "hu": "Hungarian",
         "sv": "Swedish", "da": "Danish", "nb": "Norwegian Bokmål", "nn": "Norwegian Nynorsk", "sw": "Swahili", "chr": "Cherokee",
         "tl": "Tagalog", "la": "Latin", "grc": "Ancient Greek", "fr": "French", "el": "Greek", "eo": "Esperanto",
         "hi": "Hindi", "hr": "Croatian", "uk": "Ukrainian", "fi": "Finnish", "sr": "Serbian", "is": "Icelandic",
         "et": "Estonian", "zh": "Chinese", "yo": "Yoruba", "ht": "Haitian Creole", "pa": "Punjabi", "my": "Burmese",
         "ar": "Arabic", "fa": "Persian", "bn": "Bengali", "enm": "Middle English", "haw": "Hawaiian",
         "lt": "Lithuanian", "sk": "Slovak", "ln": "Lingala", "ur": "Urdu", "ceb": "Cebuano", "tw": "Twi", "gu": "Gujarati"}
WORD = re.compile(r"(?:[^\W\d_]|[\u0300-\u036f\u0591-\u05c7\u3099\u309a'’-])+")
SKIP_FORMS = {"romanization", "table-tags", "inflection-template", "class", "transliteration"}
# For the languages added later: every combining mark is part of its word (Indian and Burmese vowel signs are marks),
# and so are the two zero-width joiners.
MARKS = "".join(chr(i) for i in range(0x300, 0x10000) if unicodedata.category(chr(i)).startswith("M"))
MARKED_WORD = re.compile("(?:[^\\W\\d_]|[" + MARKS + "\u200c\u200d'’-])+")
MARKED = set(MORE) | {"fr", "el"}
SPANS = {"ja", "zh", "my"}  # headwords are looked for inside runs of text: words aren't set apart by spaces
MAX_SPAN = 8  # longest headword looked for inside a run


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def vocabulary(only=()):
    """{lang: set of folded words} of every text on the site (or of the languages in `only`); for ja and ko the runs of
    characters as written."""
    found = {lang: set() for lang in only or NATIVE + ENGLISH + MORE + GREEK}
    for kind in TEXTS:
        for meta in sorted((ROOT / "content").glob(f"{kind}/*/meta.json")):
            default = json.loads(meta.read_text(encoding="utf-8")).get("lang") or "en"
            for f in sorted(meta.parent.rglob("*.json*")):
                if f == meta:
                    continue
                part = re.search(r"\.(en|grc)\.json", f.name)  # background texts hold one file per language
                lang = part.group(1) if part and kind == "background" else default.split("-")[0]
                if lang not in found:
                    continue
                data = f.read_bytes()
                for s in strings(json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)):
                    found[lang].update((MARKED_WORD if lang in MARKED else WORD).findall(unicodedata.normalize("NFC", s)))
    # each spelling is folded once: the texts repeat their words millions of times
    return {lang: {key for key in (fold(w, lang) for w in words) if key} for lang, words in found.items()}


def matcher(lang, words):
    """key -> does it occur in the texts? Japanese has no spaces and Korean words carry particles; Vietnamese words are
    often several syllables, each written apart."""
    if lang in SPANS:
        inside = {w[i:j] for w in words for i in range(len(w)) for j in range(i + 1, min(len(w), i + MAX_SPAN) + 1)}
        return inside.__contains__
    if lang == "ko":
        starts = {w[:j] for w in words for j in range(1, len(w) + 1)}
        return starts.__contains__
    if lang == "vi":
        return lambda key: all(part in words for part in key.split(" "))
    return words.__contains__


def forms_of(entry):
    return [f["form"] for f in entry.get("forms", []) if f.get("form") and not SKIP_FORMS & set(f.get("tags", []))]


def lemmas_of(entry):
    return [x["word"] for s in entry.get("senses", []) for k in ("form_of", "alt_of") for x in s.get(k, []) if x.get("word")]


def lines(lang):
    with gzip.open(CACHE / f"{lang}.jsonl.gz", "rb") as f:
        for line in f:
            yield line, json.loads(line)


def convert(lang, words, keep):
    """(entries, links) from the cached lines, writing the lines used to `keep`.
    entries: {key: [[headword, part of speech, [definition, ...]]]}; links: {form met in a text: [keys]}."""
    occurs = matcher(lang, words)
    wanted, links = set(), {}
    for _, e in lines(lang):  # which headwords are needed: those in the texts, and those their forms lead back to
        key = fold(e.get("word", ""), lang)
        if not key:
            continue
        met = [k for k in (fold(f, lang) for f in forms_of(e)) if k and k != key and (occurs(k) if lang in SPANS else k in words)]
        for k in met:
            links.setdefault(k, []).append(key)
        if met:
            wanted.add(key)
        if occurs(key):
            wanted.add(key)
            for lemma in (fold(x, lang) for x in lemmas_of(e)):
                if lemma and lemma != key:
                    wanted.add(lemma)
                    links.setdefault(key, []).append(lemma)
    entries = {}
    for line, e in lines(lang):
        key = fold(e.get("word", ""), lang)
        if key not in wanted:
            continue
        glosses = list(dict.fromkeys(s["glosses"][-1].strip() for s in e.get("senses", []) if s.get("glosses")))
        if glosses:
            entries.setdefault(key, []).append([e["word"], e.get("pos", ""), glosses])
            keep.write(line)
    links = {k: [x for x in dict.fromkeys(v) if x in entries][:3] for k, v in links.items()}
    return entries, {k: v for k, v in links.items() if v}


def packed(obj):
    return gzip.compress(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"), 9, mtime=0)


def build(only):
    words = vocabulary(only)
    pins = json.loads(CONFIG.read_text(encoding="utf-8"))
    (ROOT / "sources" / "wiktionary").mkdir(parents=True, exist_ok=True)
    for lang in only or NATIVE + ENGLISH + MORE + GREEK:
        if not words[lang] or not (CACHE / f"{lang}.jsonl.gz").exists():
            print(f"{lang}: no texts or not downloaded, skipped")
            continue
        raw = io.BytesIO()
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as keep:
            entries, links = convert(lang, words[lang], keep)
        if not entries:
            print(f"{lang}: no entries, skipped")
            continue
        src = ROOT / "sources" / "wiktionary"
        for old in src.glob(f"{lang}.*jsonl.gz"):
            old.unlink()
        data, size = raw.getvalue(), 45_000_000  # git hosts refuse very large files: parts of one gzip stream
        parts = [data[i:i + size] for i in range(0, len(data), size)]
        for n, part in enumerate(parts):
            (src / (f"{lang}.jsonl.gz" if len(parts) == 1 else f"{lang}.{n}.jsonl.gz")).write_bytes(part)
        native = lang in NATIVE or lang == "en"
        pin = pins[lang if lang in NATIVE or lang in GREEK else "english-more" if lang in MORE else "english"]
        ident = f"wiktionary-{lang}"
        folder = ROOT / "content" / "wordlist" / ident
        folder.mkdir(parents=True, exist_ok=True)
        gloss = lang if native else "en"
        meta = {"id": ident, "type": "wordlist", "name": f"Wiktionary: {NAMES[lang]}" + ("" if native else " (definitions in English)"),
                "lang": lang, "gloss_lang": gloss, "license": "CC BY-SA 4.0", "share_alike": True,
                "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                "attribution": "Wiktionary contributors; extracted by Wiktextract (kaikki.org).",
                "source_url": pin["url"], "source": "scripts/wiktionary.py", "file": "words.json.gz",
                "description": "Written by Wiktionary's volunteers; used where the printed dictionaries have no entry."}
        (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "words.json.gz").write_bytes(packed({"e": entries, "f": links}))
        have = sum(1 for w in words[lang] if w in entries or w in links)
        print(f"{lang}: {len(entries)} headwords, {len(links)} forms; {have * 100 // len(words[lang])}% of {len(words[lang])} "
              f"distinct words; {len(data) / 1e6:.1f} MB of source lines", flush=True)


def fetch(only):
    jobs = [(lang, f"{BASE}downloads/{lang}/{lang}-extract.jsonl.gz", [lang]) for lang in NATIVE]
    jobs.append(("english", f"{BASE}raw-wiktextract-data.jsonl.gz", ENGLISH))
    jobs.append(("english-more", f"{BASE}raw-wiktextract-data.jsonl.gz", MORE))
    jobs.append(("grc", GREEK_URL, GREEK))
    failed = []
    for name, url, langs in jobs:
        if only and not set(only) & set(langs):
            continue
        if all((CACHE / f"{lang}.jsonl.gz").exists() for lang in langs):
            print(f"{name}: already downloaded", flush=True)
            continue
        try:
            edition(name, url, langs)
        except (OSError, EOFError, ValueError) as e:  # keep going; run again for the ones that failed
            failed.append(name)
            print(f"{name}: FAILED {e}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    cmd, langs = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "fetch":
        sys.exit(fetch(langs))
    if cmd == "import":
        sys.exit(build(langs))
    sys.exit(__doc__)
