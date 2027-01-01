#!/usr/bin/env python3
"""Books that exist only as page images, read into text by software (docs/SCANS.md).

    python3 scripts/scans.py fetch          # read the page images with Tesseract into sources/scans/<id>.json.gz
    python3 scripts/scans.py import         # write content/guide/scan-<id>/ from those files
    python3 scripts/scans.py review <id>    # list the doubtful words of a book, with a link to each page image

The list is config/scans.json. Every page is read twice, with Tesseract's most accurate English model and with its fast
one, and both readings are kept. The text shown is the first reading, word for word: nothing is respelled or guessed.
A word the two readings disagree on and the first was unsure of is followed by [?]. Every page of the book carries a
link to its image. Only "fetch" needs Tesseract and a network; "import" needs the standard library alone.
Fetch needs: tesseract (5.x), its packaged "eng" model, and tessdata_best's eng.traineddata in $TESSDATA_BEST.
"""
import collections
import concurrent.futures
import csv
import difflib
import gzip
import hashlib
import io
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
import limits  # noqa: E402

ROOT = extras.ROOT
LIST = ROOT / "config" / "scans.json"
CACHE = ROOT / ".cache" / "scans"  # page images; not kept: the raw file records the address and SHA-256 of each
IMAGE_LIMIT = 30_000_000
AGENT = {"User-Agent": "static-bible-site/1.0"}
BEST_SHA256 = "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba"
NOISE = 30  # a line whose middle word Tesseract believes less than this is not text
UNSURE = 60  # Tesseract's confidence (0 to 100) under which a word the second reading disputes is marked
PART_SIZE = 150_000


def books():
    return json.loads(LIST.read_text(encoding="utf-8"))["books"]


def raw_path(b):
    return ROOT / "sources" / "scans" / f"{b['id']}.json.gz"


def get(address, limit=IMAGE_LIMIT):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers=AGENT), timeout=120) as r:
                data = r.read(limit + 1)
            break
        except OSError:  # a dropped connection: wait and ask again
            if attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))
    if len(data) > limit:
        sys.exit(f"{address}: too large")
    return data


# ---- reading the page images ----------------------------------------------------------------------------------------
def tesseract(image, models=None, psm=4):
    """The words Tesseract finds, as lines: [[text, confidence, left, top, width, height], ...]."""
    command = ["tesseract", str(image), "stdout", "--psm", str(psm), "-l", "eng"]
    if models:
        command += ["--tessdata-dir", str(models)]
    out = subprocess.run(command + ["-c", "tessedit_create_tsv=1"], capture_output=True, check=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout
    lines = collections.OrderedDict()
    for row in csv.DictReader(io.StringIO(out.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] == "5" and row["text"].strip():
            key = (row["block_num"], row["par_num"], row["line_num"])
            lines.setdefault(key, []).append([row["text"], round(float(row["conf"])),
                                             *(int(row[k]) for k in ("left", "top", "width", "height"))])
    return list(lines.values())


def fetch():
    best = Path(os.environ.get("TESSDATA_BEST", ""))
    model = best / "eng.traineddata"
    if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest() != BEST_SHA256:
        sys.exit("set TESSDATA_BEST to a folder holding tessdata_best 4.1.0's eng.traineddata (docs/SCANS.md)")
    version = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    for b in books():
        if raw_path(b).exists():
            continue
        manifest = json.loads(get(f"https://iiif.archive.org/iiif/3/{b['archive_id']}/manifest.json"))
        addresses = [c["items"][0]["items"][0]["body"]["id"] for c in manifest["items"]]
        folder = CACHE / b["id"]
        folder.mkdir(parents=True, exist_ok=True)

        def leaf(n):
            f = folder / f"{n:04d}.jpg"
            if not f.exists():
                part = f.with_suffix(".part")
                part.write_bytes(get(addresses[n]))
                part.replace(f)
            return {"leaf": n, "image": addresses[n], "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                    "lines": tesseract(f, best, psm),
                    "second": [w[0] for line in tesseract(f, psm=psm) for w in line]}

        first, last = b["leaves"]
        psm = b.get("psm", 4)  # 6 reads the page as one block: 4 can miss a heading under a rule
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 1) as pool:
            leaves = list(pool.map(leaf, range(first, last + 1)))
        raw = {"archive_id": b["archive_id"], "engine": version, "model_sha256": BEST_SHA256, "leaves": leaves}
        raw_path(b).parent.mkdir(parents=True, exist_ok=True)
        raw_path(b).write_bytes(gzip.compress(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
        print("  read", raw_path(b).relative_to(ROOT), len(leaves), "page images")


def raw(b):
    return json.loads(limits.inflate(raw_path(b).read_bytes(), raw_path(b).name, wbits=31))


# ---- which words are doubtful ----------------------------------------------------------------------------------------
def bare(word):
    """A word as compared between the two readings: the shape of a quotation mark or dash is not a disagreement."""
    return word.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "—": "-", "–": "-"}))


def readings(leaf):
    """The leaf's lines as lists of word dicts, each with what the second reading had where it differs."""
    words = [{"t": w[0], "conf": w[1], "x": w[2], "y": w[3], "w": w[4], "h": w[5]} for line in leaf["lines"] for w in line]
    second = leaf["second"]
    match = difflib.SequenceMatcher(None, [bare(w["t"]) for w in words], [bare(t) for t in second], autojunk=False)
    for tag, i, j, k, m in match.get_opcodes():
        if tag in ("replace", "delete"):
            for n in range(i, j):
                # word for word where the two readings have as many words here, else all the second one had for them
                words[n]["other"] = second[k + n - i] if j - i == m - k else " ".join(second[k:m])
    for w in words:
        # The accurate model often takes this print's "i" for "1" ("1s", "1t"). Where the fast model read the same word
        # with the letter, that reading is taken: the one case in which the second reading is shown.
        t, other = w["t"], w.get("other")
        if other and "1" in t and len(t) > 1 and re.search(r"[A-Za-z]", other) \
                and (other in (t.replace("1", "i"), t.replace("1", "I")) or (t, other) == ("18", "is")):
            w["t"] = w.pop("other")
    it = iter(words)
    return [[next(it) for _ in line] for line in leaf["lines"]]


def doubtful(word):
    return "other" in word and word["conf"] < UNSURE


# ---- the layout of a page --------------------------------------------------------------------------------------------
def line_of(words):
    left, right = words[0]["x"], words[-1]["x"] + words[-1]["w"]
    text = " ".join(w["t"] for w in words)
    return {"words": words, "x": left, "right": right, "y": statistics.median(w["y"] + w["h"] / 2 for w in words),
            "cw": (right - left) / max(len(text), 1), "text": text}


def fit(points):
    """A straight line x = a + b*y through the page's left or right edge, ignoring the lines that stand off it."""
    keep = points
    for _ in range(4):
        my = statistics.fmean(y for y, _ in keep)
        mx = statistics.fmean(x for _, x in keep)
        spread = sum((y - my) ** 2 for y, _ in keep)
        slope = sum((y - my) * (x - mx) for y, x in keep) / spread if spread else 0
        off = [abs(x - mx - slope * (y - my)) for y, x in points]
        near = [p for p, d in zip(points, off) if d <= max(12, sorted(off)[len(off) // 2])]
        keep = near if len(near) > 2 else points
    return lambda y: mx + slope * (y - my)


SIGNATURE = re.compile(r"\d{1,2}\s?\*?")


MARK = re.compile(r"[*†‡§|%¥]")  # a footnote's mark, or what the software makes of one


NOTE = re.compile(r"[*†‡§|%¥]|[\dTtfi]{1,2}\W{0,2} ?(?=[A-Z0-9])")  # the same, at the start of a note set apart


def letters_of(text):
    return re.sub(r"[^A-Z]", "", text.upper())


def is_head(first, head):
    """Whether a page's first line is this running head, allowing for letters the software mistook in it."""
    line, head = letters_of(first), letters_of(head)
    if not head or len(line) > 1.4 * len(head) + 4 or len(line) < 0.7 * len(head):
        return False
    same = sum(m.size for m in difflib.SequenceMatcher(None, head, line, autojunk=False).get_matching_blocks())
    return same >= 0.75 * len(head)


def printed_rule(line):
    """A ruled line across the page, which the software writes as dashes and scraps of words."""
    return any("———" in w["t"] or "———" in w.get("other", "") for w in line["words"]) \
        and statistics.median(w["conf"] for w in line["words"]) < 60


def without_margin_marks(line):
    """The line without the strokes a reader pencilled beside it, which are not the book's."""
    words = list(line["words"])

    def apart(end):  # well clear of the word beside it, as a stroke in the margin is and a printed dash is not
        a, b = (words[0], words[1]) if end == 0 else (words[-2], words[-1])
        return b["x"] - a["x"] - a["w"] > 2 * line["cw"]

    for end in (0, -1):
        while len(words) > 1 and re.fullmatch(r"[-|\\/()]{1,2}", words[end]["t"]) and apart(end):
            words.pop(end)
        while words and words[end]["conf"] < 80 and re.fullmatch(r"[|\\/_~^{}<>\[\]=•«»]+", words[end]["t"]):
            words.pop(end)
    # and a speck read as a letter or two, standing off from the end of the line
    if len(words) > 1 and words[-1]["conf"] < 60 and len(words[-1]["t"]) <= 2 \
            and words[-1]["x"] - words[-2]["x"] - words[-2]["w"] > 3 * line["cw"]:
        words.pop()
    return line if len(words) == len(line["words"]) else line_of(words) if words else None


def whole_lines(lines, pitch):
    """A raised mark can make the software read one printed line as two, the later half first: put them together."""
    out = []
    for ln in lines:
        prev = out[-1] if out else None
        if prev and abs(ln["y"] - prev["y"]) < 0.4 * pitch and (ln["x"] >= prev["right"] or ln["right"] <= prev["x"]):
            first, second = sorted((prev, ln), key=lambda part: part["x"])
            out[-1] = line_of(first["words"] + second["words"])
        else:
            out.append(ln)
    return out


def speck(ln):
    """A spot read as text: all without confidence, or under four letters and digits and not a chapter's numeral."""
    sure = statistics.fmean(w["conf"] for w in ln["words"])
    return sure < 35 or (sure < 70 and sum(c.isalnum() for c in ln["text"]) < 4
                         and not re.fullmatch(r"[IVXL]+\.?", ln["text"]))


def furniture(lines, heads):
    """The page without its running head, page number and printer's signature mark."""
    # a speck or two read above the running head
    while heads and len(lines) > 1 and not re.search(r"[A-Za-z]{3}", lines[0]["text"]) \
            and len(lines[0]["text"]) <= 6 and statistics.median(w["conf"] for w in lines[0]["words"]) < 70:
        lines = lines[1:]
    for _ in range(2):  # the page number is sometimes read as a line of its own, above the head
        if not lines:
            break
        first = lines[0]["text"]
        # the running head, whatever the software made of the page number beside it
        if re.fullmatch(r"[\divxl]{1,4}", first) or any(h in first.upper() and len(first) <= len(h) + 10
                                                      or is_head(first, h) for h in heads):
            lines = lines[1:]
        else:
            break
        if not re.fullmatch(r"\d{1,3}", first):
            break
    if lines and SIGNATURE.fullmatch(lines[-1]["text"]):
        lines = lines[:-1]
    return lines


def noise(line):
    """A stamp, handwriting, the other side showing through: marks in which Tesseract finds no words it believes."""
    return statistics.median(w["conf"] for w in line["words"]) < NOISE and max(w["conf"] for w in line["words"]) < 80


def measures(leaves):
    """The book's usual distance between lines and width of a character."""
    gaps, widths = [], []
    for leaf in leaves:
        lines = [ln for ln in map(line_of, readings(leaf)) if not noise(ln)]
        gaps += [q["y"] - p["y"] for p, q in zip(lines, lines[1:]) if q["y"] > p["y"]]
        widths += [ln["cw"] for ln in lines if len(ln["text"]) > 40]
    return statistics.median(gaps), statistics.median(widths)


def without_sidenotes(lines, notes):
    """The lines without the words of the notes cut into the left of the text.

    "sidenotes" in the config lists each note by leaf as [top, bottom, right edge, text]: the box it fills on
    the page image, and its words as the image shows them. A line set beside a note is given back the margin,
    so that it is not taken to begin a paragraph."""
    out = []
    for line in lines:
        middle = sum(w["y"] + w["h"] / 2 for w in line) / len(line)
        note = next((n for n in notes if n[0] <= middle <= n[1]), None)
        if note:
            right = note[2]
            line = [w for w in line if w["x"] + w["w"] > right]
            if line and line[0]["x"] < right + 60:
                margin = right - 355
                line[0] = {**line[0], "x": margin, "w": line[0]["w"] + line[0]["x"] - margin}
        if line:
            out.append(line)
    return out


def without_figures(lines, boxes):
    """The lines without what the software read out of an engraving or its caption.

    "figures" in the config lists, by leaf, the boxes [left, top, right, bottom] that the engravings and their
    captions fill on the page image. A line set beside one at the left is given back the margin."""
    margin = sorted(line[0]["x"] for line in lines)[len(lines) // 10] if lines else 0
    out = []
    for line in lines:
        kept, beside = [], None
        for w in line:
            x, y = w["x"] + w["w"] / 2, w["y"] + w["h"] / 2
            if any(l - 8 <= x <= r + 8 and t - 8 <= y <= bottom + 8 for l, t, r, bottom in boxes):
                continue
            kept.append(w)
        if kept:
            y = statistics.median(w["y"] + w["h"] / 2 for w in kept)
            beside = [r for l, t, r, bottom in boxes if t <= y <= bottom and l < margin + 300 and kept[0]["x"] >= r - 8]
            if beside and kept[0]["x"] < max(beside) + 90:
                kept[0] = {**kept[0], "x": margin, "w": kept[0]["w"] + kept[0]["x"] - margin}
            out.append(kept)
    return out


def layout(leaf, b, pitch, width):
    """The page as [(kind, [line, ...])] in reading order: p, note, small (verse or quotation) or head."""
    lines = readings(leaf)
    if str(leaf["leaf"]) in b.get("sidenotes", {}):
        lines = without_sidenotes(lines, b["sidenotes"][str(leaf["leaf"])])
    if str(leaf["leaf"]) in b.get("figures", {}):
        lines = without_figures(lines, b["figures"][str(leaf["leaf"])])
    lines = [line_of(w) for w in lines]
    # lines somebody has compared with the page image (config "checked"): the only changes to what the software read
    checked = b.get("checked", {}).get(str(leaf["leaf"]), {})
    for n, ln in enumerate(lines):
        if ln["text"] in checked:
            new = checked[ln["text"]]
            lines[n] = {**ln, "text": new, "words": [{**ln["words"][0], "t": new, "conf": 100}] if new else []}
            lines[n]["words"] and lines[n]["words"][0].pop("other", None)
    lines = [ln for ln in lines if ln["words"] and not printed_rule(ln)
             and not any(re.fullmatch(pattern, ln["text"]) for pattern in b.get("drop", ()))]  # signatures, stray heads
    if b.get("specks"):  # browned paper: the software reads its spots as a letter or two
        lines = [ln for ln in lines if not speck(ln)]
    if "chapters" in b:
        lines = whole_lines(lines, pitch)
    if b.get("margin_marks"):
        lines = [ln for ln in map(without_margin_marks, lines) if ln]
    edge = sorted(ln["x"] for ln in lines if not noise(ln))
    edge = edge[len(edge) // 10] if edge else 0  # where the page's full lines begin
    # A short last line of a paragraph is often read without confidence: it stays where it follows on at the margin.
    lines = [ln for i, ln in enumerate(lines) if not noise(ln) or (
        i and abs(ln["x"] - edge) < 1.5 * width and ln["y"] - lines[i - 1]["y"] < 1.25 * pitch
        and re.search(r"[A-Za-z]{2}", ln["text"]))]
    if leaf["leaf"] in b.get("pictures", ()):  # an engraving, in which the software sees scraps of words
        lines = [ln for ln in lines if statistics.median(w["conf"] for w in ln["words"]) >= 65]
    heads = set() if leaf["leaf"] in b.get("no_running_head", ()) else {h.upper().strip(" .") for h in b.get("running_heads", [])}
    lines = furniture(lines, heads)
    if "chapters" in b and len(lines) > 1:  # a signature's letter at the foot, set well in from the margin
        foot = lines[-1]
        if re.fullmatch(r"[A-Z]{1,2}\d?", foot["text"]) and foot["x"] > edge + 0.2 * max(ln["right"] - ln["x"] for ln in lines):
            lines = lines[:-1]
    # a signature mark read badly: a few characters alone, set apart in the middle of the foot
    if len(lines) > 1 and len(lines[-1]["text"].replace(" ", "")) <= 4 and (lines[-1]["y"] - lines[-2]["y"] > 1.15 * pitch
                                                                  or max(w["conf"] for w in lines[-1]["words"]) < 75) \
            and lines[-1]["x"] > min(ln["x"] for ln in lines) + 0.2 * max(ln["right"] - ln["x"] for ln in lines):
        lines = lines[:-1]
    if not lines:
        return []
    full = [ln for ln in lines if ln["right"] - ln["x"] > 0.6 * max(x["right"] - x["x"] for x in lines)] or lines
    left = fit([(ln["y"], ln["x"]) for ln in full])
    measure = statistics.median(ln["right"] - ln["x"] for ln in full)
    for n, ln in enumerate(lines):
        before = ln["y"] - lines[n - 1]["y"] if n else None
        after = lines[n + 1]["y"] - ln["y"] if n + 1 < len(lines) else None
        near = min(g for g in (before, after, 10 ** 6) if g is not None)
        length = ln["right"] - ln["x"]
        ln["small"] = len(ln["text"]) > 15 and ((near < 0.85 * pitch and ln["cw"] < 0.95 * width)
                                              or (near < 0.96 * pitch and ln["cw"] < 0.82 * width))
        ln["indent"] = ln["x"] - left(ln["y"])
        ln["gap"] = before
        ln["short"] = length < 0.82 * measure
        letters = [c for c in ln["text"] if c.isalpha()]
        ln["caps"] = bool(letters) and sum(c.isupper() for c in letters) > 0.8 * len(letters)
        ln["centred"] = ln["indent"] > 0.07 * measure and ln["indent"] + length < 0.96 * measure
    if "chapters" in b:  # a short line under small type, set as close, is in small type too
        for prev, ln in zip(lines, lines[1:]):
            if prev["small"] and not ln["small"] and len(ln["text"]) <= 15 and ln["gap"] < 0.9 * pitch:
                ln["small"] = True
    # footnotes: from the first line set apart from the text that opens with a note's mark and is followed by no gap
    foot = len(lines)
    for i in range(1, len(lines) if b.get("footnotes", True) else 1):
        rest = lines[i:]
        size = statistics.fmean(ln["cw"] for ln in rest) / width  # notes are in smaller type
        apart = (lines[i]["gap"] or 0) > 1.2 * pitch and NOTE.match(lines[i]["text"]) and size < 0.95
        marked = MARK.match(lines[i]["text"]) and size < 0.85 and len(rest) < 5
        alone = (lines[i]["gap"] or 0) > 1.4 * pitch and NOTE.match(lines[i]["text"]) and len(rest) < 3
        centred = len(rest) == 1 and MARK.match(lines[i]["text"]) and lines[i]["indent"] > 0.07 * measure
        starred = lines[i]["text"][0] in "*†‡" and len(rest) < 4 and (lines[i]["gap"] or 0) > 1.05 * pitch
        if (apart or marked or alone or starred or centred and lines[i]["gap"] > 1.1 * pitch) and all(ln["gap"] < 1.05 * pitch or MARK.match(ln["text"]) for ln in rest[1:]):
            foot = i
            break
    if leaf["leaf"] in b.get("as_printed", ()):  # a title page or table of contents: every line stands as it is
        return [("small", lines)]
    out = []
    title = 0  # inside a chapter's heading: 1 after "CHAPTER", 2 once its subject has begun

    def add(kind, ln, new):
        if new or not out or out[-1][0] != kind:
            out.append((kind, [ln]))
        else:
            out[-1][1].append(ln)

    for n, ln in enumerate(lines):
        gap = ln["gap"] or 0
        if b.get("numbered_heads") and re.match(r"\d{1,3}\.—", ln["text"]):  # a numbered note's heading
            add("head", ln, True)
            title = 0
        elif re.fullmatch(r"CHAPTER [\w.,]{1,8}", ln["text"].replace(" [?]", "")) and ln["centred"]:
            add("head", ln, True)
            title = 1
        elif (title == 1 and ("chapters" not in b or ln["centred"] or ln["caps"])) or (title == 2 and gap < 1.3 * pitch and not lines[n - 1]["text"].endswith(".")):
            add("head", ln, False)
            title = 2
        elif n >= foot:
            title = 0
            add("note", ln, MARK.match(ln["text"]) is not None)
        elif ln["small"]:
            title = 0
            add("small", ln, gap > 1.5 * pitch)
        elif ln["centred"] and ln["caps"] and not (b.get("lists") and (len(ln["text"]) < 10 or re.search(r"\d", ln["text"]))):
            title = 0
            add("head", ln, False)
        else:
            title = 0
            indented = ln["indent"] > 0.025 * measure
            if n and lines[n - 1]["text"] == b.get("drop_caps", {}).get(str(leaf["leaf"])):  # set in beside a large first letter
                indented = False
            # a list's item runs on in lines set further in, which go on in small letters
            if b.get("lists") and indented and ln["text"][0].islower() and not re.match(r"[a-z][,.)] ", ln["text"]):
                indented = False
            if b.get("lists") and re.match(r"(\S{1,2}[,)]|\d{1,2}\.|[a-n]\.) [A-Z“(]", ln["text"]):  # a list's next item
                indented = True
            if b.get("lists") and n and re.search(r"([,:]| R\.)$", lines[n - 1]["text"]) and len(ln["text"]) < 8:
                indented = False  # the end of a reference, set on a line of its own
            add("p", ln, indented or (gap > 1.7 * pitch) or (n and lines[n - 1]["small"]))
    return out


# ---- the book ---------------------------------------------------------------------------------------------------------
def shown(word):
    return word["t"] + (" [?]" if doubtful(word) else "")


def counts(pages):
    """How often each word, with and without a hyphen, is printed within a line: it settles line-end hyphens."""
    out = collections.Counter()
    for _, _, groups in pages:
        for _, lines in groups:
            for ln in lines:
                for w in ln["words"]:
                    out[re.sub(r"^\W+|\W+$", "", w["t"]).lower()] += 1
    return out


def joined(lines, vocabulary):
    """The lines of a paragraph as one string; a word broken at a line's end is put together again."""
    words = []
    for ln in lines:
        new = [shown(w) for w in ln["words"]]
        if words and len(words[-1]) > 1 and words[-1][-1] == "-" and words[-1][-2].isalpha() and new:
            a, c = re.sub(r"^\W+", "", words[-1][:-1]), re.sub(r"\W+$", "", new[0])
            hyphen, plain = vocabulary[f"{a}-{c}".lower()], vocabulary[f"{a}{c}".lower()]
            keep = hyphen > plain or (c[:1].isupper() and not c.isupper())
            words[-1] = (words[-1] if keep else words[-1][:-1]) + new.pop(0)
        words += new
    return " ".join(words)


def page_number(n, b):
    """The number printed on image n, or 0 where the book gives it none. "plates" names the images of
    leaves bound in outside the page numbering, so every number after them sits that much further along."""
    plates = b.get("plates", ())
    return 0 if n in plates else n - b["page_offset"] - sum(p < n for p in plates)


def label(leaf, groups, b):
    printed = page_number(leaf["leaf"], b)
    return f"Image of page {printed}" if printed > 0 else "Image of this page"


def link(leaf, groups, b):
    """[what the link says, its address]: the very image the text was read from, at a size a phone can load."""
    return [label(leaf, groups, b), leaf["image"].replace("/full/max/", "/full/1000,/")]


def convert(b):
    """The book as pages: [{"title", "words", "blocks"}]. A paragraph is kept whole across the printed pages it is on."""
    data = raw(b)
    pages = []
    pitch, width = measures(data["leaves"])
    for leaf in data["leaves"]:
        groups = [] if leaf["leaf"] in b.get("skip", ()) else layout(leaf, b, pitch, width)
        if groups:
            pages.append((leaf, label(leaf, groups, b), groups))
    vocabulary = counts(pages)
    chapters = [{"title": b.get("front_title", "Title page and preface"), "words": [], "blocks": []}]
    open_para = None  # [segments]: the last paragraph, which the next page may carry on
    notes_waiting = []

    def close():
        nonlocal open_para
        open_para = None
        chapters[-1]["blocks"] += notes_waiting
        notes_waiting.clear()

    starts = {int(n): title for n, title in b.get("chapters", {}).items()}  # chapters by the page image they begin on
    # a chapter that begins part way down a page: {page image: the heading it begins at}
    within = {int(n): heading for n, heading in b.get("chapter_at", {}).items()}
    for leaf, _, groups in pages:
        inside = within.get(leaf["leaf"])
        later = starts.pop(leaf["leaf"], None) if inside else None
        begun = [n for n in starts if n <= leaf["leaf"]]
        if begun:
            close()
            for n in sorted(begun):
                chapters.append({"title": starts.pop(n), "words": [], "blocks": []})
        if leaf["leaf"] in b.get("image_only", ()):  # the printed table of contents: the site has its own list of chapters
            close()
            chapters[-1]["blocks"].append(["sp", [link(leaf, groups, b)]])
            continue
        mark = link(leaf, groups, b)
        marked = False
        waiting = [(top, text) for top, _, _, text in b.get("sidenotes", {}).get(str(leaf["leaf"]), [])]
        for n, (kind, lines) in enumerate(groups):
            text = joined(lines, vocabulary)
            first = lines[0]
            beside = []
            while waiting and (waiting[0][0] < lines[-1]["y"] or n == len(groups) - 1):
                beside.append(["h", waiting.pop(0)[1]])
            if beside and kind == "p" and open_para and chapters[-1]["blocks"]:  # may carry on an earlier paragraph
                at = next((i for i in reversed(range(len(chapters[-1]["blocks"])))
                           if chapters[-1]["blocks"][i][1] is open_para), None)
                if at is not None and (not marked and first["indent"] <= 0.025 * (first["right"] - first["x"])):
                    chapters[-1]["blocks"][at:at] = beside
                    beside = []
            if beside:
                if kind == "p" and not (open_para and not marked and first["indent"] <= 0.025 * (first["right"] - first["x"])):
                    close()
                chapters[-1]["blocks"] += beside
            if kind == "head" and later and text.startswith(inside):
                close()
                chapters.append({"title": later, "words": [], "blocks": []})
                later = None
            if kind == "head" and re.match(r"CHAPTER\b", text) and "chapters" not in b:
                close()
                chapters.append({"title": "", "words": [], "blocks": []})
            if kind == "p":
                carries = (open_para and not marked and first["indent"] <= 0.025 * (first["right"] - first["x"])
                           and not any(k in ("p", "head") for k, _ in groups[:n]))
                if carries:
                    tail = open_para[-1]
                    head = tail.rsplit(" ", 1)[-1]
                    if len(head) > 1 and head[-1] == "-" and head[-2].isalpha():  # a word broken across two pages
                        rest, _, after = text.partition(" ")
                        a, c = re.sub(r"^\W+", "", head[:-1]), re.sub(r"\W+$", "", rest)
                        keep = vocabulary[f"{a}-{c}".lower()] > vocabulary[f"{a}{c}".lower()] or c[:1].isupper()
                        open_para[-1] = (tail if keep else tail[:-1]) + rest
                        open_para += [mark, " " + after if after else ""]
                    else:
                        open_para += [" ", mark, " " + text]
                    marked = True
                    continue
                close()
                open_para = [mark, " " + text] if not marked else [text]
                marked = True
                chapters[-1]["blocks"].append(["sp", open_para])
                continue
            here = []
            if not marked:
                here = [["sp", [mark]]]
                marked = True
            if kind == "note":
                (notes_waiting if open_para else chapters[-1]["blocks"]).extend([*here, ["p", text]])
                continue
            close()
            chapters[-1]["blocks"] += here
            if kind == "head":
                chapters[-1]["blocks"].append(["h", text])
                if "chapters" not in b and (re.match(r"CHAPTER\b", text) or not chapters[-1]["title"]):
                    chapters[-1]["title"] = text
            elif leaf["leaf"] in b.get("as_printed", ()) or sum(ln["short"] for ln in lines) > len(lines) / 3 or (
                    len(lines) > 2 and sum(not ln["text"][0].islower() for ln in lines) >= 0.85 * len(lines)):  # verse
                chapters[-1]["blocks"].append(["pre", "\n".join(joined([ln], vocabulary) for ln in lines)])
            else:  # a long quotation in smaller type
                chapters[-1]["blocks"].append(["q", text])
    close()
    chapters = [c for c in chapters if c["blocks"]]
    for c in chapters:
        c["title"] = b.get("titles", {}).get(c["title"], c["title"])[:140]
    return chapters


def guide_of(b, pages):
    part, size, out = 0, 0, []
    for n, p in enumerate(pages):
        length = len(json.dumps(p["blocks"], ensure_ascii=False))
        if size and size + length > PART_SIZE:
            part, size = part + 1, 0
        size += length
        out.append({"id": f"{n:03d}", "title": p["title"], "group": "Contents", "part": f"p{part:02d}", "blocks": p["blocks"]})
    return {"notice": b["notice"], "pages": out}


def meta(b, order):
    return {"id": f"scan-{b['id']}", "type": "guide", "lang": "en", "file": "guide.json", "book": True,
            "name": f"{b['title']} ({b['year']})", "short": b["short"], "order": order, "year": b["year"],
            "category": b["category"], "license": "Public domain", "description": f"{b['author']}, {b['title']}.",
            "attribution": f"{b['author']}. Read by software from page images at the Internet Archive.",
            "source_url": f"https://archive.org/details/{b['archive_id']}", "caveat": b["warning"]}


def build():
    for order, b in enumerate(books(), 900):
        pages = convert(b)
        extras.write("guide", f"scan-{b['id']}", {"meta.json": meta(b, order), "guide.json": guide_of(b, pages)})
        print(f"  scan-{b['id']}: {len(pages)} chapters")


def review(book_id):
    """Every word the two readings disagree on, for whoever proofreads the book."""
    b = next(x for x in books() if x["id"] == book_id)
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(["page", "marked", "confidence", "shown", "second reading", "line", "image"])
    for leaf in raw(b)["leaves"]:
        for words in readings(leaf):
            for w in words:
                if "other" in w:
                    out.writerow([page_number(leaf["leaf"], b), "[?]" if doubtful(w) else "", w["conf"], w["t"], w["other"],
                                  " ".join(x["t"] for x in words), leaf["image"]])


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "review" and len(sys.argv) > 2:
        review(sys.argv[2])
    else:
        {"fetch": fetch, "import": build}.get(command, lambda: sys.exit(__doc__))()
