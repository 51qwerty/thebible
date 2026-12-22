"""Converters that turn common upstream formats into this project's source formats.

Tagged text ("tagged-1") is what the site reads for word-level data:
    {"format": "tagged-1", "books": [{"osisID": "Gen", "chapters": [
        {"n": 1, "verses": [{"n": 1, "w": [[text, post, strongs, morph, lemma], ...]}, {"n": 2, "t": "plain text"}]}]}]}
A token is [text, post, strongs, morph, lemma]; trailing empty items are dropped. `post` is punctuation attached
after the word. `strongs` is a space-separated list such as "H430" or "G976".

Supported inputs (all verified against the files in github.com/seven1m/open-bibles):
    USFX      <v id="1"/> ... <ve/> milestones, optional <w s="H430"> Strong's words, <wj> words of Jesus
    Zefania   <BIBLEBOOK bnumber><CHAPTER cnumber><VERS vnumber>, optional <gr str="H430">
    OSIS      container verses (<verse osisID>...</verse>) and milestone verses (sID/eID), <w lemma="strong:H430">,
              <q who="Jesus"> for red letters
convert_bible() sniffs the format and returns (tagged, red, info).
"""
import csv
import re
import xml.etree.ElementTree as ET

from canon import APOCRYPHA, NAMES, ORDER, USFM_TO_OSIS, osis_id

MAQAF = "־"
OPENERS = set("“‘([«¿¡„‚")
STRONG = re.compile(r"\b([HG])\s*0*(\d+)", re.I)
LETTERWORD = re.compile(r"[^\W\d_][^\W\d_’'\-]*")
LIMIT = {"H": 8674, "G": 5624}  # higher numbers in some modules are grammar codes, not lexicon entries


def _tag(e):
    return e.tag.split("}")[-1]


def strongs_ids(s):
    """'H0430 G26a strong:H1' -> ['H430', 'G26', 'H1'] (leading zeros and letter suffixes dropped, junk ignored)."""
    out = []
    for letter, n in STRONG.findall(s or ""):
        letter, n = letter.upper(), int(n)
        if 0 < n <= LIMIT[letter]:
            out.append(f"{letter}{n}")
    return out


def _trim(tok):
    while len(tok) > 1 and not tok[-1]:
        tok.pop()
    return tok


def render(tokens):
    """Plain text of a token list."""
    return "".join(t[0] + (t[1] if len(t) > 1 else "") + ("" if len(t) > 1 and t[1].endswith(MAQAF) else " ")
                   for t in tokens).strip()


class Collector:
    """Receives text / words / verse boundaries from a format-specific walker and builds tagged-1 data.

    A verse is kept as the source gives it (the characters in their order, a space wherever the source has white
    space) and is cut into tokens only at the end, so nothing is moved. A plain verse is that string; a verse with
    tagged words becomes tokens, which the site joins with one space."""

    def __init__(self):
        self.books = {}       # osis -> chapter -> verse -> [(text, red, None | (strongs, morph, lemma))]
        self.ranges = {}      # (osis, c, n) -> last verse of a combined range
        self.book = self.chap = self.cur = self.last = None
        self.red_depth = 0
        self.warnings = []
        self._done = None

    # -- structure
    def start_book(self, osis):
        self.book, self.chap, self.cur, self.last = osis, None, None, None

    def start_chapter(self, n):
        self.chap, self.cur, self.last = n, None, None

    def start_verse(self, n, to=None):
        self.cur = None
        if self.book is None or self.chap is None or n < 1:
            return
        self.cur = self.last = (self.book, self.chap, n)
        items = self.books.setdefault(self.book, {}).setdefault(self.chap, {}).setdefault(n, [])
        if items:
            self.space()
        if to and to > n:
            self.ranges[(self.book, self.chap, n)] = to

    def resume_verse(self):
        """Go on with the verse that ended last in this chapter: for body text the source puts after the end mark."""
        self.cur = self.last
        self.space()
        return self.cur

    def end_verse(self):
        self.cur = None

    # -- content
    def _add(self, text, tag=None):
        if self.cur is None or not text:
            return
        b, c, n = self.cur
        self.books[b][c][n].append((text, bool(self.red_depth), tag))

    def text(self, s):
        self._add(s)

    def space(self):
        self._add(" ")

    def word(self, text, strongs="", morph="", lemma=""):
        text = text or ""
        core = " ".join(text.split())
        if not core:
            self._add(text)
            return
        if text[0].isspace():
            self.space()
        self._add(core, (strongs, morph, lemma))
        if text[-1].isspace():
            self.space()

    # -- result
    def _verses(self):
        """{(book, chapter, verse): (tokens, indexes of red tokens)}; a verse without letters is left out."""
        if self._done is None:
            self._done = {}
            for b, chapters in self.books.items():
                for c, verses in chapters.items():
                    for n, items in verses.items():
                        toks, red = _tokens(items)
                        if toks:
                            self._done[(b, c, n)] = (toks, red)
        return self._done

    def tagged(self):
        if not self.books:
            raise ValueError("No verses were found in this file.")
        out = {b: {c: {} for c in chs} for b, chs in self.books.items()}
        for (b, c, n), (toks, _) in self._verses().items():
            out[b][c][n] = [_trim(t) for t in toks]
        return _pack(out)

    def red_letter(self):
        """{"Matt.5.3": 1} for whole verses, {"Matt.5.3": [[a, z], ...]} for part of a verse (word indexes, z exclusive).
        Indexes follow what bible.js counts: token index for tagged verses, letter-run index for plain text."""
        out = {}
        for (b, c, n), (toks, red) in self._verses().items():
            if not red:
                continue
            marks = sorted(red)
            total = len(toks) if _is_tagged(toks) else sum(1 for _ in LETTERWORD.finditer(render(toks)))
            ref = f"{b}.{c}.{n}"
            if len(marks) >= total:
                out[ref] = 1
                continue
            spans, a, z = [], marks[0], marks[0] + 1
            for m in marks[1:]:
                if m == z:
                    z += 1
                else:
                    spans.append([a, z]); a, z = m, m + 1
            spans.append([a, z])
            out[ref] = spans
        return out


def _is_tagged(toks):
    return any(len(t) > 2 and t[2] or len(t) > 3 and (t[3] or (len(t) > 4 and t[4])) for t in toks)


def _alnum(s):
    return any(ch.isalnum() for ch in s)


def _tokens(items):
    """(tokens, red indexes) of one verse. A plain verse is one token holding the whole string, and its red indexes
    count letter runs; a tagged verse has one token per word, and its red indexes count tokens."""
    chars, red, word = [], [], []  # parallel: one entry per character of the verse with white space collapsed
    for k, (text, is_red, tag) in enumerate(items):
        for ch in text:
            if ch.isspace() and tag is None:
                if not chars or chars[-1] == " ":
                    continue
                ch = " "
            chars.append(ch)
            red.append(is_red)
            word.append(None if tag is None else k)
    while chars and chars[-1] == " ":
        chars.pop(); red.pop(); word.pop()
    text = "".join(chars)
    if not _alnum(text):
        return [], set()
    if all(w is None for w in word):
        marks = {i for i, m in enumerate(LETTERWORD.finditer(text)) if any(red[m.start():m.end()])}
        return [[text, "", "", "", ""]], marks

    chunks, i = [], 0  # (string, space before, tag or None, is red)
    space = False
    while i < len(chars):
        if chars[i] == " " and word[i] is None:
            space, i = True, i + 1
            continue
        j = i + 1
        while j < len(chars) and word[j] == word[i] and (word[i] is not None or chars[j] != " "):
            j += 1
        s = text[i:j]
        chunks.append((s, space, None if word[i] is None else items[word[i]][2], any(r for r, ch in zip(red[i:j], s) if ch.isalnum())))
        space, i = False, j

    toks, marks, prefix = [], set(), ""
    for k, (s, before, tag, is_red) in enumerate(chunks):
        if tag is None and not _alnum(s):  # punctuation: it stays where the source has it
            after = k + 1 == len(chunks) or chunks[k + 1][1]
            if prefix:
                prefix += (" " if before else "") + s
            elif not toks:
                prefix = s + (" " if after else "")
                continue
            elif before and not after:
                prefix = s
            elif before:
                toks[-1][1] += " " + s
            else:
                cut = len(s)
                while not after and cut and s[cut - 1] in OPENERS:
                    cut -= 1
                toks[-1][1] += s[:cut]
                prefix = s[cut:]
            if prefix and after:  # punctuation with a space after it, held only because more came before it
                prefix += " "
            continue
        last = toks[-1] if toks and not before and not prefix else None
        if last and tag is None:  # the same word cut by markup: <w>God</w>’s, <w>神</w>は
            last[0] += last[1] + s
            last[1] = ""
        elif last and not last[1] and last[0][-1].isalnum() and s[0].isalnum():  # <w>de Gessur</w><w>i</w>
            last[0] += s
            last[2] = " ".join(dict.fromkeys(last[2].split() + tag[0].split()))
            last[3], last[4] = last[3] or tag[1], last[4] or tag[2]
        else:
            toks.append([prefix + s, "", *(tag or ("", "", ""))])
            prefix = ""
        if is_red:
            marks.add(len(toks) - 1)
    if prefix:
        toks[-1][1] += " " + prefix.rstrip()
    return toks, marks


def _pack(books):
    out = []
    for b in sorted(books, key=lambda x: ORDER.index(x) if x in ORDER else 999 + list(APOCRYPHA).index(x) if x in APOCRYPHA else 2000):
        chapters = []
        for c in sorted(books[b]):
            verses = []
            for n in sorted(books[b][c]):
                toks = books[b][c][n]
                if _is_tagged(toks):
                    verses.append({"n": n, "w": toks})
                else:
                    verses.append({"n": n, "t": render(toks)})
            chapters.append({"n": c, "verses": verses})
        out.append({"osisID": b, "chapters": chapters})
    return {"format": "tagged-1", "books": out}


# ---- USFX ------------------------------------------------------------------------------------------------------------
USFX_SKIP = {"f", "fe", "x", "ef", "ex", "rem", "fig", "periph", "va", "vp", "ca", "cp", "cl", "sts", "ide", "toc", "h", "id"}
USFX_BLOCK = {"p", "q", "b", "s", "d", "table", "tr", "li"}  # a boundary of one is white space in a verse
USFX_AFTER = {"lh", "lf"}  # list header and footer: verse text that may stand after the verse's end mark
NOT_SCRIPTURE = {"FRT", "GLO", "TDX", "CNC", "BAK", "OTH", "INT", "XXA", "XXB", "XXC"}


def usfx_to_collector(path):
    root = ET.parse(path).getroot()
    C = Collector()

    def walk(e):
        C.text(e.text)
        for c in e:
            t = _tag(c)
            if t in USFX_SKIP:
                pass
            elif t == "c":
                try:
                    C.start_chapter(int(re.match(r"\d+", c.get("id", "")).group()))
                except (AttributeError, ValueError):
                    pass
            elif t == "v":
                m = re.match(r"(\d+)\D*?(?:-|–|,)\s*(\d+)", c.get("id", "")) or re.match(r"(\d+)", c.get("id", ""))
                if m:
                    C.start_verse(int(m.group(1)), int(m.group(2)) if m.lastindex and m.lastindex > 1 else None)
            elif t == "ve":
                C.end_verse()
            elif t == "w" and strongs_ids(c.get("s") or c.get("strong") or c.get("lemma")):
                C.word("".join(c.itertext()), " ".join(strongs_ids(c.get("s") or c.get("strong") or c.get("lemma"))), c.get("morph", ""))
            elif t == "wj":
                C.red_depth += 1
                walk(c)
                C.red_depth -= 1
            elif t == "book":
                pass
            elif t == "p" and C.cur is None and C.last and (c.get("sfm") or c.get("style")) in USFX_AFTER:
                last = C.resume_verse()
                walk(c)
                if C.cur == last:
                    C.end_verse()
            elif t in USFX_BLOCK:
                C.space()
                walk(c)
                C.space()
            else:
                walk(c)
            C.text(c.tail)

    for book in root.iter("book"):
        osis = USFM_TO_OSIS.get(book.get("id", "").upper())
        if osis:
            C.start_book(osis)
            walk(book)
            C.end_verse()
        elif book.get("id", "").upper() not in NOT_SCRIPTURE:
            raise ValueError(f"book id {book.get('id')!r} not recognised: add it to canon.USFM_TO_OSIS or NOT_SCRIPTURE")
    return C


# ---- Zefania ---------------------------------------------------------------------------------------------------------
def zefania_to_collector(path):
    root = ET.parse(path).getroot()
    C = Collector()
    drop = {"NOTE", "XREF", "REMARK", "CAPTION", "DIV"}

    def walk(e):
        C.text(e.text)
        for c in e:
            t = _tag(c)
            if t in drop:
                pass
            elif t == "gr" and strongs_ids(c.get("str")):
                C.word("".join(c.itertext()), " ".join(strongs_ids(c.get("str"))))
            elif t == "BR":
                C.space()
            else:
                walk(c)
            C.text(c.tail)

    for bb in root.iter("BIBLEBOOK"):
        try:
            num = int(bb.get("bnumber", "0"))
        except ValueError:
            num = 0
        osis = ORDER[num - 1] if 1 <= num <= len(ORDER) else osis_id(bb.get("bsname") or "") or osis_id(bb.get("bname") or "")
        if not osis:
            raise ValueError(f"book {bb.get('bname') or num!r} not recognised")
        C.start_book(osis)
        for ch in bb.iter("CHAPTER"):
            try:
                C.start_chapter(int(ch.get("cnumber")))
            except (TypeError, ValueError):
                continue
            for v in ch.iter("VERS"):
                try:
                    n = int(v.get("vnumber"))
                except (TypeError, ValueError):
                    continue
                C.start_verse(n)
                walk(v)
                C.end_verse()
    return C


# ---- OSIS ------------------------------------------------------------------------------------------------------------
OSIS_SKIP = {"note", "rdg", "reference", "header", "milestone", "index", "catchWord", "figure"}
OSIS_BLOCK = {"lb", "l", "lg", "p", "list", "item"}


def osis_to_collector(path):
    root = ET.parse(path).getroot()
    C = Collector()
    open_q = {}  # sID of a milestone <q who="Jesus"> -> True

    def first_id(osis_ids):
        ref = (osis_ids or "").split()[0] if osis_ids else ""
        bits = ref.split(".")
        if len(bits) >= 3 and bits[1].isdigit() and bits[2].isdigit():
            return bits[0], int(bits[1]), int(bits[2])
        return None

    def begin(e):
        got = first_id(e.get("osisID"))
        if not got:
            C.end_verse()
            return
        b, c, n = got
        if b not in NAMES and b not in APOCRYPHA:
            raise ValueError(f"book id {b!r} not recognised")
        if (b, c) != (C.book, C.chap):
            C.book, C.chap, C.last = b, c, None
        refs = (e.get("osisID") or "").split()
        last = first_id(refs[-1]) if len(refs) > 1 else None
        C.start_verse(n, last[2] if last and last[:2] == (b, c) else None)

    def walk(e):
        C.text(e.text)
        for c in e:
            t = _tag(c)
            if t == "verse":
                if c.get("eID") and not c.get("osisID"):
                    C.end_verse()
                elif c.get("sID"):
                    begin(c)
                elif c.get("osisID"):  # container
                    begin(c)
                    walk(c)
                    C.end_verse()
            elif t == "q" and (c.get("sID") or c.get("eID")):
                if c.get("sID") and c.get("who") == "Jesus":
                    open_q[c.get("sID")] = True
                    C.red_depth += 1
                elif c.get("eID") and open_q.pop(c.get("eID"), None):
                    C.red_depth -= 1
            elif t == "q" and c.get("who") == "Jesus":
                C.red_depth += 1
                walk(c)
                C.red_depth -= 1
            elif t in OSIS_SKIP:
                pass
            elif t == "title":
                if C.cur is not None and c.get("canonical") == "true":
                    walk(c)
            elif t == "w":
                ids = strongs_ids(c.get("lemma")) if "strong" in (c.get("lemma") or "").lower() else []
                if ids or c.get("morph"):
                    C.word("".join(c.itertext()), " ".join(ids), c.get("morph", ""))
                else:  # e.g. Japanese <w gloss="reading">: ruby text, not a word to tag
                    walk(c)
            elif t in OSIS_BLOCK:
                C.space()
                walk(c)
                C.space()
            else:
                walk(c)
            C.text(c.tail)

    walk(root)
    return C


# ---- public API ------------------------------------------------------------------------------------------------------
def sniff(path):
    with open(path, "rb") as f:
        head = f.read(4096).decode("utf-8", "ignore").lower()
    if "<usfx" in head:
        return "usfx"
    if "<xmlbible" in head:
        return "zefania"
    if "<osis" in head:
        return "osis"
    raise ValueError("Unrecognised XML (expected USFX, Zefania or OSIS).")


def convert_bible(path, fmt=None):
    """Return (tagged, red_letter, info) for a USFX / Zefania / OSIS file."""
    fmt = fmt or sniff(path)
    C = {"usfx": usfx_to_collector, "zefania": zefania_to_collector, "osis": osis_to_collector}[fmt](path)
    return C.tagged(), C.red_letter(), {"format": fmt, "warnings": C.warnings, "ranges": len(C.ranges)}


def osis_xml_to_tagged(path):
    return convert_bible(path, "osis")[0]


def usfx_to_tagged(path):
    return convert_bible(path, "usfx")[0]


def zefania_to_tagged(path):
    return convert_bible(path, "zefania")[0]


# ---- directory-style sources ------------------------------------------------------------------------------------------
def _book_from_number(n, abbr=""):
    if 1 <= n <= len(ORDER):
        return ORDER[n - 1]
    return abbr if abbr in APOCRYPHA else osis_id(abbr)


def fordham_to_tagged(folder):
    """FordhamRamFan/public-domain-bible-translations: <Language>/<Translation>/NN-Abbr.json, one file per book.
    Headings, psalm superscriptions and footnotes are not imported (verse text only)."""
    import json
    from pathlib import Path
    books = {}
    for f in sorted(Path(folder).glob("[0-9][0-9]*-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        b = _book_from_number(int(d.get("number") or 0), d.get("abbreviation", ""))
        if not b:
            raise ValueError(f"{f.name}: book not recognised")
        for ch in d.get("chapters", []):
            for v in ch.get("verses", []):
                text = (v.get("text") or "").strip()
                if text and v.get("verse"):
                    books.setdefault(b, {}).setdefault(int(ch["chapter"]), {})[int(v["verse"])] = [[text, "", "", "", ""]]
    if not books:
        raise ValueError(f"No books found in {folder}")
    return _pack(books)


def freebible_to_tagged(folder):
    """flogvit/free-bible: generate/bibles_raw/<id>/<bookId>/<chapterId>.json, each a list of verse objects.
    Only `text` is imported (alternative readings and footnotes are left in the upstream repository)."""
    import json
    from pathlib import Path
    books = {}
    for f in Path(folder).glob("*/*.json"):
        if not (f.parent.name.isdigit() and f.stem.isdigit()):
            continue
        b = _book_from_number(int(f.parent.name))
        if not b:
            raise ValueError(f"{f.parent.name}: book number not recognised")
        for v in json.loads(f.read_text(encoding="utf-8")):
            text = (v.get("text") or "").strip()
            if text and v.get("verseId"):
                books.setdefault(b, {}).setdefault(int(v["chapterId"]), {})[int(v["verseId"])] = [[text, "", "", "", ""]]
    if not books:
        raise ValueError(f"No chapters found in {folder}")
    return _pack(books)


ROMAN_PREFIX = re.compile(r"^(I{1,3})\s+(?=\S)")


# Deuterocanonical books by the names scrollmapper uses (after "I Maccabees" becomes "1 Maccabees"). Esther and Daniel carry
# their additions inside their own chapters in these files, so they need no entry here.
SCROLLMAPPER_DEUTERO = {"tobit": "Tob", "judith": "Jdt", "wisdom": "Wis", "sirach": "Sir", "baruch": "Bar",
                        "1maccabees": "1Macc", "2maccabees": "2Macc"}


def scrollmapper_book(name):
    """OSIS id of a scrollmapper book name: 'I Samuel', 'III John', 'Revelation of John', 'Tobit', 'II Maccabees'; None when
    it is not one of the 66 or the seven deuterocanonical books above."""
    name = ROMAN_PREFIX.sub(lambda m: str(len(m.group(1))) + " ", name.strip())
    deutero = SCROLLMAPPER_DEUTERO.get(re.sub(r"[^a-z0-9]", "", name.lower()))
    if deutero:
        return deutero
    words = name.split()
    while words:
        b = osis_id(" ".join(words))
        if b in NAMES:
            return b
        words.pop()
    return None


def scrollmapper_to_tagged(path):
    """scrollmapper/bible_databases `sources/<lang>/<name>/<name>.json`: {"books": [{"name", "chapters": [{"chapter",
    "verses": [{"verse", "text"}]}]}]}. The verse text is kept exactly as the file has it, with its brackets: in this
    family of files they mark both words the translators supplied and passages the editors doubt, and one mark cannot
    stand for both. A verse whose text is empty is left out. Books are found by name, and a name that is not one of the
    66 or the seven deuterocanonical books of Crampon's canon is an error rather than a guess."""
    import json
    from pathlib import Path
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    books = {}
    for b in data["books"]:
        osis = scrollmapper_book(b["name"])
        if not osis:
            raise ValueError(f"{path}: book name not recognised: {b['name']!r}")
        if osis in books:
            raise ValueError(f"{path}: {b['name']!r} appears twice")
        books[osis] = {}
        for ch in b["chapters"]:
            n = int(ch["chapter"])
            if n in books[osis]:
                raise ValueError(f"{path}: {b['name']} chapter {n} appears twice")
            books[osis][n] = {}
            for v in ch["verses"]:
                k = int(v["verse"])
                if k in books[osis][n]:
                    raise ValueError(f"{path}: {b['name']} {n}:{k} appears twice")
                text = (v.get("text") or "").strip()
                if text:
                    books[osis][n][k] = [[text, "", "", "", ""]]
    books = {b: {c: vs for c, vs in chs.items() if vs} for b, chs in books.items()}
    books = {b: chs for b, chs in books.items() if chs}
    if not books:
        raise ValueError(f"No books found in {path}")
    return _pack(books)


def strongs_bridge(tagged):
    """lemma -> most frequent Strong's id, learned from an existing tagged original (e.g. Nestle 1904)."""
    import collections
    import unicodedata
    votes = collections.defaultdict(collections.Counter)
    for b in tagged.get("books", []):
        for ch in b["chapters"]:
            for v in ch["verses"]:
                for t in v.get("w", []):
                    if len(t) > 4 and t[2] and t[4]:
                        votes[unicodedata.normalize("NFC", t[4])][t[2]] += 1
    return {lemma: c.most_common(1)[0][0] for lemma, c in votes.items()}


def morphgnt_to_tagged(folder, bridge=None):
    """morphgnt/sblgnt: NN-Bk-morphgnt.txt, columns: ref(BBCCVV) pos parse text word normalized lemma.
    `bridge` maps lemma -> Strong's id (see strongs_bridge) because MorphGNT carries no Strong's numbers.
    Returns (tagged, stats)."""
    import unicodedata
    from pathlib import Path
    books, n_words, n_linked = {}, 0, 0
    for f in sorted(Path(folder).glob("[0-9][0-9]-*-morphgnt.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            c = line.split()
            if len(c) < 7 or not re.fullmatch(r"\d{6}", c[0]):
                continue
            bk, ch, vs = int(c[0][:2]), int(c[0][2:4]), int(c[0][4:])
            b = _book_from_number(39 + bk)
            if not b:
                continue
            raw, word, lemma = c[3], c[4], c[6]
            i = raw.find(word)
            pre, post = (raw[:i], raw[i + len(word):]) if i >= 0 else ("", "")
            sid = (bridge or {}).get(unicodedata.normalize("NFC", lemma), "")
            n_words += 1
            n_linked += bool(sid)
            morph = (c[1].rstrip("-") + " " + c[2].strip("-")).strip()
            books.setdefault(b, {}).setdefault(ch, {}).setdefault(vs, []).append(_trim([pre + word, post, sid, morph, lemma]))
    if not books:
        raise ValueError(f"No MorphGNT files found in {folder}")
    return _pack(books), {"words": n_words, "linked": n_linked}


def nestle_csv_to_tagged(path):
    """Nestle 1904 style TSV: BCV, text, func_morph, form_morph, strongs, lemma, normalized."""
    books = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        head = [h.strip().lower() for h in next(rows)]
        col = {h: i for i, h in enumerate(head)}
        for r in rows:
            if len(r) < 2:
                continue
            m = re.match(r"(.+?)\s+(\d+):(\d+)", r[col.get("bcv", 0)])
            b = osis_id(m.group(1)) if m else None
            if not b:
                continue
            # "976" or "1510&5707": the second number is a tense-voice-mood code, which strongs_ids drops by its range
            raw = r[col["strongs"]] if "strongs" in col and len(r) > col["strongs"] else ""
            strongs = " ".join(strongs_ids(" ".join("G" + n for n in re.findall(r"\d+", raw))))
            morph = r[col["func_morph"]] if "func_morph" in col and len(r) > col["func_morph"] else ""
            lemma = r[col["lemma"]] if "lemma" in col and len(r) > col["lemma"] else ""
            tok = _trim([r[col.get("text", 1)].strip(), "", strongs, morph, lemma])
            books.setdefault(b, {}).setdefault(int(m.group(2)), {}).setdefault(int(m.group(3)), []).append(tok)
    if not books:
        raise ValueError("No rows recognised. Expected tab-separated columns: BCV, text, ..., strongs, lemma.")
    return _pack(books)


def morphhb_to_tagged(folder):
    """The Open Scriptures Hebrew Bible: one OSIS file per book in `folder`, in Hebrew (BHS) numbering.

    A word looks like <w lemma="b/7225" morph="HR/Ncfsa">בְּ/רֵאשִׁ֖ית</w>. "/" marks its parts: it is removed from the
    text, and the Strong's number is taken from the part that has one (letters stand for prefixes such as "in").
    The written form (ketiv) stays in the line; the form read aloud (qere), which the source holds in a note, is kept
    with the word, in the fifth token slot. A morph code starting with "A" is Aramaic.
    """
    from pathlib import Path
    ns = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
    marks = {"x-maqqef": MAQAF, "x-sof-pasuq": "\u05c3", "x-paseq": " \u05c0"}  # other segments are paragraph marks
    books = {}
    for f in Path(folder).glob("*.xml"):
        if f.stem not in NAMES:  # VerseMap.xml and the like
            continue
        for verse in ET.parse(f).iter(ns + "verse"):
            book, c, v = verse.get("osisID").split(".")
            tokens = []
            for e in verse:
                if e.tag == ns + "w":
                    text = "".join(e.itertext()).replace("/", "").strip()
                    ids = strongs_ids(" ".join("H" + n for n in re.findall(r"\d+", e.get("lemma", ""))))
                    tokens.append([text, "", " ".join(ids), e.get("morph", ""), ""])
                elif e.tag == ns + "seg" and e.get("type") in marks and tokens:
                    tokens[-1][1] += marks[e.get("type")]
                elif e.tag == ns + "note" and tokens:
                    qere = [("".join(w.itertext())).replace("/", "") for r in e.iter(ns + "rdg")
                            if r.get("type") == "x-qere" for w in r.iter(ns + "w")]
                    if qere:
                        tokens[-1][4] = "Read aloud (qere): " + " ".join(qere)
            books.setdefault(book, {}).setdefault(int(c), {})[int(v)] = [_trim(t) for t in tokens]
    if not books:
        raise ValueError(f"No OSHB book files (Gen.xml, Exod.xml, ...) found in {folder}")
    return _pack({b: books[b] for b in ORDER if b in books})


def openbible_to_xrefs(path, top=15):
    """openbible.info cross-references.txt: 'From Verse<TAB>To Verse<TAB>Votes' with OSIS-style refs."""
    best = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 3 or not p[2].lstrip("-").isdigit() or p[0].lower().startswith("from"):
                continue
            if int(p[2]) > 0:
                best.setdefault(p[0], []).append((int(p[2]), p[1]))
    return {k: [t for _, t in sorted(v, key=lambda x: -x[0])[:top]] for k, v in best.items()}
