#!/usr/bin/env python3
"""Read the timeline's sources again, on its own, and compare every event with content/timeline/history/.

World history: the letters and digits of each printed chronology, in order. Every entry must follow the one before it, and
what stands between two entries may only be a date, the era or a footnote.

Manuscripts, translations and printed texts: texts()."""
import gzip
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from canon import ORDER  # noqa: E402

OUT = ROOT / "content" / "timeline" / "history"
BETWEEN = re.compile(r"(?:\d+|BC|AD(?!ate)|Est|before|commonchronology|Dateuncertain)*")


def load(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def place(ref):
    """The place of a verse in the Bible, for sorting."""
    b, c, v = ref.split(".")
    return ORDER.index(b), int(c), int(v)


def signs(text):
    return re.sub(r"[\W_]", "", text)


def printed(path):
    """The letters and digits of a volume's chronology, without page numbers and footnotes, and those of the whole volume."""
    data = gzip.decompress(path.read_bytes())
    text = data.decode(re.search(rb"charset=[\"']?([\w-]+)", data)[1].decode())
    text = text[text.rindex("JOHN RUDD"):]
    text = re.sub(r"(?s)<span[^>]*class=[\"']pagenum.*?</span>", "", text)
    whole = signs(html.unescape(re.sub(r"<[^>]*>", "", text)))
    text = re.sub(r"(?si)<a[^>]*href=[\"']#(?:footnote|note)[^>]*>.*?</a>", "", text)
    text = html.unescape(re.sub(r"(?s)<!--.*?-->|<[^>]*>", "", text))
    text = text[re.search(r"\n\s*(?:B\.C\.|A\.D\.)\s*\n", text).start():]
    end = re.search(r"END OF VOLUME|FOOTNOTES?:?\s*\n|\*\*\* ?END|End of (?:the )?Project Gutenberg", text, re.I)
    text = re.sub(r"\[Footnote[^\]]*\]|\[(?:\d+|[A-Z])\]", "", text[:end.start()])
    return signs(text), whole


CENTURIES = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split()


def says(quote, year):
    """Whether the words hold the year itself, its last two digits in a range (383-84), or its century."""
    quote = re.sub(r"[۰-۹]", lambda m: str(int(m[0])), quote)
    n = 1 - year if year < 1 else year
    century = (n + 99) // 100
    names = [rf"{century}(?:st|nd|rd|d|th)", *([CENTURIES[century - 1]] if century <= len(CENTURIES) else [])]
    return bool(re.search(rf"(?<!\d){n}(?!\d)|\d[-–‑/]{n % 100:02}(?!\d)|\b(?:{'|'.join(names)})\b", quote, re.I))


def texts(events):
    """Manuscripts, translations and printed texts: the letters of every quotation stand together in the raw source, and hold
    the years. Returns the differences, the number of quotations and of their letters and digits."""
    cfg, bad = load(ROOT / "config" / "timeline-texts.json"), []
    mine = [e for e in events if e["k"] in ("manuscript", "translation", "edition")]
    ids, sources, letters, count = {e["i"]: e for e in mine}, load(OUT / "meta.json")["sources"], 0, 0

    def plain(raw):
        return signs(html.unescape(re.sub(r"<[^>]*>", "", raw)))

    def raw_of(key):
        s = cfg["sources"][key]
        if "article" in s:
            item, head = s["article"]
            return signs(re.sub(r"\{[^|}]*\|", "", next(r[3] for r in load(ROOT / "content/lexicon" / item / "articles.json.gz") if r[0] == head)))
        if "encyclopedia" in s:
            raw = gzip.decompress((ROOT / "sources/timeline" / cfg["schaff_herzog"]["file"]).read_bytes()).decode()
            return plain(re.sub(r"(?s)<note\b.*?</note>", "", raw))
        if "iiif" in s:
            return "".join(plain(f"{m['label']} {m['value']}") for m in load(ROOT / "sources/manuscripts" / s["iiif"])["metadata"])
        return plain((ROOT / s["file"]).read_text(encoding="utf-8"))

    raws = {}
    tei = {k: [plain(f.read_text(encoding="utf-8")) for f in (ROOT / "sources" / folder).rglob("*.xml")] for k, folder in (("openn", "manuscripts/openn"), ("walters", "walters"))}
    dates = "".join(m[0] for f in (ROOT / "sources/manuscripts/openn").glob("*.xml") for m in re.finditer(r"<origDate[^>]*>", f.read_text(encoding="utf-8")))
    for e in mine:
        for key, quote, *years in [*e["a"], *e.get("f", [])]:
            count += 1
            letters += len(signs(quote))
            if key not in sources:
                bad.append(f"{e['i']}: no source {key}")
            if key == "copyright":
                found = signs(quote) in signs(load(ROOT / "content/bible" / e["b"][0] / "meta.json")["attribution"])
            elif key in tei:
                a, _, z = quote.partition("-")
                found = any(signs(quote) in t for t in tei[key]) or f'notBefore="{a:0>4}" notAfter="{z:0>4}"' in dates or f'when="{a:0>4}"' in dates
            else:
                raws.setdefault(key, raw_of(key))
                found = signs(quote) in raws[key]
            if not found:
                bad.append(f"{e['i']}: not in {key}: {quote[:70]}")
            for y in years:
                if not says(quote, y) and not any(says(a[1], y) for a in e["a"]):  # a span may be told in two quotations
                    bad.append(f"{e['i']}: {y} is not in the words: {quote[:120]}")
        if [e["y"], e.get("e", e["y"])] != [e["a"][0][2], e["a"][0][-1]] or not all(a[2] <= a[-1] for a in e["a"]):
            bad.append(f"{e['i']}: years")
        for r in e.get("r", []):
            if r not in ids or r == e["i"]:
                bad.append(f"{e['i']}: made from {r}, which is not there")
        for b in e.get("b", []):
            if not any((ROOT / "content" / kind / b / "meta.json").exists() for kind in ("manuscript", "bible")):
                bad.append(f"{e['i']}: the site has no {b}")
    known = {b for e in mine for b in e.get("b", [])} | set(cfg["undated"])
    for f in (ROOT / "content" / "bible").glob("*/meta.json"):
        if load(f)["id"] not in known:
            bad.append(f"the Bible {load(f)['id']} is neither on the line nor listed as undated")
    return bad, count, letters


def main():
    cfg = load(ROOT / "config" / "timeline.json")
    events = load(OUT / "events.json.gz")
    bad, letters = [], 0

    # world history
    for v in cfg["volumes"]:
        (text, whole), at, era = printed(ROOT / "sources" / "timeline" / v["file"]), 0, ""
        mine = sorted((e for e in events if e["k"] == "world" and e["i"].startswith(f"w{v['volume']}.")), key=lambda e: int(e["i"].split(".")[1]))
        year = None
        for e in mine:
            words = signs(e["t"])
            start = text.find(words, at)
            if signs(e.get("n", "")) not in whole:
                bad.append(f"{e['i']}: footnote")
            if start < 0:
                bad.append(f"{e['i']}: not in the source, or out of order: {e['t'][:60]}")
                continue
            gap = text[at:start]
            if not BETWEEN.fullmatch(gap):
                bad.append(f"{e['i']}: left out before it: {gap[:80]}")
            era = "AD" if re.search(r"AD(?!ate)", gap) else "BC" if "BC" in gap else era
            number = re.search(r"\d", gap)
            printed_year = re.match(r"\D*(\d+)", e["d"])[1]
            if number and printed_year not in gap:
                bad.append(f"{e['i']}: the source has {gap}, the event {e['d']}")
            if number:
                year = e["y"]
            if e["y"] != year or e["y"] != (1 - int(printed_year) if era == "BC" else int(printed_year)):
                bad.append(f"{e['i']}: year {e['y']}, printed {printed_year} {era}")
            at = start + len(words)
            letters += len(words)
        if signs(text[at:]) and not BETWEEN.fullmatch(text[at:]):
            bad.append(f"volume {v['volume']}: left out at the end: {text[at:][:80]}")

    # the Bible
    src = ROOT / "sources" / "places" / "theographic"
    osis = {r["id"]: r["fields"]["osisRef"] for r in load(src / "verses.json.gz")}
    names = sorted(osis.values(), key=place)
    after = {o: n for n, o in enumerate(names)}
    theirs = {f"b{r['fields']['eventID']}": r["fields"] for r in load(src / "events.json.gz")}
    mine = {e["i"]: e for e in events if e["k"] in ("bible", "jones")}
    refs = 0
    if theirs.keys() != mine.keys():
        bad.append(f"Bible events: {len(theirs)} in the source, {len(mine)} here")
    for i in theirs.keys() & mine.keys():
        f, e = theirs[i], mine[i]
        got = set()
        for run in e.get("v", []):
            a, _, z = run.partition("-")
            got |= set(names[after[a]:after[z or a] + 1])
        refs += len(got)
        length = re.match(r"([\d.]+)Y", f["duration"])
        end = e["y"] + int(float(length[1])) if length and float(length[1]) >= 2 else None
        if (e["t"], e["y"], e.get("e")) != (f["title"], int(f["startDate"].split("-")[0] or "-" + f["startDate"].split("-")[1]), end):
            bad.append(f"{i}: title, year or length")
        if got != {osis[x] for x in f["verses"]}:
            bad.append(f"{i}: verses")

    # church history: the heading is on the page its link opens, and holds the years
    church = [e for e in events if e["k"] == "church"]
    books = {}
    for e in church:
        link = e["l"][0]
        key = (link["item"], link["w"])
        if key not in books:
            books[key] = load(ROOT / "content" / "background" / key[0] / f"{key[1]}.en.json.gz")["books"]
        if signs(e["t"]) not in signs(json.dumps(books[key][link["b"]], ensure_ascii=False).replace("\\n", " ")):
            bad.append(f"{e['i']}: heading not on the page: {e['t']}")
        if str(e["y"]) not in e["t"] or str(e.get("e", e["y"])) not in e["t"]:
            bad.append(f"{e['i']}: years not in the heading: {e['t']}")

    # Ussher: every paragraph is in the 1658 text, and has its year in its own margin
    raw = gzip.decompress((ROOT / "sources" / "timeline" / cfg["ussher"]["file"]).read_bytes()).decode()
    raw = raw[raw.index("<text"):]
    raw = re.sub(r"(?s)<note\b.*?</note>|<am\b.*?</am>", "", raw)
    raw = re.sub(r'(?s)<g ref="char:EOLhyphen"\s*/>', "", raw)
    book, years, opened, ends = [], [], [], {}
    length = 0
    for part in re.split(r"(?s)(<label\b.*?</label>|<p\b[^>]*>|</p>)", raw):
        if part.startswith("<label"):
            label = signs(html.unescape(re.sub(r"<[^>]*>", " ", part)))
            m = re.match(r"(?i)Yearbefore\w*?t(\d+)|Yearafter\w*?t(\d+)|YearoftheWorld(\d+)", label)
            if m:
                years.append((length, "b" if m[1] else "a" if m[2] else "w", int(m[1] or m[2] or m[3])))
        elif part.startswith("<p") and part[2:3] in " >\n":
            opened.append(length)
        elif part == "</p>":
            start = opened.pop()
            ends[start] = max(ends.get(start, 0), length)  # a paragraph may hold others
        else:
            text = signs(html.unescape(re.sub(r"<[^>]*>", "", part)).replace("ſ", "s"))
            book.append(text)
            length += len(text)
    book, at, ussher = "".join(book), 0, [e for e in events if e["k"] == "ussher"]
    for e in sorted(ussher, key=lambda e: int(e["i"][1:])):
        words = signs(e["t"])
        start = book.find(words, at)
        if start < 0:
            bad.append(f"{e['i']}: not in Ussher's text, or out of order: {e['t'][:60]}")
            continue
        at = start + 1
        near = [y for y in years if start <= y[0] <= ends.get(start, 0)]
        iso = {"b": lambda n: 1 - n, "a": lambda n: n, "w": lambda n: n - 4003}
        if e["y"] not in [iso[k](n) for _, k, n in near]:
            bad.append(f"{e['i']}: {e['y']} is not in its margin: {near}")

    # Hales and the other creation dates: the figures are in Easton's article or the Britannica's page
    easton = signs((ROOT / "content" / "lexicon" / "easton" / "dictionary.json").read_text(encoding="utf-8"))
    page = signs((ROOT / "sources" / "timeline" / cfg["britannica"]["file"]).read_text(encoding="utf-8"))
    for e in (e for e in events if e["k"] in ("hales", "creation")):
        if e["k"] == "creation" and not all(signs(x) in (easton if e["q"] == "easton" else page) for x in e["m"].split(" … ")):
            bad.append(f"{e['i']}: not in the source: {e['m']}")
        name = signs(e["t"].split(": ")[-1])
        if e["q"] == "easton" and f"{name}{1895 - e['y']}" not in easton and not re.search(rf"{name.replace('theTemple', '.{0,3}theTemple')}\d{{3,4}}{1 - e['y']}", easton):
            bad.append(f"{e['i']}: year {e['y']}")

    # Bible: a year counted from a verse. Follow each back to a start.
    counted = {e["i"]: e for e in events if e["k"] == "bible"}
    for e in counted.values():
        seen, x = set(), e
        while x["c"].get("f"):
            if x["i"] in seen or x["c"]["f"] not in counted:
                bad.append(f"{e['i']}: its counting leads nowhere")
                break
            seen.add(x["i"])
            x = counted[x["c"]["f"]]

    more, quotes, quoted = texts(events)
    bad += more

    for line in bad[:30]:
        print(line)
    world = sum(e["k"] == "world" for e in events)
    print(f"timeline: {world} world entries ({letters} letters and digits), {len(mine)} Bible events ({refs} verse references), "
          f"{len(church)} church headings, {len(ussher)} paragraphs of Ussher, {len(counted)} Bible years counted, "
          f"{quotes} quotations on manuscripts, translations and printed texts ({quoted} letters and digits), {len(bad)} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
