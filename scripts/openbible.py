#!/usr/bin/env python3
"""Add open.bible Bibles (OB-06, OB-07): download each wave's USX zip as published and write its registry entry.

    python3 scripts/openbible.py add 1      # wave 1 of docs/open-bible-catalogue.tsv -> config/sources.d/OB-06.json
    python3 scripts/openbible.py add 2      # wave 2 -> config/sources.d/OB-07.json
    python3 scripts/sources.py import <ids> # then convert, as for any text (no network)

The zip is kept unchanged in sources/open.bible/<id>/ and pinned by its SHA-256. A text is registered only when the
metadata inside its own zip names CC BY 4.0 or CC BY-SA 4.0 and no NC or ND licence. Standard library only.
"""
import csv
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "docs" / "open-bible-catalogue.tsv"
PAGES = ROOT / "sources" / "open-bible-catalogue" / "pages"
RAW = ROOT / "sources" / "open.bible"
CACHE = ROOT / ".cache" / "open.bible"
UA = "bible-study-catalogue-script"
DELAY = 2.5
TASK = {"1": "OB-06", "2": "OB-07"}
# Whether people or software translated these is not stated anywhere read (docs/OPEN_BIBLE.md): not imported.
UNCONFIRMED = {"gods-boek", "plain-indonesian-translation-project", "免费的易读圣经-free-easy-to-read-bible",
               "ndwewe-bible-version", "southern-arabic", "ഇനതയൻ-റവസഡ-വർഷൻ-irv-മലയള"}
# The same text as one already loaded (scripts/verify/duplicates.py, 99.8% or more of verses equal): not loaded twice.
DUPLICATES = {
    "ইনডয়ন-রভইজড-ভরসন-irv-বঙগল": "irv-bn",
    "ਇਡਅਨ-ਰਵਇਜ਼ਡ-ਵਰਜ਼ਨ-irv-ਪਜਬ": "irv-pa",
    "biblica-open-new-arabic-version-2012": "arbnav", 
    "ઇનડયન-રવઇઝડ-વરઝન-ગજરત-2019": "irv-gu", "ಇಡಯನ-ರವಜಡ-ವರಸನ-irv-ಕನನಡ-2019": "irv-kn", "इडयन-रवइजड-वरजन-irv-मरठ": "irv-mr",
     "இணடயன-ரவஸட-வரஸன-irv-தமழ": "irv-ta", "ఇడయన-రవజడ-వరషన-irv-తలగ-2019": "irv-te",
    "इडयन-रवइजड-वरजन-irv-उरद-2019": "irv-ur",
}
# Verse numbering that differs from the KJV's (read from the verse counts; build.py converts it).
VERSIFICATION = {"ob-isl-olo": "org", "ob-lin-olcb": "org", "ob-ukr-onpu": "vul"}
# ISO 639-3 (the metadata's) -> the code the site groups by
LANG = dict(p.split(":") for p in (
    "arb:ar asm:as ben:bn nya:ny cmn:zh hrv:hr ces:cs nld:nl eng:en ekk:et est:et ewe:ee fin:fi lug:lg guj:gu hat:ht hau:ha "
    "heb:he hin:hi hun:hu isl:is ibo:ig ind:id kan:kn kik:ki lin:ln lit:lt mal:ml mar:mr nde:nd npi:ne nep:ne nob:nb ory:or "
    "ori:or gaz:om orm:om pan:pa pes:fa fas:fa pol:pl srp:sr sna:sn slk:sk spa:es swh:sw swa:sw tam:ta tel:te tsn:tn twi:tw "
    "ukr:uk urd:ur vie:vi yor:yo kin:rw por:pt fra:fr").split())


def catalogue(wave):
    with open(CATALOGUE, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["status"] == "to add" and r["wave"] == wave]


def usx_link(slug):
    """(file name, address) of the USX zip the entry's page lists."""
    text = (PAGES / f"{slug}.md").read_text(encoding="utf-8")
    found = re.findall(r"^- \[([^\]]+?\.zip) \(USX, TEXT\)\]\((https://api\.open\.bible/artifactContent/[\w-]+)\)", text, re.M)
    return found[0] if found else None


def download(slug, url):
    path = CACHE / (hashlib.sha1(slug.encode()).hexdigest() + ".zip")
    if not path.exists():
        time.sleep(DELAY)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = r.read()
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path


def licence(text):
    """("CC BY-SA 4.0", url) from the licence addresses and wording of a metadata file, or None."""
    if re.search(r"by-nc|by-nd|by-sa-nc|noncommercial|non-commercial|noderiv", text, re.I):
        return None
    if re.search(r"licenses/by-sa/4|\(CC BY-SA\)|Attribution[- ]Share-?Alike( license)? 4|Creative Commons Version 4 BY-SA", text, re.I):
        return "CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"
    if re.search(r"licenses/by/4|\(CC BY\)|Attribution 4\.0", text, re.I):
        return "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"
    return None


def clean(text):
    """One line, without the direction marks publishers put around it."""
    return " ".join(re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text).split())


def read_metadata(path):
    with zipfile.ZipFile(path) as z:
        raw = z.read("metadata.xml").decode("utf-8-sig")
        usx = [n for n in z.namelist() if n.lower().endswith(".usx")]
    root = ET.fromstring(raw.encode("utf-8"))
    get = lambda p: clean(root.findtext(p) or "")  # noqa: E731
    statement = root.find("copyright/fullStatement")
    lines = [clean("".join(p.itertext())) for p in statement.iter() if p.tag.endswith("p")] if statement is not None else []
    return {"raw": raw, "books": len(usx), "name": get("identification/name"), "abbr": get("identification/abbreviation"),
            "iso": get("language/iso"), "script": get("language/scriptCode"), "scope": get("identification/scope"),
            "date": get("identification/dateCompleted"), "holder": get("agencies/rightsHolder/name"), "lines": lines}


def entry(row, meta, ident, name, url, digest, terms):
    lang = LANG.get(meta["iso"], meta["iso"])
    notice = next((x for x in meta["lines"] if "©" in x and re.search("[A-Za-z]{3}", x)), "")
    if not notice:
        notice = next((x for x in meta["lines"] if "©" in x), f"© {meta['holder']}")
    trademark = next((x for x in meta["lines"] if "trademark registered" in x), "")
    year = re.match(r"\d{4}", meta["date"])
    page = "https://open.bible/bibles/" + urllib.request.quote(row["slug"])
    attribution = " ".join(x for x in (
        f"{meta['name']}. {notice.rstrip('.')}. {terms[0]} ({terms[1]}).", trademark,
        f"Obtained through open.bible. The original is free at {'www.biblica.com and ' if 'Biblica' in meta['holder'] else ''}open.bible.",
        "Converted to this site's format; headings, footnotes and cross-references are not part of the verse text.") if x)
    item = {"id": ident, "repo": f"open.bible/{ident}", "path": name, "format": "usx", "name": meta["name"],
            "short": meta["abbr"] or ident.upper(), "lang": lang, "year": int(year[0]) if year else None,
            "license": terms[0], "license_url": terms[1], "share_alike": terms[0].startswith("CC BY-SA"),
            "attribution": attribution, "description": f"{meta['name']}, from {meta['holder']}.", "type": "bible",
            "enabled": True, "via": "open.bible", "via_url": page, "sha256": digest,
            "note": f"open.bible lists {row['license']}; the zip's metadata.xml names {terms[0]} (read at import)."}
    if meta["script"] and (lang in ("zh", "sr", "om") or meta["script"] not in ("Latn", "")):
        item["script"] = meta["script"]
    repo = {"url": url, "download": name, "extract": ["metadata.xml"], "ref": digest,
            "license_note": f"One file from open.bible, pinned by its SHA-256 as downloaded (ref). {notice} {terms[0]}."}
    return {k: v for k, v in item.items() if v is not None}, repo


def add(wave):
    rows, items, repos, skipped, taken = catalogue(wave), [], {}, [], set()
    for row in rows:
        slug = row["slug"]
        link = usx_link(slug)
        if slug in DUPLICATES:
            skipped.append((slug, f"the same text as {DUPLICATES[slug]}"))
            continue
        if slug in UNCONFIRMED or not link:
            skipped.append((slug, "translation method not stated" if slug in UNCONFIRMED else "no USX download"))
            continue
        name, url = link
        try:
            path = download(slug, url)
            meta = read_metadata(path)
        except Exception as e:  # reported, and the rest still run
            skipped.append((slug, f"not read: {e}"))
            continue
        terms = licence(meta["raw"])
        if not terms:
            skipped.append((slug, "no CC BY or CC BY-SA statement in the file"))
            continue
        ident = base = "ob-" + re.sub(r"[^a-z0-9]+", "-", f"{meta['iso']}-{meta['abbr']}".lower()).strip("-")
        n = 2
        while ident in taken:
            ident, n = f"{base}-{n}", n + 1
        taken.add(ident)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        item, repo = entry(row, meta, ident, name, url, digest, terms)
        folder = RAW / ident
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        (folder / name).write_bytes(data)
        with zipfile.ZipFile(path) as z:
            (folder / "metadata.xml").write_bytes(z.read("metadata.xml"))
        (folder / "COMMIT").write_text(digest + "\n", encoding="utf-8")
        if ident in VERSIFICATION:
            item["versification"] = VERSIFICATION[ident]
        items.append(item)
        repos[item["repo"]] = repo
        print(f"  {ident}: {meta['name']} ({meta['books']} books, {len(data) / 1e6:.1f} MB)", flush=True)
    out = ROOT / "config" / "sources.d" / f"{TASK[wave]}.json"
    out.write_text(json.dumps({"repos": repos, "items": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(items)} registered, {len(skipped)} skipped")
    for slug, why in skipped:
        print(f"  skipped {slug}: {why}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "add" or sys.argv[2] not in TASK:
        sys.exit(__doc__)
    add(sys.argv[2])
