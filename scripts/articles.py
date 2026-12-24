"""Dictionaries and lexicons made of whole articles: ISBE and the UBS dictionaries and handbooks. Standard library only.

    python3 scripts/articles.py fetch     # download into sources/, pinned by SHA-256 in config/articles.json
    python3 scripts/articles.py import    # convert into content/lexicon/<id>/

Each content/lexicon/<id>/articles.json.gz is a list of [headword, [Strong's numbers], short gloss, text], in the order
of the source. In the text, a line starting "## " is a heading, "§label<tab>body" is a list that is folded away,
*words* are emphasis, {Gen.1.1|label} is a Bible reference and {>headword|label} is another article of the same work.
Nothing is written here: every word of the text comes from the source, with plain labels such as "Synonyms:".
Senses that the UBS files mark AIGenerated="true" are left out. scripts/verify/articles.py checks the result.
"""
import gzip
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import limits  # noqa: E402
from canon import APOCRYPHA, ORDER  # noqa: E402
from dictionaries import zld  # noqa: E402
from lexica import clean, emphasis, link  # noqa: E402
from versify import kjv_counts, org_to_english  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources"
PINS = ROOT / "config" / "articles.json"
LEXICON = ROOT / "content" / "lexicon"

UBS_COMMIT = "b5ec693622d2a116eb3b0442e37b7e078275e16d"
UBS_REPO = "https://github.com/ubsicap/ubs-open-license"
UBS_RAW = f"https://raw.githubusercontent.com/ubsicap/ubs-open-license/{UBS_COMMIT}/"
CC_BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/"

# language code of the file: (suffix of the item id, name of the language, lang of the translated text)
LANGS = {"en": ("en", "English", "en"), "es": ("es", "Spanish", "es"), "fr": ("fr", "French", "fr"),
         "pt": ("pt", "Portuguese", "pt"), "zh-hans": ("zhs", "Chinese, simplified", "zh-Hans"),
         "zh-hant": ("zht", "Chinese, traditional", "zh-Hant")}
HANDBOOKS = {"FAUNA": ("fauna", "Animals in the Bible", "Edward R. Hope, All Creatures Great and Small (2005)", "2025"),
             "FLORA": ("flora", "Plants and Trees in the Bible", "Robert Koops, Each According to its Kind (2012)", "2025"),
             "REALIA": ("realia", "Human-made Things in the Bible", "Ray Pritz, The Works of Their Hands (2009)", "2025")}
HANDBOOK_LANGS = {"en": "en", "zh-Hans": "zh-hans", "zh-Hant": "zh-hant"}
GREEK_DIR, HEBREW_DIR = "dictionaries/greek/XML/", "dictionaries/hebrew/XML/"


def _files():
    """{path under sources/: url}. A name ending in .gz is stored compressed; its pin is of the uncompressed bytes."""
    out = {"isbe/ISBE.zip": "https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/ISBE.zip"}
    paths = ["LICENSE.md", "dictionaries/README.md", "dictionaries/greek/README.md", "dictionaries/hebrew/README.md",
             "flora-fauna-realia/README.md"]
    for code in LANGS:
        paths += [f"{GREEK_DIR}UBSGreekNTDic-v1.1-{code}.XML", f"{GREEK_DIR}UBSGreekNTDicLexicalDomains-v1.1-{code}.XML"]
        paths += [f"{HEBREW_DIR}UBSHebrewDic{kind}-v0.9.4-{code}.XML" for kind in ("", "LexicalDomains", "ContextualDomains")]
    paths += [f"flora-fauna-realia/XML/{book}_1.1_{code}.xml" for book in HANDBOOKS for code in HANDBOOK_LANGS]
    for p in paths:
        out[f"ubs-dictionaries/{p}" + (".gz" if p.lower().endswith(".xml") else "")] = UBS_RAW + p
    return out


FILES = _files()


def read(name):
    """A file under sources/, checked against its pin."""
    data = (RAW / name).read_bytes()
    if name.endswith(".gz"):
        data = limits.inflate(data, name, wbits=31)
    if hashlib.sha256(data).hexdigest() != json.loads(PINS.read_text(encoding="utf-8")).get(name):
        sys.exit(f"sources/{name} differs from the SHA-256 in config/articles.json")
    return data


def fetch(accept=False):
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for name, url in FILES.items():
        f = RAW / name
        if f.exists():
            data = f.read_bytes()
            if name.endswith(".gz"):
                data = limits.inflate(data, name, wbits=31)
        else:
            request = urllib.request.Request(url, headers={"User-Agent": "static-bible-site/1.0"})
            with urllib.request.urlopen(request, timeout=600) as r:
                data = r.read(limits.LIMIT + 1)
            if len(data) > limits.LIMIT:
                sys.exit(f"{url}: too large")
        digest = hashlib.sha256(data).hexdigest()
        if name not in pins and not accept:
            sys.exit(f"{name}: no SHA-256 pinned in config/articles.json. Review the download, then run fetch --accept.")
        if pins.setdefault(name, digest) != digest:
            sys.exit(f"{name} differs from the SHA-256 in config/articles.json. Review it, then remove that line to accept it.")
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(gzip.compress(data, 9, mtime=0) if name.endswith(".gz") else data)
            print("  fetched", name)
    PINS.write_text(json.dumps(pins, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# ---- references ----------------------------------------------------------------------------------------------------
# Book numbers 001-066 are the Protestant canon; 067 on are Paratext's numbers for the other books.
OTHER_BOOKS = dict(zip(range(67, 85), ("Tob", "Jdt", "EsthGr", "Wis", "Sir", "Bar", "EpJer", "PrAzar", "Sus", "Bel",
                                       "1Macc", "2Macc", "3Macc", "4Macc", "1Esd", "2Esd", "PrMan", "Ps151")))
NUMBERING = {"L": " (Septuagint numbering)", "V": " (Vulgate numbering)"}
CODE = re.compile(r"([HGLVA]?)(\d{3})(\d{3})(\d{3})\d{5,}(\*?)")


def reference(m):
    """A match of CODE -> '{Gen.1.1|Gen 1:1}', or a label alone where the site has no such verse. Old Testament verse
    numbers in the Hebrew numbering are converted to the English ones."""
    prefix, book, chapter, verse = m[1], int(m[2]), int(m[3]), int(m[4])
    if 1 <= book <= 66:
        b = ORDER[book - 1]
    else:
        b = OTHER_BOOKS.get(book, f"book {book}")
    label = f"{b} {chapter}:{verse}" if verse else f"{b} {chapter}"
    if prefix in NUMBERING or not 1 <= book <= 66:
        return label + NUMBERING.get(prefix, "") + m[5]
    counts = kjv_counts()
    if not verse:
        return "{%s.%d|%s}%s" % (b, chapter, label, m[5]) if (b, chapter) in counts else label + m[5]
    english = org_to_english(b, chapter, verse)
    if not english:
        return f"{label} (Hebrew numbering)" + m[5]
    _, c, v = english[0]
    end = english[-1]
    ve = f"-{end[2]}" if len(english) > 1 and end[1] == c else ""
    return "{%s.%d.%d%s|%s %d:%d%s}%s" % (b, c, v, ve, b, c, v, ve, m[5])


def references(codes):
    """Reference texts -> [label]. The same verse met again in a row (two words of one verse) is counted, not repeated."""
    out = []
    for code, note in codes:
        ref = (CODE.sub(reference, code) if CODE.fullmatch(code) else clean(code)) + note
        if out and out[-1][0] == ref:
            out[-1][1] += 1
        else:
            out.append([ref, 1])
    return [r if n == 1 else f"{r} ×{n}" for r, n in out]


def fold_list(label, items):
    return f"§{label} ({len(items)})\t{', '.join(items)}" if items else ""


# ---- the marks inside UBS text ---------------------------------------------------------------------------------------
LEMMA_LINK = re.compile(r"\{L:((?:[^{}<]|<(?!SDB))*)<SDB[GH]:([^<>{}]*)>\}")


def marked(text, headwords):
    """Source text with its {L:...}, {S:...}, {A:...}, {D:...}, {N:...} and |i...|i* marks turned into the site's."""
    held = []

    def hold(s):
        held.append(s)
        return f"\x00{len(held) - 1}\x00"

    def lemma(m):
        label, target = m[1], m[2].split(":")[0]
        if target in headwords and "\x00" not in label:
            return hold("{>%s|%s}" % (target, clean(label).replace("|", "/")))
        return label

    text = text or ""
    while True:
        text, n = LEMMA_LINK.subn(lemma, text)
        if not n:
            break
    text = re.sub(r"\{S:([^{}]*)\}", lambda m: hold(CODE.sub(reference, m[1]) if CODE.fullmatch(m[1]) else clean(m[1])), text)
    text = re.sub(r"\{N:-?0*(\d+)\}", r"[\1]", text)
    text = re.sub(r"\{[ADL]:\s*([^{}]*)\}", r"\1", text)
    text = re.sub(r"\{D(\d[\d.]*)\}", r"\1", text)
    text = re.sub(r"\\\+?(?:u|it|grk|lat|ref|k|ke|a|p|c)\*?(?![a-z])", "", text)  # a few USFM style marks were left in
    # |i...|i* and |b...|b* are the source's italics and bold: set aside before clean() turns every other * aside
    text = re.sub(r"\|([ib])(.*?)\|\1 ?\*", "\x03\\2\x04", text)
    text = re.sub("\x03([^\x00\x03\x04]*)\x04", lambda m: emphasis(clean(m[1])), clean(text)).replace("\x03", "").replace("\x04", "")
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], text)
    return " ".join(text.split())


# ---- UBS dictionaries ------------------------------------------------------------------------------------------------
# Every element of an entry is either shown, or named here as not shown: an element this code does not know stops it.
SHOWN_ENTRY = {"StrongCodes", "Authors", "Contributors", "AlternateLemmas", "MainLinks", "Notes", "ContributorNote", "BaseForms"}
SHOWN_BASE = {"PartsOfSpeech", "Inflections", "Constructs", "RelatedLemmas", "RelatedNames", "MeaningsOfName",
              "BaseFormLinks", "CrossReferences", "LEXMeanings", "CONMeanings"}
SHOWN_MEANING = {"LEXDomains", "LEXSubDomains", "LEXForms", "LEXValencies", "LEXCollocations", "LEXSenses", "LEXSynonyms",
                 "LEXAntonyms", "LEXCoordinates", "LEXLinks", "LEXReferences", "LEXIndexes", "CONMeanings"}


def known(element, names):
    unknown = [c.tag for c in element if c.tag not in names and (len(c) or (c.text or "").strip())]
    if unknown:
        sys.exit(f"articles: unexpected element {unknown[0]} in {element.tag} {element.get('Id', '')}")


def texts(element, path, headwords):
    """The non-empty marked texts of the elements at a path."""
    return [t for t in (marked(e.text, headwords) for e in element.findall(path)) if t]


def labelled(out, label, values, joiner=", "):
    if values:
        out.append(f"{label}: {joiner.join(values)}")


def with_sense(element, headwords):
    words = texts(element, "Word", headwords)
    senses = texts(element, "WordSense", headwords) + texts(element, "Meanings/Meaning", headwords)
    return " ".join(words) + (f" ({'; '.join(senses)})" if senses else "")


def sense_lines(sense, headwords):
    """(gloss, lines) of one LEXSense."""
    known(sense, {"DefinitionLong", "DefinitionShort", "Glosses", "Comments"})
    glosses = texts(sense, "Glosses/Gloss", headwords)
    lines = [f"*{', '.join(glosses)}*" if not any(c in "".join(glosses) for c in "*{}") else ", ".join(glosses)] if glosses else []
    for tag in ("DefinitionShort", "DefinitionLong", "Comments"):
        lines += texts(sense, tag, headwords)
    return ", ".join(glosses[:3]), lines


AI_LEFT_OUT = "[Machine-translated definition left out; see the English edition.]"


def meaning_lines(meaning, number, headwords, glosses):
    known(meaning, SHOWN_MEANING)
    domains = [" › ".join(x) for x in (texts(meaning, "LEXDomains/LEXDomain", headwords),
                                       texts(meaning, "LEXSubDomains/LEXSubDomain", headwords)) if x]
    out = ["## " + " · ".join([number, *domains])]
    labelled(out, "Forms", texts(meaning, "LEXForms/LEXForm", headwords))
    labelled(out, "Used with", texts(meaning, "LEXValencies/LEXValency", headwords))
    labelled(out, "Phrases", texts(meaning, "LEXCollocations/LEXCollocation", headwords), "; ")
    for sense in meaning.findall("LEXSenses/LEXSense"):
        if sense.get("AIGenerated") == "true":
            out.append(AI_LEFT_OUT)
            continue
        gloss, lines = sense_lines(sense, headwords)
        out += lines
        if gloss:
            glosses.append(gloss)
    labelled(out, "Synonyms", texts(meaning, "LEXSynonyms/LEXSynonym", headwords))
    labelled(out, "Antonyms", texts(meaning, "LEXAntonyms/LEXAntonym", headwords))
    labelled(out, "Coordinates", texts(meaning, "LEXCoordinates/LEXCoordinates", headwords), "; ")
    labelled(out, "See also", texts(meaning, "LEXLinks/LEXLink", headwords))
    labelled(out, "Index", texts(meaning, "LEXIndexes/LEXIndex", headwords))
    codes = []
    for r in meaning.findall("LEXReferences/LEXReference"):
        m = re.fullmatch(r"(\w*?\d{14,})(.*)", (r.text or "").strip(), re.S)
        code, rest = (m[1], m[2]) if m else ((r.text or "").strip(), "")
        codes.append((code, marked(rest, headwords)))
    out.append(fold_list("References", references(codes)))
    sub = meaning.findall("CONMeanings/CONMeaning")
    for n, c in enumerate(sub, 1):
        out += context_lines(c, f"{number}.{n}", headwords, glosses)
    return [x for x in out if x]


def context_lines(meaning, number, headwords, glosses):
    """A contextual meaning (a narrower use of a lexical meaning), where a file has them."""
    known(meaning, {"CONDomains", "CONSenses", "CONForms", "CONCollocations", "CONReferences"})
    out = ["## " + " · ".join([number, *texts(meaning, "CONDomains/CONDomain", headwords)])]
    labelled(out, "Forms", texts(meaning, "CONForms/CONForm", headwords))
    labelled(out, "Phrases", texts(meaning, "CONCollocations/CONCollocation", headwords), "; ")
    for sense in meaning.findall("CONSenses/CONSense"):
        if sense.get("AIGenerated") == "true":
            out.append(AI_LEFT_OUT)
            continue
        gloss, lines = sense_lines(sense, headwords)
        out += lines
    out.append(fold_list("References", references([((r.text or "").strip(), "") for r in meaning.findall("CONReferences/CONReference")])))
    return out


def strongs(entry):
    """['H410+H1285', 'A4'] -> (['H410+H1285', 'H4 (Aramaic)'], {'H410', 'H1285', 'H4'}): the numbers as shown (Aramaic
    words have Strong's Hebrew numbers; a letter after a number is kept) and those the article is found under."""
    shown_as, found = [], set()
    for e in entry.findall("StrongCodes/Strong"):
        parts = []
        for one in filter(None, (x.strip() for x in (e.text or "").split("+"))):
            m = re.fullmatch(r"([HGA])0*(\d+)([a-z]?)", one, re.I)
            if not m:
                parts.append(clean(one))  # a number with no H or G before it is shown as it stands
                continue
            letter = "G" if m[1].upper() == "G" else "H"
            found.add(letter + m[2])
            parts.append(letter + m[2] + m[3] + (" (Aramaic)" if m[1].upper() == "A" else ""))
        if parts:
            shown_as.append("+".join(parts))
    return shown_as, found


def entry_article(entry, headwords):
    known(entry, SHOWN_ENTRY)
    head = clean(entry.get("Lemma", "")).strip()
    numbers, found = strongs(entry)
    out, glosses = [], []
    labelled(out, "Strong’s", numbers)
    labelled(out, "Also written", texts(entry, "AlternateLemmas/AlternateLemma", headwords))
    bases = entry.findall("BaseForms/BaseForm")
    number = 0
    for n, base in enumerate(bases, 1):
        known(base, SHOWN_BASE)
        if len(bases) > 1:
            out.append(f"## Form {n}")
        labelled(out, "Part of speech", texts(base, "PartsOfSpeech/PartOfSpeech", headwords), "; ")
        forms = []
        for i in base.findall("Inflections/Inflection"):
            known(i, {"Form", "Realizations", "Comments"})
            parts = [clean(i.get("Lemma", ""))] if i.get("Lemma") not in (None, "", entry.get("Lemma")) else []
            parts += texts(i, "Form", headwords) + texts(i, "Realizations/Realization", headwords)
            parts += [f"({c})" for c in texts(i, "Comments/Comment", headwords)]
            if parts:
                forms.append(" ".join(parts))
        labelled(out, "Inflection", forms, "; ")
        for c in base.findall("Constructs/Construct"):
            labelled(out, "Built from", [with_sense(w, headwords) for w in c.findall("WordMeaningSet")], " + ")
        labelled(out, "Related words", [with_sense(w, headwords) for w in base.findall("RelatedLemmas/RelatedLemma") if texts(w, "Word", headwords)])
        labelled(out, "Related names", [with_sense(w, headwords) for w in base.findall("RelatedNames/RelatedName") if texts(w, "Word", headwords)])
        labelled(out, "Meaning of the name", texts(base, "MeaningsOfName/MeaningOfName", headwords), "; ")
        labelled(out, "See also", texts(base, "CrossReferences/CrossReference", headwords))
        labelled(out, "Links", texts(base, "BaseFormLinks/BaseFormLink", headwords), " ")
        for meaning in base.findall("LEXMeanings/LEXMeaning"):
            number += 1
            out += meaning_lines(meaning, str(number), headwords, glosses)
        for meaning in base.findall("CONMeanings/CONMeaning"):
            number += 1
            out += context_lines(meaning, str(number), headwords, glosses)
    notes = entry.findall("Notes/Note")
    if notes:
        out.append("## Notes")
        for note in notes:
            known(note, {"Content", "References"})
            refs = references([((r.text or "").strip(), "") for r in note.findall("References/Reference")])
            body = " ".join(texts(note, "Content", headwords))
            out.append(f"[{note.get('Caller', '')}] {body}" + (f" ({', '.join(refs)})" if refs else ""))
    labelled(out, "Links", texts(entry, "MainLinks/MainLink", headwords), " ")
    labelled(out, "Author", texts(entry, "Authors/Author", headwords))
    labelled(out, "Contributors", texts(entry, "Contributors/Contributor", headwords))
    labelled(out, "Contributor note", texts(entry, "ContributorNote", headwords))
    return [head, sorted(found, key=lambda s: (s[0], int(s[1:]))),
            "; ".join(dict.fromkeys(glosses[:3])), "\n".join(x for x in out if x)]


def ubs_dictionary(path):
    root = ET.fromstring(read(path))
    entries = root.findall("Lexicon_Entry")
    if len(entries) != len(root):
        sys.exit(f"articles: {path}: something other than Lexicon_Entry at the top")
    headwords = {clean(e.get("Lemma", "")).strip() for e in entries}
    return [entry_article(e, headwords) for e in entries]


# ---- UBS flora, fauna and realia handbooks -----------------------------------------------------------------------------
def inline(element, book, titles):
    """The text of a Paragraph, Heading or the like, with its inline elements."""
    out = [element.text or ""]
    for child in element:
        tag = child.tag
        if tag == "Image":  # pictures have their own licences and are not copied
            inner = ""
        elif tag == "s":
            inner = span(child.text or "")
        elif tag == "l":
            inner = cross(child, book, titles)
        else:
            if tag not in ("a", "b", "i", "u", "k", "sup", "Reference"):
                sys.exit(f"articles: {book}: unexpected element {tag}")
            inner = inline(child, book, titles)
            if tag in ("b", "i"):
                inner = emphasis(inner)
        out += [inner, child.tail or ""]
    return "".join(out)


def span(text):
    """A reference or a range of references inside a sentence."""
    return CODE.sub(reference, text)


def cross(element, book, titles):
    label = "".join(element.itertext())
    m = re.search(rf"<({'|'.join(HANDBOOKS)}):([\d.]+)>", label)
    target = element.get("target") or (f"{m[1]}:{m[2]}" if m else "")
    label = " ".join(re.sub(r"<[A-Z]+:[\d.]+>", "", label).split())
    name, _, key = target.partition(":")
    if name == book and key in titles:
        return "{>%s|%s}" % (titles[key], clean(label).replace("|", "/"))
    return label


def sentence(element, book, titles):
    if element is None:
        return ""
    # marked() reads the source's own marks; the links already made are set aside so that clean() leaves them
    held = []

    def hold(m):
        held.append(m[0])
        return f"\x00{len(held) - 1}\x00"

    text = re.sub(r"\{(?:>[^{}|]+|[1-3A-Za-z]+(?:\.\d+)+(?:-\d+)?)\|[^{}]*\}", hold, inline(element, book, titles))
    text = re.sub(r"\*([^*\x00]+)\*", "\x01\\1\x01", text)
    text = marked(text.replace("\x00", "\x02"), set()).replace("\x02", "\x00").replace("\x01", "*")
    return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], text)


# Blocks that only hold other blocks; blocks of running text; and what is not copied (pictures and sound, which have
# their own licences, some of them non-commercial).
CONTAINERS = {"Sections", "Section", "LanguageSets", "Paragraphs", "Index", "IndexList"}
PROSE = {"Intro", "SubHeading", "Paragraph", "Gloss", "Reference", "IndexListItem1", "IndexListItem2", "IndexListItem3"}
NOT_COPIED = {"BibleImages", "BibleMedia", "Image"}


def block(element, book, titles, lines):
    tag = element.tag
    if tag in NOT_COPIED:
        return
    if tag in CONTAINERS:
        lines.append(clean(" ".join((element.text or "").split())))
        for child in element:
            block(child, book, titles, lines)
            lines.append(clean(" ".join((child.tail or "").split())))
    elif tag in ("Heading", "Title"):
        heading = sentence(element, book, titles).replace("*", "")
        if heading:
            lines.append(f"## {heading}")
    elif tag in PROSE:
        text = sentence(element, book, titles)
        if text:
            lines.append(("• " if tag.startswith("IndexListItem") else "") + text)
    elif tag == "LanguageSet":
        known(element, {"Lemma", "Transliteration", "References", "Reference", "Gloss", "Paragraphs"})
        loose = lambda t: marked(t, set())  # noqa: E731 - words the source leaves between the elements
        parts = [loose(element.text)]  # the header line: the word, and any words the source puts beside it
        rest = []
        for child in element:
            if child.tag in ("Lemma", "Transliteration"):
                parts += [sentence(child, book, titles), loose(child.tail)]
            else:
                rest.append(child)
        if any(parts):
            lines.append(f"{element.get('Language', '')}: " + " · ".join(p for p in parts if p))
        for child in rest:
            if child.tag == "References":
                lines.append(fold_list("References", references([(t, "") for t in " ".join(child.itertext()).split()])))
            else:
                block(child, book, titles, lines)
            lines.append(loose(child.tail))
    elif tag == "IndexItem":
        known(element, {"l"})
        lines.append(marked(element.text, set()))
        for target in element:
            lines.append(cross(target, book, titles))
            lines.append(marked(target.tail, set()))
        if not len(element):
            key = element.get("Target", "").partition(":")[2]
            label = clean(" ".join(filter(None, (element.get("Number"), element.get("Description")))))
            lines.append("{>%s|%s}" % (titles[key], label.replace("|", "/")) if key in titles else label)
    else:
        sys.exit(f"articles: {book}: unexpected element {tag}")


def handbook(path, book):
    root = ET.fromstring(read(path))
    entries = root.findall("ThemLex_Entry")
    if len(entries) != len(root):
        sys.exit(f"articles: {path}: something other than ThemLex_Entry at the top")
    titles = {}
    for e in entries:
        title = clean(" ".join("".join(e.find("Title").itertext()).split()))
        titles[e.get("Key")] = f"{e.get('Key')} {title}" if e.get("Key") != "0" else title
    if len(set(titles.values())) != len(entries):
        sys.exit(f"articles: {path}: two articles have the same key and title")
    out = []
    for e in entries:
        lines = []
        for child in e:
            if child.tag != "Title":
                block(child, book, titles, lines)
        out.append([titles[e.get("Key")], [], "", "\n".join(x for x in lines if x)])
    return out


# ---- ISBE ------------------------------------------------------------------------------------------------------------
def isbe():
    entries, lost = zld(read("isbe/ISBE.zip"))
    if lost:
        sys.exit(f"articles: {lost} entries of the ISBE module cannot be read")
    counts = kjv_counts()
    headwords = {k for k, _ in entries}
    out = []
    for key, markup in entries:
        element = ET.fromstring(markup.strip())

        def walk(e):
            parts = [clean(e.text)]
            for child in e:
                inner = walk(child)
                if child.tag == "p":
                    inner = f"\n{inner}\n"
                elif child.tag == "lb":
                    inner = "\n"
                elif child.tag == "hi":
                    inner = emphasis(inner)
                elif child.tag == "ref" and child.get("osisRef"):
                    osis = child.get("osisRef").replace("Bible:", "")
                    inner = link(osis, " ".join(inner.split()), counts)
                elif child.tag == "ref":
                    target = child.get("target", "").removeprefix("ISBE:")
                    if target in headwords and not re.search(r"[*{}|]", inner):
                        inner = "{>%s|%s}" % (target, " ".join(inner.split()))
                else:
                    sys.exit(f"articles: ISBE {key}: unexpected element {child.tag}")
                parts += [inner, clean(child.tail)]
            return "".join(parts)

        text = "\n".join(x for x in (" ".join(line.split()) for line in walk(element).split("\n")) if x)
        out.append([key, [], "", text])
    return out


# ---- what is made --------------------------------------------------------------------------------------------------
UBS_GREEK_CREDIT = ("UBS Dictionary of New Testament Greek, © United Bible Societies, 2023. Adapted from Semantic Dictionary "
                    "of Biblical Greek: © United Bible Societies 2018-2023, which is adapted from Greek-English Lexicon of the "
                    "New Testament: Based on Semantic Domains, Eds. J P Louw, Eugene Albert Nida © United Bible Societies 1988, 1989.")
UBS_HEBREW_CREDIT = ("UBS Dictionary of Biblical Hebrew © United Bible Societies, 2023. Adapted from Semantic Dictionary of "
                     "Biblical Hebrew © 2000-2023 United Bible Societies.")
ADAPTED = " Converted for this site: layout changed, Bible references made into links with English verse numbers"


def works():
    """{id: (convert, meta)}"""
    out = {"isbe": (isbe, {
        "name": "International Standard Bible Encyclopedia (ISBE)", "short": "ISBE", "lang": "en", "gloss_lang": "en", "order": 5,
        "license": "Public domain",
        "description": "Bible encyclopedia edited by James Orr (1915); this digital text names the revising editor of the later "
                       "edition, M. G. Kyle (1929). Its archaeology and dating are those of its time.",
        "attribution": "The International Standard Bible Encyclopedia, ed. James Orr. Digital text: CrossWire's ISBE module "
                       "(public domain by CrossWire's statement).",
        "source": "CrossWire SWORD module ISBE", "source_url": FILES["isbe/ISBE.zip"]})}
    for order, (code, (suffix, language, lang)) in enumerate(LANGS.items(), 20):
        for what, folder, stem, credit, original, title in (
                ("greek", GREEK_DIR, "UBSGreekNTDic-v1.1", UBS_GREEK_CREDIT, "grc", "UBS Greek New Testament Dictionary"),
                ("hebrew", HEBREW_DIR, "UBSHebrewDic-v0.9.4", UBS_HEBREW_CREDIT, "he", "UBS Dictionary of Biblical Hebrew")):
            path = f"ubs-dictionaries/{folder}{stem}-{code}.XML.gz"
            partial = what == "hebrew" and code in ("es", "fr", "pt")
            greek = what == "greek"
            description = ("Meanings of New Testament Greek words arranged by area of meaning, after Louw and Nida"
                           if greek else "Meanings of Hebrew and Aramaic words by area of meaning, with their references; the "
                           "publisher says some words are not yet included") + f". {language}."
            if partial:
                description += (" Incomplete: the publisher marks many of this translation's definitions as machine-made, "
                                "and they are left out.")
            out[f"ubs-{what}-{suffix}"] = ((lambda p=path: ubs_dictionary(p)), {
                "name": f"{title} ({language})", "short": f"UBS {'Greek' if greek else 'Hebrew'} {suffix.upper()}",
                "lang": original, "gloss_lang": lang, "order": order, "license": "CC BY-SA 4.0", "license_url": CC_BY_SA,
                "share_alike": True, "description": description,
                **({"caveat": description.split(". ", 1)[1]} if partial else {}),
                "attribution": credit + ADAPTED + (", machine-translated definitions left out." if partial else "."),
                "source": "UBS open license resources", "source_url": UBS_REPO, "commit": UBS_COMMIT})
    for order, (book, (slug, title, adapted, year)) in enumerate(HANDBOOKS.items(), 40):
        for code, file_code in HANDBOOK_LANGS.items():
            suffix, language, lang = LANGS[file_code]
            path = f"ubs-dictionaries/flora-fauna-realia/XML/{book}_1.1_{code}.xml.gz"
            out[f"ubs-{slug}-{suffix}"] = ((lambda p=path, b=book: handbook(p, b)), {
                "name": f"UBS {title} ({language})", "short": f"{title.split()[0]} {suffix.upper()}", "lang": lang,
                "gloss_lang": lang, "order": order, "license": "CC BY-SA 4.0", "license_url": CC_BY_SA, "share_alike": True,
                "description": f"UBS handbook for Bible translators. {language}. Text only, without the pictures.",
                "attribution": f"{title} © United Bible Societies, {year}. Adapted from: {adapted}, © United Bible Societies."
                               + ADAPTED + ", pictures left out.",
                "source": "UBS open license resources", "source_url": UBS_REPO, "commit": UBS_COMMIT})
    return out


def build(names=None):
    for item_id, (convert, meta) in works().items():
        if names and item_id not in names:
            continue
        entries = convert()
        d = LEXICON / item_id
        d.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        (d / "articles.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))
        meta = {"id": item_id, "type": "lexicon", "kind": "articles", **meta, "managed": "articles", "file": "articles.json.gz"}
        (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"  {item_id}: {len(entries)} articles, {len(data) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    command, rest = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if command == "fetch":
        fetch("--accept" in rest)
    elif command == "import":
        build(rest)
    else:
        sys.exit(__doc__)
