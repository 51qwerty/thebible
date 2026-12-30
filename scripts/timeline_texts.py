"""The timeline's lines of manuscripts, translations and printed texts: when each was made, and what from, in published words.

config/timeline-texts.json names the entries and says where in which source the words stand. Nothing here is our own wording but
the short names. A quotation is written "first words >> last words"; it is cut out of the source, so it is the source's text letter
for letter, and the import stops when it is not found, or found twice. A date is given by the words of the quotation that state it
("late second century"); the years are worked out from those words by years_of(). "uses" names the entries a translation was made
from, each with the word in the quotation that names it.

Entries that need no config are read from the catalogues themselves: the manuscripts of the British Library, Penn and the Walters
that the site shows (their TEI files), the papyri listed in the International Standard Bible Encyclopedia and the manuscripts
listed in the New Schaff-Herzog Encyclopedia that the config does not name, and the Bibles of the site that state the years of
their copyright.
"""
import gzip
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "timeline-texts.json"
CONTENT = ROOT / "content"

# ---- a year out of words ---------------------------------------------------------------------------------------------
WORDS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split()
ORDINAL = r"(?:\d{1,2}(?:st|nd|rd|d|th)|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
PARTS = {"first half": (0, 50), "second half": (50, 100), "latter half": (50, 100), "early to middle": (0, 75), "early": (0, 50),
         "late": (50, 100), "end": (50, 100), "beginning": (0, 50), "middle": (25, 75), "mid": (25, 75), "first quarter": (0, 25),
         "second quarter": (25, 50), "third quarter": (50, 75), "last quarter": (75, 100), "first third": (0, 33), "second third": (33, 67), "last third": (67, 100)}
PART = "|".join(sorted(PARTS, key=len, reverse=True))
CENTURY = re.compile(rf"(?:\b({PART})(?: part)?(?: of)?(?: the)?[\s-]+)?\b({ORDINAL})\b(?:[\s-]+centur\w*,?\s+({PART})\b)?", re.I)


def years_of(words):
    """The first and last year the words can mean, numbered as ISO 8601 does (0 is 1 BC). None when they hold no date.

    "350-375", "c. 150-75", "25 BC to AD 50", "third century BC"; a century is 201 to 300, its early part or first half 201 to 250,
    its late part, second half or end 251 to 300, its middle 226 to 275."""
    text = words.replace("‑", "-").replace("—", "-").replace("–", "-").replace("B. C.", "BC").replace("A. D.", "AD").replace("B.C.", "BC").replace("A.D.", "AD")
    text = re.sub(r"\bBCE\b", "BC", re.sub(r"\bCE\b", "AD", text))
    text = re.sub(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2},", "", text)
    found = []
    if re.search(r"centur", text, re.I):
        for m in CENTURY.finditer(text):
            word = m[2].lower()
            n = WORDS.index(word) + 1 if word in WORDS else int(re.match(r"\d+", word)[0])
            a, b = PARTS[(m[1] or m[3] or "").lower()] if (m[1] or m[3]) else (0, 100)
            if re.match(r"(?:(?!\bAD\b).)*?\bBC\b", text[m.end():]):
                found += [1 - (n * 100 - a), 1 - (n * 100 - b + 1)]
            else:
                found += [(n - 1) * 100 + a + 1, (n - 1) * 100 + b]
    else:
        number = re.compile(r"(?<![\d.])(\d{1,4})(?:-(\d{1,4}))?(?![\d]|st|nd|rd|th)")
        for m in number.finditer(text):
            a, b = int(m[1]), m[2]
            if b:
                b = int(m[1][:-len(b)] + b) if len(b) < len(m[1]) and int(m[1][-len(b):]) < int(b) else int(b)
            after = re.match(r"\s*(?:-|to|or|and)?\s*(?:c\. ?)?(BC|\d{1,4}(?:-\d{1,4})? BC)", text[m.end():])
            bc = bool(after) and not re.search(r"\bAD\s*$", text[:m.start()])
            for year in (a, b):
                if year is not None:
                    found.append(1 - year if bc else year)
    return (min(found), max(found)) if found else None


# ---- the sources -----------------------------------------------------------------------------------------------------
PROBLEMS = []


def tidy(text):
    return re.sub(r"\s+", " ", text).strip()


def bare(markup):
    return tidy(html.unescape(re.sub(r"<[^>]*>", " ", markup)))


class Sources:
    """The plain text of each source of the config, by its key."""

    def __init__(self, cfg, pinned):
        self.cfg, self.pinned, self.text = cfg, pinned, {}

    def article(self, item, head):
        rows = json.loads(gzip.decompress((CONTENT / "lexicon" / item / "articles.json.gz").read_bytes()))
        found = [r for r in rows if r[0] == head]
        if len(found) != 1:
            PROBLEMS.append(f"{item} has {len(found)} articles {head!r}")
            return []
        text = re.sub(r"\{[^|}]*\|([^}]*)\}", r"\1", found[0][3]).replace("*", "")
        return [tidy(p) for p in text.split("\n") if p.strip()]

    def encyclopedia(self, term):
        """The paragraphs of an article of the New Schaff-Herzog, without its footnotes and page numbers."""
        raw = self.pinned(self.cfg["schaff_herzog"]).decode()
        raw = raw[raw.index(f">{term}</term>"):]
        raw = raw[raw.index("<def"):raw.index("</def>")]
        raw = re.sub(r"(?s)<note\b.*?</note>|<pb\b[^>]*>", "", raw)
        return [t for t in (tidy(html.unescape(re.sub(r"<[^>]*>", "", p))) for p in re.split(r"(?:<p\b[^>]*>|</p>|<h\d\b[^>]*>|</h\d>|<td\b[^>]*>)", raw)) if t]

    def iiif(self, file):
        """What a library's own catalogue says, from the IIIF manifest: "Label: value" lines."""
        data = json.loads((ROOT / "sources" / "manuscripts" / file).read_text(encoding="utf-8"))
        return [f"{m['label']}: {bare(str(m['value']))}" for m in data["metadata"]]

    def paragraphs(self, key):
        if key not in self.text:
            s = self.cfg["sources"][key]
            if "article" in s:
                self.text[key] = self.article(*s["article"])
            elif "encyclopedia" in s:
                self.text[key] = self.encyclopedia(s["encyclopedia"])
            elif "iiif" in s:
                self.text[key] = self.iiif(s["iiif"])
            else:
                raw = (ROOT / s["file"]).read_text(encoding="utf-8")[:s.get("head")]
                self.text[key] = [bare(p) for p in re.split(r"(?i)<p\b[^>]*>|<br ?/?>|</title>|</description>|\n\n", raw)] if s["file"].endswith((".htm", ".xml")) else [tidy(p) for p in re.split(r"\n\s*\n", re.sub(r"<[^>]*>|[*`]", "", raw))]
        return self.text[key]

    def quote(self, key, spec, name):
        """The words from the first part of "first >> last" to the last, cut out of the one paragraph that has them."""
        first, _, last = spec.partition(" >> ")
        found = []
        for p in self.paragraphs(key):
            at = p.find(first)
            while at >= 0:
                end = p.find(last, at + (len(first) if last else 0)) if last else at
                if end >= 0:
                    found.append(p[at:end + len(last or first)])
                at = p.find(first, at + 1)
        if len(set(found)) != 1:
            PROBLEMS.append(f"{name}: {len(found)} places in {key} have {spec!r}")
            return ""
        if len(found[0]) > 900:
            PROBLEMS.append(f"{name}: the quotation from {key} is {len(found[0])} letters long: {spec!r}")
        return found[0]


# ---- entries ---------------------------------------------------------------------------------------------------------
def dating(sources, name, row):
    """[source, quotation, the words that give the date, first year, last year]"""
    key, spec, words, *fixed = row
    quote = sources.quote(key, spec, name)
    if quote and words not in quote:
        PROBLEMS.append(f"{name}: {words!r} is not in the quotation from {key}")
    years = fixed or years_of(words)
    if not years:
        PROBLEMS.append(f"{name}: no year in {words!r}")
        years = (0, 0)
    return [key, quote, words, years[0], years[-1]]


def event(ident, track, name, dated, rank, site=(), made=(), uses=()):
    first = dated[0]
    y, e = first[3], first[4]
    return {"i": ident, "k": track, "y": y, "e": e if e != y else None, "t": name, "p": rank, "a": [[d[0], d[1], d[3], *([d[4]] if d[4] != d[3] else [])] for d in dated],
            "f": [list(x) for x in made] or None, "r": list(uses) or None, "b": list(site) or None}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("ᵃ", "a").replace("ᵇ", "b").replace("ᵐ", "m")).strip("-")


def configured(cfg, sources):
    out, by = [], {}
    for track, letter in (("edition", "g"), ("manuscript", "m"), ("translation", "t")):
        for x in cfg[track + "s"]:
            ident = f"{letter}-{slug(x['name'])}"
            if ident in by or x["name"] in (o["t"] for o in out):
                PROBLEMS.append(f"{x['name']} is there twice")
            by[x["name"]] = ident
            made = [[k, sources.quote(k, spec, x["name"])] for k, spec in x.get("from", [])]
            out.append(event(ident, track, x["name"], [dating(sources, x["name"], d) for d in x["dated"]], x.get("rank", 1), x.get("site", ()), made))
            out[-1]["uses"] = x.get("uses", [])
            for item in x.get("site", ()):
                if not any((CONTENT / kind / item / "meta.json").exists() for kind in ("manuscript", "bible")):
                    PROBLEMS.append(f"{x['name']}: the site has no {item}")
    for e in out:
        uses = e.pop("uses")
        words = " ".join(q for _, q in e["f"] or [])
        for name, said in uses:
            if name not in by:
                PROBLEMS.append(f"{e['t']}: no entry {name!r}")
            elif said not in words:
                PROBLEMS.append(f"{e['t']}: its base text quotation does not say {said!r}")
        e["r"] = [by[name] for name, _ in uses if name in by] or None
    return out


def papyri(sources, named):
    """The list of papyri in the International Standard Bible Encyclopedia: "P2 Joh 12:12-15 in Greek ... 5th or 6th century." """
    for p in sources.paragraphs("isbe-nt"):
        m = re.match(r"(P\d+)[ :]", p)
        date = re.search(r"\d\w+(?: or \d\w+)? century", p)
        if m and date and m[1] not in named:
            yield event(f"m-{m[1].lower()}", "manuscript", f"Papyrus {m[1]}", [["isbe-nt", p, date[0], *years_of(date[0])]], 2)


def codices(sources, named):
    """The list of manuscripts in the New Schaff-Herzog: "F1: Codex Boreeli (ninth century), now in Utrecht ..." """
    number = 0
    for p in sources.paragraphs("sh-text"):
        m = re.match(r"(\S{1,4}): (Codex [A-Z][\w.-]+(?: (?:[IVX]+\b|\d+|Lauræ|Dionysii|Andreæ))?)[^(]{0,60}\(([^()]*?(?:century|A\.D\.)[^()]*)\)", p)
        if m:
            number += 1
            if m[1] not in named:
                yield event(f"m-codex-{number}", "manuscript", f"{m[2]} ({m[1]})", [["sh-text", p[:m.end()], m[3], *years_of(m[3])]], 2)


def openn():
    """The Hebrew and Coptic manuscripts the site shows from OPenn. The catalogue gives most dates as notBefore and notAfter."""
    for f in sorted((ROOT / "sources" / "manuscripts" / "openn").glob("*.xml")):
        text = f.read_text(encoding="utf-8")
        title = html.unescape(re.search(r"<title>(.*?)</title>", text, re.S)[1])
        name = re.sub(r" :$", "", tidy(title.removeprefix("Description of ")))
        date = re.search(r"<origDate(?: notBefore=\"(\d+)\" notAfter=\"(\d+)\"| when=\"(\d+)\")?\s*(?:/>|>(.*?)</origDate>)", text)
        if not date:
            yield name, None
            continue
        words = tidy(date[4] or "") or (date[3] or f"{int(date[1])}-{int(date[2])}")
        folder, page = f.stem.split("-", 1)
        address = f"https://openn.library.upenn.edu/Data/{folder}/html/{page}.html"
        for item in ("genizah-penn", "british-library-hebrew", "penn-mark"):
            if address in (CONTENT / "manuscript" / item / "images.json").read_text(encoding="utf-8"):
                short = re.sub(r"^(?:Center for Advanced Judaic Studies Library|University of Pennsylvania(?: Museum of Archaeology and Anthropology)?)(?:, Penn)? ?,? ?", "Penn ", name)
                yield short, event(f"m-{slug(f.stem)}", "manuscript", short, [["openn", words, words, *years_of(words)]], 2, [item]) | {"h": address}


def walters():
    shown = {re.match(r"W\.[\dA-Z.-]+", x["label"])[0] for x in json.loads((CONTENT / "manuscript" / "walters-gospels" / "images.json").read_text(encoding="utf-8"))}
    for f in sorted((ROOT / "sources" / "walters").glob("*_tei.xml")):
        text = f.read_text(encoding="utf-8")
        name = bare(re.search(r"(?s)<title[^>]*>(.*?)</title>", text)[1])
        number = re.search(r"W\.[\dA-Z.-]+", name)[0]
        if number.rstrip(".") in {s.rstrip(".") for s in shown}:
            words = bare(re.search(r"(?s)<origDate[^>]*>(.*?)</origDate>", text)[1])
            dated = words.split(" / ")[-1]  # "7192 AM (li-Ādam) / 1684 CE"
            if "fols." not in words:
                dated = re.sub(r" \([^)]*\)", "", dated)  # "(with one 14th-century illumination)"
            yield event(f"m-walters-{slug(number)}", "manuscript", name, [["walters", words, words, *years_of(dated)]], 2, ["walters-gospels"])


def copyrights(covered, skip):
    """The Bibles of the site that state the years of their copyright: from the first year to the last."""
    left = []
    for f in sorted((CONTENT / "bible").glob("*/meta.json")):
        meta = json.loads(f.read_text(encoding="utf-8"))
        if meta["id"] in covered or meta["id"] in skip:
            continue
        said = next((x for x in re.findall(r".+?(?<!Dr)(?<!Pvt)\.(?=\s|$)", tidy(meta.get("attribution") or "")) if "©" in x), "")
        years = [int(y) for y in re.findall(r"(?<!\d)\d{4}(?!\d)", said.split("©")[1])] if said else []
        if said and not years and (own := re.match(r"([^.©]* - (\d{4})\.) ©", tidy(meta["attribution"]))):
            said, years = own[1], [int(own[2])]  # "Indian Revised Version (IRV) Assamese - 2019. ©": the title has the year
        if not years:
            left.append(meta["id"])
            continue
        words = said.strip()
        yield event(f"t-{meta['id']}", "translation", meta["name"], [["copyright", words, words, min(years), max(years)]], 2, [meta["id"]])
    copyrights.left = left


def build(pinned):
    """The events, and the sources they name: {key: {name, item and head of an article of the site, or url}}."""
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    sources = Sources(cfg, pinned)
    out = configured(cfg, sources)
    out += list(papyri(sources, cfg["named_papyri"])) + list(codices(sources, cfg["named_codices"]))
    undated = []
    for name, e in openn():
        out.append(e) if e else undated.append(name)
    out += list(walters())
    covered = {b for e in out for b in e["b"] or []}
    out += list(copyrights(covered, cfg["undated"]))
    if copyrights.left != []:
        PROBLEMS.append(f"no date for these Bibles of the site (give one, or list them under 'undated'): {copyrights.left}")
    if sorted(undated) != sorted(cfg["undated_manuscripts"]):
        PROBLEMS.append(f"manuscripts without a date in their catalogue: {undated}")
    ids = [e["i"] for e in out]
    for i in {i for i in ids if ids.count(i) > 1}:
        PROBLEMS.append(f"two entries have the id {i}")
    used = {d[0] for e in out for d in [*e["a"], *(e["f"] or [])]}
    meta = {}
    for key, s in cfg["sources"].items():
        if key not in used:
            PROBLEMS.append(f"the source {key} is not used")
        meta[key] = {"name": s["name"], **({"item": s["article"][0], "head": s["article"][1]} if "article" in s else {}), **({"url": s["url"]} if "url" in s else {})}
    return out, meta
