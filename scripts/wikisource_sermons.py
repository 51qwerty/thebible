#!/usr/bin/env python3
"""German, Portuguese and French sermons from Wikisource -> content/sermon/<id>/, in the shape the sermon viewer reads. Standard library only.

    python3 scripts/wikisource_sermons.py fetch      keep each page's HTML, unmodified (gzip), under sources/wikisource-sermons/
    python3 scripts/wikisource_sermons.py convert    sources/ -> content/sermon/<id>/
    python3 scripts/verify/wikisource_sermons.py     compare the content with the raw files, with a separate reader

config/wikisource-sermons.json lists the works and, for each sermon, its page. Only pages Wikisource marks "fertig"
(proofread twice against the scan) are listed from the German
Wikisource; from the Portuguese and French ones, sermons whose scan pages are all marked proofread or validated. The text is what the page shows: Wikisource's page numbers, navigation
hidden spacers and the notes Wikisource's editors added
(their "Anmerkungen (Wikisource)"; on the Portuguese pages,
readers' notes) are left out, as are a modern editor's notes where the config says "editor_notes"; the book's own footnotes are kept. A page that is a whole small book begins with its title pages: "start" and "stop" in
the config say where the sermon begins and ends (regular expressions on a block's text). Italics are *marked*, a literal
asterisk is written U+2217. A footnote keeps its mark and is given after its paragraph. Nothing is reworded.
"""
import argparse
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gutenberg_sermons import Node, Tree, clean  # noqa: E402
from spurgeon_refs import parse_reference  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "wikisource-sermons"
OUT = ROOT / "content" / "sermon"
CONFIG = ROOT / "config" / "wikisource-sermons.json"
AGENT = "bible-study-catalogue-script/1.0 (Python)"
BLOCK = {"p", "div", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "table", "tbody", "tr", "ul", "ol", "li", "dl",
         "dd", "dt", "hr", "center", "section", "figure"}
HIDE = re.compile(r"display:\s*none|visibility:\s*hidden|font-size:\s*1%")  # the last: a spacer dot, too small to see
# A page number in the margin is a <div> standing inside the paragraph: taken out first, or the parser would end the paragraph
MARGIN = re.compile(r'<div [^>]*class="PageNumber"[^>]*>(?:(?!<div).)*?</div>', re.S)
CLASSES = ("PageNumber", "ws-noexport", "noprint", "mw-cite-backlink", "mw-empty-elt",
           "mw-editsection")


def page_url(title, lang="de"):
    return f"https://{lang}.wikisource.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="/:(),!'")


def file_of(title):
    name = re.sub(r"[^a-z0-9]+", "-", title.casefold().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})))
    return f"{name.strip('-')[:80]}-{hashlib.sha256(title.encode()).hexdigest()[:8]}.html.gz"


def hidden(n):
    return (n.tag in ("style", "script", "link", "meta", "img") or n.has(*CLASSES) or n.a.get("id") == "textdaten"
            or bool(HIDE.search(n.a.get("style") or "")))


def inline(n, notes):
    if isinstance(n, str):
        return re.sub(r"[ \t\r\n]+", " ", n).replace("*", "\u2217")
    if hidden(n):
        return ""
    if n.tag == "br":
        return "\n"
    if n.tag == "math":
        raise ValueError("a formula stands in the text")
    if n.tag == "sup" and n.has("reference"):
        if find(n, lambda k: k.a.get("data-mw-group") == "WS"):
            return ""  # a note added by Wikisource's editors, not printed in the book
        notes.extend(a.a.get("href", "")[1:] for a in n.kids if isinstance(a, Node) and a.tag == "a")
    s = "".join(inline(k, notes) for k in n.kids)
    if n.tag in ("i", "em") and s.strip():
        lead, tail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
        s = lead + "\n".join(f"*{x.strip()}*" if x.strip() else x for x in s.strip().split("\n")) + tail
    return s


def find(node, test):
    for k in node.kids:
        if isinstance(k, Node):
            if test(k):
                return k
            got = find(k, test)
            if got:
                return got
    return None


# A note a Wikisource reader added, on the Portuguese pages
READER_NOTE = "Nota de usu\u00e1rio da Wikisource"
NOTE_ITEM = re.compile(r'<li [^>]*id="(cite_note[^"]*)".*?</li>', re.S)


def without_reader_notes(page):
    """The page without those notes and the marks that point to them; the book's own footnotes stay."""
    ids = {m[1] for m in NOTE_ITEM.finditer(page) if READER_NOTE in m[0]}
    page = re.sub(r'<sup [^>]*class="[^"]*reference[^>]*>.*?</sup>',
                  lambda m: "" if any(f'href="#{i}"' in m[0] for i in ids) else m[0], page, flags=re.S)
    return NOTE_ITEM.sub(lambda m: "" if m[1] in ids else m[0], page)


# the footnotes and their marks
ALL_NOTES = re.compile(r'<sup [^>]*class="[^"]*reference[^>]*>.*?</sup>|<ol [^>]*class="[^"]*references[^>]*>.*?</ol>', re.S)


def blocks_of(data, notes_too=True):
    """[[kind, (level,) text]] of one page, footnotes after the paragraphs that carry them."""
    tree = Tree()
    page = without_reader_notes(data.decode("utf-8"))
    tree.feed(MARGIN.sub("", page if notes_too else ALL_NOTES.sub("", page)))
    # the text's own box: the page's quality badge is a "mw-parser-output" too
    content = find(tree.root, lambda n: n.a.get("id") == "mw-content-text") or tree.root
    top = find(content, lambda n: n.has("mw-parser-output"))
    footnotes, out = {}, []

    def emit(kind, level, run):
        notes = []
        text = clean("".join(inline(k, notes) for k in run)).strip()
        if text:
            out.append((["h", level, text] if kind == "h" else [kind, text], notes))

    def walk(node, kind):
        run = []

        def flush():
            if run:
                emit(kind, 0, run)
                run.clear()
        kids = list(node.kids)
        while kids:
            k = kids.pop(0)
            if isinstance(k, Node) and k.tag not in BLOCK and not hidden(k) and find(k, lambda x: x.tag in BLOCK):
                kids[:0] = k.kids  # bold round a whole table cell, say: the blocks inside still break the text
                continue
            if isinstance(k, str) or k.tag not in BLOCK:
                run.append(k)
                continue
            if hidden(k):
                if "display" not in (k.a.get("style") or ""):
                    flush()  # an invisible spacer still breaks the line
                continue
            flush()
            if re.fullmatch(r"h[1-6]", k.tag):
                if "Anmerkungen (Wikisource)" not in plain(inline(k, [])):
                    emit("h", int(k.tag[1]), [k])
            elif k.tag == "ol" and k.has("references"):
                for li in k.kids:
                    if isinstance(li, Node) and li.tag == "li":
                        footnotes[li.a.get("id", "")] = clean(inline(li, [])).strip()
            elif k.tag == "tr" and not any(find(c, lambda x: x.tag in BLOCK) for c in k.kids if isinstance(c, Node)):
                notes = []
                cells = [clean(inline(c, notes)).strip() for c in k.kids if isinstance(c, Node)]
                if any(cells):
                    out.append(([kind, "\u2003".join(c for c in cells if c)], notes))
            else:
                walk(k, "q" if k.has("poem") or k.tag == "blockquote" else kind)
        flush()

    walk(top, "p")
    blocks = []
    for block, notes in out:
        blocks.append(block)
        blocks.extend(["p", f"[{n.rsplit('-', 1)[-1]}] {footnotes[n]}"] for n in notes if n in footnotes)
    return blocks


def plain(s):
    return " ".join(s.replace("*", "").split())


BOOKS = [(r"(?:1\.? ?Mose?|Genes)", "Gen"), (r"2\.? ?Mose?|Exod", "Exod"), (r"3\.? ?Mose?", "Lev"), (r"4\. ?Mos", "Num"),
         (r"5\. ?Mos|Deut", "Deut"), (r"1\.? ?Sam(?:uel)?", "1Sam"), (r"2\.? ?Sam(?:uel)?", "2Sam"),
         (r"1\.? ?(?:Kön|Reg)(?:ige)?", "1Kgs"), (r"2\.? ?(?:Kön|Reg)(?:ige)?", "2Kgs"), (r"2\.? ?Chron(?:ik)?", "2Chr"),
         (r"Ps(?:alm)?", "Ps"), (r"Spr(?:üche)?|Sprichw", "Prov"), (r"Hiob", "Job"),
         (r"Jes(?:aia[sh]?|aja)?", "Isa"), (r"Jer(?:em(?:ia[sh]?)?)?", "Jer"), (r"Hes(?:ek(?:iel)?)?|Ezech", "Ezek"),
         (r"Dan(?:iel)?", "Dan"), (r"Hos(?:ea)?", "Hos"), (r"Micha?", "Mic"), (r"Sach(?:arja)?", "Zech"), (r"Mal(?:eachi)?", "Mal"),
         (r"Matth?(?:äus|äi|äl)?", "Matt"), (r"Mar[ck](?:us|i)?", "Mark"), (r"Lu[ck](?:as|ä|ae)?", "Luke"),
         (r"1\.? ?(?:Ep(?:ist)?\. )?Joh(?:annis|annes)?", "1John"), (r"2\.? ?Joh", "2John"), (r"3\.? ?Joh", "3John"),
         (r"Joh(?:annis|annes)?", "John"), (r"Apost?\.?(?: ?-?[Gg]esch(?:ichte)?)?|Apostelg(?:esch)?|Apg|Act", "Acts"), (r"Röm(?:er)?", "Rom"),
         (r"1\.? ?(?:Cor|Kor)(?:inther)?", "1Cor"), (r"2\.? ?(?:Cor|Kor)(?:inther)?", "2Cor"), (r"Gal(?:at(?:er)?)?", "Gal"),
         (r"Eph(?:es(?:er)?)?", "Eph"), (r"Phil(?:ipp(?:er)?)?", "Phil"), (r"(?:Col|Kol)(?:oss(?:er)?)?", "Col"),
         (r"1\.? ?Thess(?:alonicher)?", "1Thess"), (r"2\.? ?Thess(?:alonicher)?", "2Thess"), (r"1\.? ?Tim(?:oth(?:eum|eus)?)?", "1Tim"),
         (r"2\.? ?Tim(?:oth(?:eum|eus)?)?", "2Tim"), (r"Tit(?:um|us)?", "Titus"), (r"Hebr?(?:äer)?|Ebr(?:äer)?", "Heb"),
         (r"Ja[ck](?:ob[iu]?s?)?", "Jas"), (r"1\.? ?(?:St\. )?Pet(?:r(?:i|us)?)?", "1Pet"), (r"2\.? ?Pet(?:r(?:i|us)?)?", "2Pet"),
         (r"Offenb(?:arung)?(?: Joh(?:annis)?)?|Apoc", "Rev")]
REF = re.compile(r"(?<![\w.])(?:" + "|".join(f"(?P<b{i}>{p})" for i, (p, _) in enumerate(BOOKS))
                 + r")\b\.?,? ?(\d+)(?:, ?(?:V\. ?)?(\d+)(?:\s*[-\u2013]\s*(\d+))?)?")


def passage(blocks):
    """(printed reference, [osis]) of the text a sermon is preached on: the first one in the lines at its head. A Psalm
    is taken as a whole chapter, because Luther's Bible numbers its verses differently from the King James."""
    for b in blocks:
        text = plain(b[-1])
        if len(text) > 400:
            text = text[:40]  # the Bible text itself, printed after its reference
        for m in REF.finditer(text):
            book = next(BOOKS[i][1] for i in range(len(BOOKS)) if m[f"b{i}"])
            chapter, verse, end = m.group(len(BOOKS) + 1), m.group(len(BOOKS) + 2), m.group(len(BOOKS) + 3)
            if end and int(end) < int(verse):
                end = None  # "9, 24 – 10, 5" runs into the next chapter: index where it begins
            label = f"{book} {chapter}" + (f":{verse}" + (f"-{end}" if end else "") if verse and book != "Ps" else "")
            osis = parse_reference(label)
            if osis:
                return m[0], osis
    return "", []


def cut(blocks, spec):
    if spec.get("start"):
        blocks = blocks[next(i for i, b in enumerate(blocks) if re.search(spec["start"], plain(b[-1]))):]
    if spec.get("stop"):
        blocks = blocks[:next(i for i, b in enumerate(blocks) if i and re.search(spec["stop"], plain(b[-1])))]
    return blocks


def key(s):
    return re.sub(r"[\W_]+", "", s).casefold()


def convert_page(spec, data):
    whole = blocks_of(data, not spec.get("editor_notes"))
    blocks = cut(whole, spec)
    # the Portuguese pages give a part's number twice, as a heading and again centred below it: keep one
    blocks = [b for i, b in enumerate(blocks) if not (b[0] == "h" and i + 1 < len(blocks) and key(blocks[i + 1][-1]) == key(b[-1]))]
    title = spec.get("title")
    heads = [i for i, b in enumerate(blocks[:4]) if b[0] == "h"]
    if not title and heads:
        title = plain(blocks[heads[0]][2]).rstrip(".")
    title = title or spec["page"].rsplit("/", 1)[-1]
    blocks = [b for i, b in enumerate(blocks) if not (i < 4 and key(b[-1]) == key(title))]
    ref, osis = passage(blocks[:6])
    if not osis and spec.get("start"):  # a small book names its text on the title page, which is left out
        ref, osis = passage(whole[:14])
    if spec.get("osis"):  # a text the reader above cannot read (Roman numerals, the Vulgate's Psalm numbers)
        ref, osis = spec["ref"], spec["osis"]
    return {"title": title, "ref": ref, "osis": osis, "quote": None, "blocks": blocks}


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def raw(spec):
    packed = (RAW / file_of(spec["page"])).read_bytes()
    data = gzip.decompress(packed)
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"{spec['page']}: the file under sources/ is not the pinned one")
    return data


def fetch():
    cfg = load_config()
    RAW.mkdir(parents=True, exist_ok=True)
    for work in cfg["works"].values():
        for spec in work["pages"]:
            path = RAW / file_of(spec["page"])
            if path.exists():
                raw(spec)
                continue
            request = urllib.request.Request(page_url(spec["page"], work.get("lang", "de")), headers={"User-Agent": AGENT})
            while True:
                try:
                    with urllib.request.urlopen(request, timeout=60) as r:
                        data = r.read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 429:
                        raise
                    time.sleep(int(e.headers.get("retry-after") or 10) + 8)
            if hashlib.sha256(data).hexdigest() != spec["sha256"]:
                print(f"changed since it was pinned: {spec['page']}")
                continue
            path.write_bytes(gzip.compress(data, 9, mtime=0))
            time.sleep(6)  # Wikimedia's robots.txt asks for a pause between pages


def meta_of(sid, work):
    lang = work.get("lang", "de")
    page = page_url(work["home"], lang)
    language, checked = {"de": ("German", "proofread against the scans there"),
                         "pt": ("Portuguese", "checked against the scans there"),
                         "fr": ("French", "checked against the scans there")}[lang]
    return {"id": sid, "type": "sermon", "lang": lang, **{k: work[k] for k in ("name", "short", "order", "description", "category")},
            "license": "Public domain",
            "attribution": f"{work['author']}, {work['title']} ({work['year']}). Text from the {language} Wikisource, {checked}. "
                           f"Public domain: {work['why_pd']}.",
            "note": "The works are public domain by age. Wikisource offers its pages under CC BY-SA 4.0.",
            "via": "Wikisource", "via_url": page, "source": "Wikisource", "source_url": page, "managed": "wikisource"}


def convert():
    for sid, work in load_config()["works"].items():
        d = OUT / sid
        d.mkdir(parents=True, exist_ok=True)
        sermons = []
        for n, spec in enumerate(work["pages"], 1):
            s = convert_page(spec, raw(spec))
            s.update(id=str(n), n=str(n), vol=1)
            sermons.append(s)
        obj = {"vol": 1, "series": work["title"], "year": None, "sermons": sermons}
        (d / "vol-01.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        (d / "meta.json").write_text(json.dumps(meta_of(sid, work), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  {sid}: {len(sermons)} sermons, {sum(1 for s in sermons if s['osis'])} indexed by passage")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("fetch", "convert"))
    {"fetch": fetch, "convert": convert}[p.parse_args().command]()
