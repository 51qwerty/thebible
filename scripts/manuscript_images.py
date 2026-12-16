#!/usr/bin/env python3
"""A private reference copy of the manuscript images the site shows. Not for hosting or publishing.

    python3 scripts/manuscript_images.py --dry-run          # what would be fetched; no network, nothing written
    python3 scripts/manuscript_images.py                    # fetch what is missing into manuscript-images/
    python3 scripts/manuscript_images.py --only nash-papyrus --limit 5 --dest /some/folder

Reads content/manuscript/, so new items are picked up. A run can be stopped and started again: files already there
are checked against their recorded SHA-256. Only hosts in HOSTS with an open licence are downloaded from; an item
that is held back can be allowed with --accept-terms ID after reading its holder's terms. Each host gets one request
at a time, at most one a second (slower where its robots.txt asks). A 403 or 429 stops that host for the run.
Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "manuscript"
DEST = ROOT / "manuscript-images"
USER_AGENT = "static-bible-backup/1.0"

# Hosts whose terms have been looked at (2026-12-16). "delay" is seconds between requests; "held" stops the download.
HOSTS = {
    "iiif.bodleian.ox.ac.uk": {
        "holder": "Bodleian Libraries, University of Oxford", "terms_url": "https://digital.bodleian.ox.ac.uk/terms/",
        "delay": 1.0},
    "viewer.cbl.ie": {
        "holder": "Chester Beatty Library, Dublin", "terms_url": "https://chesterbeatty.ie/about/copyright-2/",
        "delay": 10.0},  # Crawl-delay: 10 in https://viewer.cbl.ie/robots.txt
    "iiif.archive.org": {
        "holder": "Internet Archive (scan)", "terms_url": "https://archive.org/about/terms",
        "delay": 1.0},
    "images.lib.cam.ac.uk": {
        "holder": "Cambridge University Library", "terms_url": "https://cudl.lib.cam.ac.uk/terms/",
        "delay": 1.0,
        "held": "the site terms page could not be read (HTTP 403), and the CC BY-NC grant names images \"made available "
                "for download\" while these come from the zoom server"},
}
OPEN_LICENCE = re.compile(r"(?i)^\s*(public domain|cc0|cc[ -]by)")


class Refused(Exception):
    """The host answered 403 or 429."""


class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            raise urllib.error.URLError(f"redirected to another host: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    opener = urllib.request.build_opener(_SameHost)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=180) as r:
        return r.read()


def is_image(data):
    if data.startswith(b"\xff\xd8\xff"):
        return b"\xff\xd9" in data[-4096:]  # a JPEG cut short has no end marker
    return data.startswith((b"\x89PNG\r\n\x1a\n", b"II*\x00", b"MM\x00*"))


# ---- file names, from the imported data only ---------------------------------------------------------------------
def _safe(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")


def reference_part(refs):
    """['Gen.8', 'Gen.9'] -> 'Gen-8-9'; ['Exod.20', 'Deut.5', 'Deut.6'] -> 'Exod-20_Deut-5-6'."""
    books = {}
    for r in refs:
        book, _, chapter = str(r).partition(".")
        books.setdefault(_safe(book), []).append(_safe(chapter))
    parts = ["-".join(filter(None, [b] + ([c[0]] if c[0] == c[-1] else [c[0], c[-1]]))) for b, c in books.items()]
    if len(parts) > 3:
        parts = [parts[0], "to", parts[-1]]
    return "_".join(parts)


def locator(entry, index):
    """Folio, leaf side or scan page, as the label or the holder's page address gives it. Never a guessed reference."""
    label, page = entry.get("label", ""), entry.get("page", "")
    if m := re.match(r"(?i)\s*(?:folio|fol\.)\s*(\d+)\s*([rv]\b)?", label):
        return f"fol-{int(m.group(1)):03d}{(m.group(2) or '').lower()}"
    if m := re.match(r"\s*(BP [^,:]+), side (\d+)", label):
        return f"{_safe(m.group(1))}_side-{int(m.group(2)):02d}"
    if m := re.search(r"/page/n(\d+)", page):
        return f"scan-n{int(m.group(1)):04d}"
    if m := re.search(r"/(\d+)/?$", page):
        return f"page-{int(m.group(1)):03d}"
    return f"image-{index:04d}"


def is_estimated(entry):
    """Captions that say "about" are estimates (Kennicott)."""
    return bool(re.search(r"(?:^|:\s*)about ", entry.get("label", ""))) or bool(entry.get("estimated"))


def extension(url):
    m = re.search(r"\.(jpe?g|png|tiff?)$", urllib.parse.urlsplit(url).path, re.I)
    return "." + m.group(1).lower() if m else ".jpg"


def file_names(item_id, images):
    """{url: file name}, one per distinct URL."""
    names, used = {}, set()
    for i, e in enumerate(images, 1):
        url = e["url"]
        if url in names:
            continue
        kind = m.group(1).lower() if (m := re.match(r"(Colour|Infrared)\b", e.get("label", ""))) else ""
        stem = "_".join(filter(None, [item_id, locator(e, i), kind, "estimated" if is_estimated(e) else "",
                                      reference_part(e.get("ref", []))]))[:180]
        name, n = stem + extension(url), 1
        while name.lower() in used:
            n += 1
            name = f"{stem}_{n}{extension(url)}"
        used.add(name.lower())
        names[url] = name
    return names


# ---- what there is to do -----------------------------------------------------------------------------------------
def _read(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path, data):
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    os.replace(part, path)


def _write_json(path, obj):
    _write(path, (json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode())


def skip_reason(meta, url, accepted):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https":
        return "not an https address"
    if meta["id"] in accepted:
        return None
    if not OPEN_LICENCE.match(meta.get("license", "")):
        return f"licence does not clearly permit a copy: {meta.get('license') or 'none given'}"
    host = HOSTS.get(parts.netloc)
    if host is None:
        return f"terms of {parts.netloc} have not been reviewed"
    return host.get("held")


def load_items(content, accepted=()):
    items = []
    for d in sorted(p for p in content.iterdir() if p.is_dir()):
        meta = _read(d / "meta.json")
        if meta is None:
            sys.exit(f"{d}/meta.json: missing or not JSON")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-]*", meta.get("id", "")):
            sys.exit(f"{d}/meta.json: unusable id {meta.get('id')!r}")
        images = _read(d / "images.json") if (d / "images.json").exists() else []
        if images is None:
            sys.exit(f"{d}/images.json: not JSON")
        images = [e for e in images if e.get("url")]
        allowed, skipped = [], {}
        for e in images:
            why = skip_reason(meta, e["url"], accepted)
            if why:
                skipped.setdefault(why, set()).add(e["url"])
            else:
                allowed.append(e)
        items.append({"id": meta["id"], "meta": meta, "images": images, "names": file_names(meta["id"], images),
                      "allowed": allowed, "skipped": {k: len(v) for k, v in skipped.items()}})
    return items


class Manuscript:
    """One folder and its metadata.json."""

    def __init__(self, dest, item):
        self.item, self.dir = item, dest / item["id"]
        old = _read(self.dir / "metadata.json", {})
        self.records = {f["url"]: f for f in old.get("files", [])}
        self.lock = threading.Lock()

    def describe(self, entry):
        out = {"url": entry["url"], "references": entry.get("ref", []), "label": entry.get("label", ""),
               "estimated": is_estimated(entry), "page_url": entry.get("page", "")}
        if entry.get("near"):
            out["may_also_show"] = entry["near"]
        return out

    def verified(self, entry):
        """True if the file is there with its recorded SHA-256. Follows a changed name without fetching again."""
        record = self.records.get(entry["url"])
        if not record or Path(record["file"]).name != record["file"]:
            return False
        path = self.dir / record["file"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            return False
        name = self.item["names"][entry["url"]]
        if name != record["file"] and not (self.dir / name).exists():
            os.replace(path, self.dir / name)
            record["file"] = name
        record.update(self.describe(entry))
        return True

    def add(self, entry, data):
        name = self.item["names"][entry["url"]]
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            _write(self.dir / name, data)
            self.records[entry["url"]] = {
                "file": name, **self.describe(entry), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            self.save()

    def save(self):
        meta = self.item["meta"]
        hosts = sorted({urllib.parse.urlsplit(u).netloc for u in self.records})
        self.dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.dir / "metadata.json", {
            "id": meta["id"], "name": meta.get("name", ""),
            "holder": "; ".join(HOSTS.get(h, {}).get("holder", h) for h in hosts),
            "licence": meta.get("license", ""), "licence_url": meta.get("license_url", ""),
            "terms_urls": [HOSTS[h]["terms_url"] for h in hosts if h in HOSTS],
            "attribution": meta.get("attribution", ""), "source_url": meta.get("source_url", ""),
            "warning": "Private reference copy. Not for hosting or publishing.",
            "files": sorted(self.records.values(), key=lambda f: f["file"])})


def write_index(dest, items):
    out = []
    for item in items:
        records = _read(dest / item["id"] / "metadata.json", {}).get("files", [])
        entry = {"id": item["id"], "name": item["meta"].get("name", ""), "licence": item["meta"].get("license", ""),
                 "images_imported": len(item["names"]), "files": len(records), "bytes": sum(f["bytes"] for f in records)}
        if records:
            entry["metadata"] = f"{item['id']}/metadata.json"
        if item["skipped"]:
            entry["not_downloaded"] = [{"reason": k, "images": v} for k, v in item["skipped"].items()]
        if not item["names"]:
            entry["links_only"] = [x.get("url") for x in item["meta"].get("links", [])]
        out.append(entry)
    dest.mkdir(parents=True, exist_ok=True)
    _write_json(dest / "index.json", {"warning": "Private reference copy. Not for hosting or publishing.",
                                      "manuscripts": out})


# ---- downloading -------------------------------------------------------------------------------------------------
class Budget:
    def __init__(self, limit):
        self.left, self.lock = limit, threading.Lock()

    def take(self):
        with self.lock:
            if self.left is None:
                return True
            self.left -= 1
            return self.left >= 0


def run_host(host, jobs, budget, get, sleep, clock, log):
    """All the jobs of one host, one at a time. Returns (fetched, failed, why it stopped or None)."""
    delay = HOSTS.get(host, {}).get("delay", 1.0)
    last, fetched, failed, in_a_row = None, 0, 0, 0
    for manuscript, entry in jobs:
        if not budget.take():
            break
        data, problem = None, ""
        for attempt in range(3):
            wait = delay if attempt == 0 else max(delay, 10.0 * 3 ** (attempt - 1))
            if last is not None and (pause := last + wait - clock()) > 0:
                sleep(pause)
            last = clock()
            try:
                data = get(entry["url"])
                if is_image(data):
                    break
                data, problem = None, "the answer is not a whole image"
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    retry = e.headers.get("Retry-After") if e.headers else None
                    why = f"HTTP {e.code}" + (f", Retry-After {retry}" if retry else "")
                    log(f"  STOPPED {host}: {why}. Nothing more is asked of it in this run; try again much later.")
                    return fetched, failed, why
                problem = f"HTTP {e.code}"
                if e.code < 500:
                    break
            except Exception as e:  # network trouble of any kind: back off and try again
                problem = f"{type(e).__name__}: {e}"
        if data is None:
            failed, in_a_row = failed + 1, in_a_row + 1
            log(f"  failed: {entry['url']} ({problem})")
            if in_a_row >= 5:
                log(f"  STOPPED {host}: five failures in a row")
                return fetched, failed, "five failures in a row"
            continue
        manuscript.add(entry, data)
        fetched, in_a_row = fetched + 1, 0
        if fetched % 50 == 0:
            log(f"  {host}: {fetched} of {len(jobs)}")
    return fetched, failed, None


def run(content=CONTENT, dest=DEST, only=(), limit=None, dry_run=False, accept_terms=(), get=fetch,
        sleep=time.sleep, clock=time.monotonic, log=print):
    items = load_items(Path(content), set(accept_terms))
    dest = Path(dest)
    unknown = (set(only) | set(accept_terms)) - {i["id"] for i in items}
    if unknown:
        sys.exit(f"no such manuscript: {', '.join(sorted(unknown))}")
    hosts, manuscripts, present = {}, [], 0
    for item in items:
        if only and item["id"] not in only:
            continue
        for why, n in item["skipped"].items():
            log(f"{item['id']}: {n} images not downloaded: {why}")
        if not item["names"]:
            log(f"{item['id']}: links only, nothing to download")
            continue
        manuscript = Manuscript(dest, item)
        seen, missing = set(), 0
        for entry in item["allowed"]:
            if entry["url"] in seen:
                continue
            seen.add(entry["url"])
            if dry_run:
                record = manuscript.records.get(entry["url"])
                have = bool(record) and (manuscript.dir / record["file"]).is_file()
            else:
                have = manuscript.verified(entry)
            if have:
                present += 1
            else:
                missing += 1
                hosts.setdefault(urllib.parse.urlsplit(entry["url"]).netloc, []).append((manuscript, entry))
        if seen:
            log(f"{item['id']}: {len(seen)} images, {len(seen) - missing} already here, {missing} to fetch")
            manuscripts.append(manuscript)
    result = {"present": present, "planned": sum(map(len, hosts.values())), "fetched": 0, "failed": 0, "stopped": {}}
    if dry_run:
        for host, jobs in hosts.items():
            log(f"{host}: {len(jobs)} requests, at least {len(jobs) * HOSTS.get(host, {}).get('delay', 1.0) / 60:.0f} minutes")
        return result
    budget, lock = Budget(limit), threading.Lock()

    def work(host, jobs):
        fetched, failed, why = run_host(host, jobs, budget, get, sleep, clock, log)
        with lock:
            result["fetched"] += fetched
            result["failed"] += failed
            if why:
                result["stopped"][host] = why

    threads = [threading.Thread(target=work, args=job, daemon=True) for job in hosts.items()]  # one per host
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for manuscript in manuscripts:
        if manuscript.records:
            manuscript.save()
    write_index(dest, items)
    log(f"fetched {result['fetched']}, already here {present}, failed {result['failed']}; index: {dest / 'index.json'}")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ids = lambda s: [x for x in s.split(",") if x]  # noqa: E731
    p.add_argument("--dest", type=Path, default=DEST, help="folder to fill (default: manuscript-images/)")
    p.add_argument("--only", type=ids, default=[], metavar="ID[,ID]", help="only these manuscripts")
    p.add_argument("--limit", type=int, help="fetch at most this many images")
    p.add_argument("--dry-run", action="store_true", help="say what would be fetched")
    p.add_argument("--accept-terms", type=ids, default=[], metavar="ID[,ID]",
                   help="you have read the holder's terms and they allow a private copy of these")
    a = p.parse_args(argv)
    result = run(dest=a.dest, only=a.only, limit=a.limit, dry_run=a.dry_run, accept_terms=a.accept_terms,
                 log=lambda s: print(s, flush=True))
    return 1 if result["failed"] or result["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
