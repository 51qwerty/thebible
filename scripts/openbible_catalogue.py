#!/usr/bin/env python3
"""open.bible catalogue: fetch the listing and every entry's Markdown page, then build docs/open-bible-catalogue.tsv.

    python3 scripts/openbible_catalogue.py fetch    # resumable; one request per DELAY seconds
    python3 scripts/openbible_catalogue.py build    # offline: raw pages -> docs/open-bible-catalogue.tsv + counts

Only open.bible is contacted (owner-approved host), with a generic user agent. open.bible's robots.txt disallows
/admin/, /api/ and /next/, and invites agents to read /llms.txt, /bibles.md and /bibles/<slug>.md, which is all
this reads. Any HTTP status other than 200 stops the run; nothing is retried around a block. No Bible text is downloaded.
Raw pages are kept unchanged in sources/open-bible-catalogue/ with their SHA-256 in MANIFEST.tsv.
"""
import hashlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "open-bible-catalogue"
BASE = "https://open.bible"
UA = "bible-study-catalogue-script"
DELAY = 2.5
LIST_LINE = re.compile(r"^- \[(.*?)\]\((https://open\.bible/bibles/\S+?\.md)\): (.*)$", re.M)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status != 200:
            raise RuntimeError(f"{url}: HTTP {r.status}")
        return r.read()


def slug_of(url):
    return urllib.parse.unquote(url.rsplit("/", 1)[1][:-3])


def entries(listing_text):
    """Unique (slug, url, label, summary) in listing order; the listing repeats entries under language headings."""
    head = listing_text.split("## All translations", 1)[1].split("\n## ", 1)[0]
    seen, out = set(), []
    for label, url, summary in LIST_LINE.findall(head):
        if url not in seen:
            seen.add(url)
            out.append((slug_of(url), url, label, summary))
    return out


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    listing = RAW / "_bibles.md"
    if not listing.exists():
        listing.write_bytes(get(f"{BASE}/bibles.md"))
        time.sleep(DELAY)
    items = entries(listing.read_text(encoding="utf-8"))
    todo = [e for e in items if not (RAW / "pages" / (e[0] + ".md")).exists()]
    print(f"{len(items)} entries, {len(todo)} to fetch")
    (RAW / "pages").mkdir(exist_ok=True)
    for n, (slug, url, _, _) in enumerate(todo, 1):
        try:
            data = get(urllib.parse.quote(url, safe=":/%"))
        except (urllib.error.HTTPError, RuntimeError) as e:
            print(f"STOP at {slug}: {e}")
            return 1
        (RAW / "pages" / (slug + ".md")).write_bytes(data)
        if n % 50 == 0:
            print(n, "fetched", flush=True)
        time.sleep(DELAY)
    return 0


def manifest():
    lines = []
    for p in sorted([RAW / "_bibles.md", *sorted((RAW / "pages").glob("*.md"))]):
        lines.append(f"{p.relative_to(RAW)}\t{hashlib.sha256(p.read_bytes()).hexdigest()}\t{p.stat().st_size}")
    (RAW / "MANIFEST.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(len(lines), "files in manifest")


AI_WORDS = re.compile(r"machine|\bAI\b|artificial|automat|auto-?generated|generated|google translate|chatgpt|\bgpt|\bllm\b|neural|software", re.I)
FIELD = re.compile(r"^- \*\*(.+?):\*\* (.*)$", re.M)
# The pages carry no method statement, only a one-line description. These need the publisher's own page or the
# source file's copyright text read before import (OB-01 task text; docs/OPEN_BIBLE.md "AI and machine translation").
READ_FIRST = {"gods-boek", "plain-indonesian-translation-project", "免费的易读圣经-free-easy-to-read-bible",
              "ndwewe-bible-version", "southern-arabic"}
TSV_HEAD = ["slug", "language", "title", "scope", "content", "text_formats", "license", "rights_holder", "published",
            "updated", "status", "wave", "ai_note", "note"]


def parse_page(text):
    """Fields of one entry page. License is every item under '## Licenses', joined by ' + '."""
    f = dict(FIELD.findall(text))
    h1 = re.match(r"# (.*)", text).group(1)
    quote = re.search(r"^> (.*)$", text, re.M)
    lic = text.split("## Licenses", 1)[1].split("\n## ", 1)[0]
    lics = [re.sub(r"^\[(.*?)\]\(.*\)$", r"\1", l[2:].strip()) for l in lic.splitlines() if l.startswith("- ")]
    return {"h1": h1, "desc": quote.group(1) if quote else "", "license": " + ".join(lics) or "none listed",
            "rights_holder": f.get("Rights holder", ""), "scope": f.get("Scope", ""), "language": f.get("Language", ""),
            "content": f.get("Content types", "") or "none listed", "text_formats": f.get("Text formats", ""),
            "published": f.get("Publication date", "")[:20].replace("  ", " "), "updated": f.get("Last update", "")[:10],
            "country": f.get("Country", "")}


def norm(s):
    return re.sub(r"\W+", " ", s.casefold()).strip()


def old_rows():
    """Previous catalogue (2025 snapshot) by normalised 'language title'; used only to carry status, wave and note."""
    path = ROOT / "docs" / "open-bible-catalogue-2025.tsv"
    out = {}
    if not path.exists():
        return out
    rows = [l.split("\t") for l in path.read_text(encoding="utf-8").splitlines()]
    head = rows[0]
    for r in rows[1:]:
        d = dict(zip(head, r + [""] * len(head)))
        out.setdefault((norm(d["language"] + " " + d["title"]), "audio" if d["status"] == "audio" else "text"), []).append(d)
    return out


def kind(page):
    return "audio" if "text" not in page["content"] and page["content"] != "none listed" else "text"


def proposed(page):
    lic = page["license"]
    if page["content"] == "none listed":
        return "no download"
    if "text" not in page["content"]:
        return "audio" if "audio" in page["content"] else "video"
    if " + " in lic:
        return "mixed"
    if re.search(r"NC|ND", lic):
        return "excluded"
    if lic == "CC-BY-SA" or lic == "CC-BY":
        return "to add"
    return "review"


def counts(rows):
    from collections import Counter
    c = Counter()
    for r in rows:
        t, a, v = ("text" in r[4]), ("audio" in r[4]), ("video" in r[4])
        c["with a text download"] += t
        c["with an audio download"] += a
        c["with a video download"] += v
        c["text only"] += t and not (a or v)
        c["no downloads listed"] += r[4] == "none listed"
        c["no rights holder"] += not r[7]
    print(dict(c))
    print("status:", dict(Counter(r[10] for r in rows)))
    print("wave:", dict(Counter(r[10] + " w" + r[11] for r in rows if r[10] == "to add")))
    print("license:", dict(Counter(r[6] for r in rows).most_common()))


def build():
    items = entries((RAW / "_bibles.md").read_text(encoding="utf-8"))
    old = old_rows()
    by_title = {}
    for (k, kd), lst in old.items():
        for o in lst:
            by_title.setdefault((norm(o["title"]), kd), []).append(o)
    rows, used = [], set()

    def take(index, key):
        for o in index.get(key, []):
            if id(o) not in used:
                used.add(id(o))
                return o
    for slug, url, label, summary in items:
        pg = parse_page((RAW / "pages" / (slug + ".md")).read_text(encoding="utf-8"))
        kd = kind(pg)
        title = pg["h1"].split(": ", 1)[-1]
        o = (take(old, (norm(label), kd)) or take(old, (norm(pg["language"] + " " + title), kd))
             or take(by_title, (norm(title), kd)))
        now = proposed(pg)
        if o:
            status, wave, note = o["status"], o["wave"], o["note"]
            if now == "mixed" and status in ("excluded", "to add", "duplicate"):
                note = f"2025 status was {status}; two license labels on the live page, so OB-05 decides. " + note
                status = now
            elif status == "to add" and now != "to add":
                note = f"2025 status was to add; the live page now gives {now} (license {pg['license']}, content {pg['content']}). " + note
                status = now
        else:
            status, wave, note = now, "", "new since the 2025 snapshot; status is by the license and download rule only; wave not assigned"
        hits = sorted({m.group(0).lower() for m in AI_WORDS.finditer(" ".join([pg["h1"], pg["desc"], summary]))})
        if hits:
            ai = "FLAG: " + ", ".join(hits)
        elif slug in READ_FIRST or all(w in pg["h1"] for w in ("Malayalam", "IRV", "2025")):
            ai = "unverified: page has no method statement; read the publisher page and the file's copyright text before import"
        else:
            ai = "none stated on the open.bible page (one-line description only)"
        rows.append([slug, pg["language"], pg["h1"], pg["scope"], pg["content"], pg["text_formats"], pg["license"],
                     pg["rights_holder"], pg["published"], pg["updated"], status, wave, ai, note])
    gone = [o for lst in old.values() for o in lst if id(o) not in used]
    clean = lambda v: re.sub(r"[\t\r\n]+", " ", v).strip()
    out = ["\t".join(TSV_HEAD)] + ["\t".join(clean(v) for v in r) for r in rows]
    (ROOT / "docs" / "open-bible-catalogue.tsv").write_text("\n".join(out) + "\n", encoding="utf-8")
    counts(rows)
    print(len(rows), "rows;", len(gone), "rows of the 2025 snapshot not matched:")
    for o in gone:
        print("  ", o["status"], o["wave"], o["language"], "|", o["title"])


def check(tsv_path=None):
    """Offline checks of the built table against the raw pages; returns a list of faults."""
    import csv
    path = tsv_path or ROOT / "docs" / "open-bible-catalogue.tsv"
    rows = list(csv.DictReader(path.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    listing = (RAW / "_bibles.md").read_text(encoding="utf-8")
    faults = []
    uniq = {e[1] for e in entries(listing)}
    if len(rows) != len(uniq):
        faults.append(f"{len(rows)} rows but {len(uniq)} unique entry pages")
    for r in rows:
        for col in ("rights_holder", "license", "ai_note", "status"):
            if not r[col].strip():
                faults.append(f"{r['slug']}: empty {col}")
        if r["status"] == "to add" and "text" not in r["content"]:
            faults.append(f"{r['slug']}: to add but no text download")
        if r["status"] == "to add" and r["license"] not in ("CC-BY", "CC-BY-SA"):
            faults.append(f"{r['slug']}: to add with license {r['license']}")
        raw = (RAW / "pages" / (r["slug"] + ".md")).read_bytes()
        if r["slug"] in ("", ) or not raw:
            faults.append(f"{r['slug']}: missing raw page")
    for line in (RAW / "MANIFEST.tsv").read_text(encoding="utf-8").splitlines():
        name, digest, size = line.split("\t")
        if hashlib.sha256((RAW / name).read_bytes()).hexdigest() != digest:
            faults.append(f"{name}: SHA-256 differs from MANIFEST.tsv")
    return faults


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        sys.exit(fetch())
    elif cmd == "check":
        f = check()
        print("\n".join(f) or "ok")
        sys.exit(1 if f else 0)
    elif cmd == "build":
        build()
    elif cmd == "manifest":
        manifest()
    else:
        print(__doc__)
        sys.exit(2)
