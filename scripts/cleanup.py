"""Faults in the source texts, put right when the site is built, so they stay fixed after a re-import. Only markup,
encoding damage and misplaced headings are touched, never the wording. Standard library only."""
import re

# cp1252 punctuation read as Latin-1: U+0092 where an apostrophe belongs (Riveduta)
CP1252 = {c: bytes([c]).decode("cp1252") for c in range(0x80, 0xA0) if c not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)}
FOOTNOTE = re.compile(r"\s*<(f|note)>.*?</\1>", re.S)
TAGS = re.compile(r"</?(?:b|i|em)>")  # not <Of David.>, which the Basic English Bible prints as a title
SWAHILI = re.compile(r"\s*(?:ic\\is\b.*?\\ie\b|\*fc\*.*?(?:\\ie\b|$)|\\ie\b)")  # picture captions and footnote codes
MARKED_NOTE = re.compile(r"\s*\[fn\].*$", re.S)  # "text.[fn] \n[fn] the note" in the machine translations
OSEN_NOTE = re.compile(r"\\u1d43|\\n\\nᵃ[^.]*\.")  # a footnote left inside the verse, escapes and all
# what build.py refuses to publish
DAMAGE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f�]|</?(?:b|i|em|f|note)>|\\[a-z]|\[fn\]")


def _each(books, fix):
    for chapters in books.values():
        for chapter in chapters:
            for i, verse in enumerate(chapter):
                if isinstance(verse, str):
                    chapter[i] = fix(verse)
                else:
                    for token in verse or []:
                        token[0] = fix(token[0])


def markup(books, text_id, lang):
    def fix(s):
        s = s.translate(CP1252)
        if "<" in s:
            s = TAGS.sub("", FOOTNOTE.sub("", s))
        if "\\" in s:
            s = OSEN_NOTE.sub("", SWAHILI.sub("", s) if lang == "sw" else s)
        if "[fn]" in s:
            s = MARKED_NOTE.sub("", s)
        if lang == "hu":  # the source has the nearest Latin-1 letters for two Hungarian ones
            s = s.translate(str.maketrans("õûÕÛ", "őűŐŰ"))
        if text_id == "riveduta":
            s = s.replace("}", "")  # the end of a title bracket whose start was lost
        return s.strip() if s != s.strip() and lang in ("sw", "en") else s

    _each(books, fix)


# Hebrew letter names as editions print them over the stanzas of Psalm 119, some without a full stop
LETTERS = ("ALEPH|BETH|BEIT|GIMEL|DALETH|DALED|HE|HEY|VAU|VAV|WAW|ZAIN|ZAYIN|CHETH|HHETH|HETH|CHET|TETH|TET|JOD|YODH|YOD|YUD|CAPH|KAPH|"
           "KAF|LAMED|MEM|NUN|SAMECH|SAMEKH|AIN|AYIN|PE|PEY|TZADDI|TSADHE|TSADE|TZADI|KOPH|QOPH|KUF|RESH|SCHIN|SHIN|TAU|TAV|TAW")
STANZA_HEAD = re.compile(rf"\s+(?:{LETTERS})\.?$")


def psalm_titles(books):
    """Some editions end a psalm with the next one's heading ("... Psalm 3 A Psalm of David ..."). The title goes to
    the psalm it belongs to, in braces as Darby prints titles; the book divisions ("BOOK II") are dropped."""
    psalms = books.get("Ps", [])
    stanzas = psalms[118] if len(psalms) > 118 else []  # Psalm 119: a Hebrew letter heads each eight verses
    heads = {i: STANZA_HEAD.search(stanzas[i]) for i in range(7, len(stanzas) - 1, 8) if isinstance(stanzas[i], str)}
    # without a full stop, a capital word is only taken for a heading where every one of the 21 stanzas ends in one
    every = sum(1 for m in heads.values() if m) == 21
    for i, m in heads.items():
        if m and (every or m.group().endswith(".")) and isinstance(stanzas[i + 1], str):
            stanzas[i], stanzas[i + 1] = stanzas[i][: m.start()], "{" + m.group().strip() + "} " + stanzas[i + 1]
    for n in range(1, len(psalms)):
        here, after = psalms[n - 1], psalms[n]
        if not here or not isinstance(here[-1], str) or not after or not isinstance(after[0], str):
            continue
        m = re.search(rf"\s*(?:\bbook\s+[ivx]+\.?\s*)?\bPsalm {n + 1}\b\.?\s*(.*)$", here[-1], re.I | re.S)
        if m:
            here[-1] = here[-1][: m.start()].rstrip()
            if m.group(1):
                after[0] = "{" + m.group(1).strip() + "} " + after[0]


def damaged(books):
    """[ref, ...] of verses still holding markup or control characters."""
    out = []
    for book, chapters in books.items():
        for c, chapter in enumerate(chapters, 1):
            for v, verse in enumerate(chapter, 1):
                text = verse if isinstance(verse, str) else " ".join(t[0] for t in verse or [])
                if DAMAGE.search(text):
                    out.append(f"{book}.{c}.{v}")
    return out
