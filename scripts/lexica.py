"""Fuller Hebrew and Greek lexicons, keyed by Strong's number, shown under the Strong's entry. See extras.py.

content/lexica/<id>/entries.json.gz is {"H430": text}; *words* are emphasis and {Gen.1.1|label} is a reference.
content/lexica/<id>/others.json.gz, where a lexicon has them, is [[headword, text]] in the book's order: the articles and
appendices that have no Strong's number, so that every part of the book can be opened.
"""
import collections
import csv
import io
import re
import xml.etree.ElementTree as ET

import extras
from versify import kjv_counts, table

BDB_NS = "{http://openscriptures.github.com/morphhb/namespace}"
TEI_NS = "{http://www.crosswire.org/2013/TEIOSIS/namespace}"


def clean(s):
    """Source text must not be read as markup."""
    return (s or "").replace("*", "∗").replace("{", "(").replace("}", ")")


def link(osis, label, counts, number=None):
    """'Ps.60.6' or 'Exod.3.12-Exod.3.15' -> '{Ps.60.4|label}'. number converts the source's verse numbering."""
    label = label.replace("|", "/")
    parts = [re.fullmatch(r"(\w+)\.(\d+)(?:\.(\d+))?(?:!\w+)?", x) for x in osis.split("-")]
    if not all(parts) or not label:
        return label
    refs = []
    for m in parts:
        r = (m.group(1), int(m.group(2)), int(m.group(3) or 0))
        refs.append(number.get(r, r) if number else r)
    b, c, v = refs[0]
    if (b, c) not in counts or v > counts[(b, c)]:
        return label
    end = refs[-1]
    ve = f"-{end[2]}" if v and end[:2] == (b, c) and v < end[2] <= counts[(b, c)] else ""
    return "{%s.%s%s%s|%s}" % (b, c, f".{v}" if v else "", ve, label)


def lines(s):
    return "\n".join(x for x in (" ".join(line.split()) for line in s.split("\n")) if x)


def walk(e, rule):
    """The text of an element; rule(element, inner text) says how each child is shown."""
    out = [clean(e.text)]
    for child in e:
        tag = child.tag.rsplit("}", 1)[-1]
        out.append(rule(tag, child, walk(child, rule)))
        out.append(clean(child.tail))
    return "".join(out)


def emphasis(inner):
    stripped = inner.strip()
    return inner if not stripped or re.search(r"[*{}\n]", stripped) else inner.replace(stripped, f"*{stripped}*", 1)


# ---- Brown-Driver-Briggs -------------------------------------------------------------------------------------------
def bdb():
    counts, hebrew = kjv_counts(), table("wlc")

    def rule(tag, e, inner):
        if tag in ("status", "page"):
            return ""
        if tag == "def":
            return emphasis(inner)
        if tag == "sense":
            return f"\n{e.get('n', '')}{'. ' if e.get('n', '').isalnum() else ' '}{inner}" if e.get("n") else f"\n{inner}"
        if tag == "ref":
            return link(e.get("r", ""), " ".join(inner.split()), counts, hebrew)
        return inner

    articles = {e.get("id"): e for e in ET.fromstring(extras.read("lexica/BrownDriverBriggs.xml.gz")).iter(BDB_NS + "entry")}
    wanted = collections.defaultdict(list)
    for e in ET.fromstring(extras.read("lexica/LexicalIndex.xml.gz")).iter(BDB_NS + "entry"):
        for x in e.findall(BDB_NS + "xref"):
            number, article = x.get("strong", ""), x.get("bdb")
            if number.isdigit() and article in articles and article not in wanted[f"H{int(number)}"]:
                wanted[f"H{int(number)}"].append(article)
    out = {}
    for key, ids in wanted.items():
        text = "\n".join(filter(None, (lines(walk(articles[i], rule)) for i in ids)))
        if text:
            out[key] = text
    numbered = {i for ids in wanted.values() for i in ids}
    others = []
    for i, e in articles.items():
        text = "" if i in numbered else lines(walk(e, rule))
        if text:
            others.append([" ".join((e.findtext(BDB_NS + "w") or text.split("\n", 1)[0].replace("*", "")).split()), text])
    return out, others


# ---- Abbott-Smith --------------------------------------------------------------------------------------------------
def abbott_smith():
    counts = kjv_counts()

    def rule(tag, e, inner):
        if tag in ("pb", "note"):
            return ""
        if tag in ("gloss", "emph"):
            return emphasis(inner)
        if tag == "ref" and e.get("osisRef"):
            return link(e.get("osisRef"), " ".join(inner.split()), counts)
        if tag == "sense":
            n = e.get("n", "")
            return f"\n{n} {inner}" if n else f"\n{inner}"
        if tag in ("re", "etym", "seg"):
            return f"\n{inner}"
        return inner

    def appendix(tag, e, inner):
        if tag in ("entry", "p", "head", "item", "row"):
            return f"\n{inner}\n"
        if tag in ("lb", "cell"):
            return f"{inner} "
        return rule(tag, e, inner)

    out, others = {}, []
    root = ET.fromstring(extras.read("lexica/abbott-smith.tei.xml.gz"))
    back = root.find(f".//{TEI_NS}back")
    in_back = set(back.iter(TEI_NS + "entry"))
    for e in root.iter(TEI_NS + "entry"):
        if e in in_back:
            continue
        m = re.fullmatch(r"[^|]+\|G0*(\d+)", e.get("n", ""))
        text = lines(walk(e, rule))
        if not m:
            if text:
                others.append([e.get("n", "").split("|")[0] or text.split("\n", 1)[0].replace("*", ""), text])
            continue
        times = e.findtext(f"{TEI_NS}note[@type='occurrencesNT']")
        if times and times.strip().isdigit():
            text += f"\nTimes in the New Testament: {times.strip()}."
        key = f"G{int(m.group(1))}"
        out[key] = f"{out[key]}\n{text}" if key in out else text
    for div in back.findall(TEI_NS + "div"):
        heads = [" ".join(walk(h, appendix).split()) for h in div.findall(TEI_NS + "head")]
        others.append([" ".join(heads), lines(walk(div, appendix))])
    return out, others


# ---- Dodson --------------------------------------------------------------------------------------------------------
def dodson():
    rows = csv.reader(io.StringIO(extras.read("lexica/dodson.csv.gz").decode("utf-8-sig")), delimiter="\t")
    next(rows)
    out = {}
    for row in rows:
        if len(row) < 5 or not row[0].isdigit():
            continue
        brief, longer = (" ".join(clean(x).split()) for x in (row[3], row[4]))
        text = "\n".join(filter(None, (emphasis(brief), longer)))
        key = f"G{int(row[0])}"
        if text:
            out[key] = f"{out[key]}\n{text}" if key in out else text
    return out, []


ITEMS = {
    "bdb": (bdb, {
        "name": "Brown-Driver-Briggs Hebrew Lexicon", "short": "Brown-Driver-Briggs", "lang": "he", "order": 1,
        "license": "Public domain text; digital edition CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "description": "The standard older Hebrew lexicon (1906). This digital edition is unfinished: many articles give only "
                       "the headword and main senses. Verse numbers in the text follow the Hebrew Bible.",
        "attribution": "Open Scriptures Hebrew Bible Project (BDB; the printed lexicon is in the public domain).",
        "source_url": "https://github.com/openscriptures/HebrewLexicon", "commit": extras.BDB[1]}),
    "abbott-smith": (abbott_smith, {
        "name": "Abbott-Smith: Manual Greek Lexicon of the New Testament", "short": "Abbott-Smith", "lang": "grc", "order": 2,
        "license": "Public domain",
        "description": "G. Abbott-Smith's lexicon of New Testament Greek (1922), with the Septuagint behind each word.",
        "attribution": "G. Abbott-Smith. Digital edition: translatable-exegetical-tools/Abbott-Smith.",
        "source_url": "https://github.com/translatable-exegetical-tools/Abbott-Smith", "commit": extras.ABBOTT[1]}),
    "dodson": (dodson, {
        "name": "Dodson Greek Lexicon", "short": "Dodson", "lang": "grc", "order": 3, "license": "CC0 1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "description": "Short, plain definitions of New Testament Greek words, by John Jeffrey Dodson.",
        "attribution": "John Jeffrey Dodson. Digital edition: biblicalhumanities/Dodson-Greek-Lexicon.",
        "source_url": "https://github.com/biblicalhumanities/Dodson-Greek-Lexicon", "commit": extras.DODSON[1]}),
}


def build():
    for item_id, (convert, meta) in ITEMS.items():
        entries, others = convert()
        files = {"meta.json": {"id": item_id, "type": "lexica", **meta}, "entries.json.gz": entries}
        if others:
            files["others.json.gz"] = others
        extras.write("lexica", item_id, files)
        print(f"  {item_id}: {len(entries)} Strong's numbers, {len(others)} articles without one")
