#!/usr/bin/env python3
"""Check a published copy of the site over HTTP (standard library only). About 15 GET/HEAD requests (Class B).

  smoke_test.py https://owner.github.io/repo/ [--wait-sha SHA] [--origin https://other.example]

The address is where the APP is published (GitHub Pages). When the manifest names a dataBase (the bucket copy), the data files
are checked there, with the page's origin as the Origin header: a data host that does not allow it is a FAIL, because the
app could not read its data. --wait-sha polls build-info.json until the published copy is that commit (Pages takes a minute or two).

FAIL (exit 1) only for real defects: a file missing, bad JSON, a script not served as JavaScript, a packed file that is
not gzip. FACTS are printed for what the owner has not confirmed yet (bucket root, directory path, CORS, Content-Encoding)
and never fail the run."""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

FAILS, FACTS = [], []


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url, method="GET", headers=None, tries=3):
    """(status, headers dict lower-cased, body bytes); never raises on HTTP errors, retries network errors."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "thebible-smoke-test", **(headers or {})})
            with OPENER.open(req, timeout=60) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if i == tries - 1:
                return 0, {}, str(e).encode()
            time.sleep(3 * (i + 1))


def show(label, url, st, h):
    keys = ("content-type", "content-encoding", "cache-control", "content-length", "etag", "access-control-allow-origin", "location", "server")
    print(f"  {label}: {url}\n    HTTP {st}  " + "  ".join(f"{k}={h[k]}" for k in keys if k in h), flush=True)


def fail(msg):
    FAILS.append(msg)
    print("FAIL: " + msg, flush=True)


def fact(msg):
    FACTS.append(msg)
    print("FACT: " + msg, flush=True)


def data_file(dbase, item, folder, name):
    """(address, slice of the response) for one data file of an item, following its bundle index (scripts/bundle.py)."""
    root = f"{dbase}data/{folder}/{item['id']}/"
    if folder in item.get("bundles", []):
        st, _, body = fetch(f"{root}_bundles.json?v={item.get('h')}")
        try:
            index = json.loads(body)
            if name in index["f"]:
                n, start, length = index["f"][name]
                bundle, h = index["b"][n]
                return f"{root}_b/{bundle}?v={h}", slice(start, start + length)
        except (ValueError, KeyError):
            fail(f"{root}_bundles.json is missing or not valid (HTTP {st})")
    return f"{root}{name}?v={item.get('h')}", slice(None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="public URL of the copy, e.g. https://.../prod/")
    ap.add_argument("--origin", help="Origin header for the CORS check; default is the origin of the address given")
    ap.add_argument("--wait-sha", help="wait until build-info.json at the address shows this commit")
    ap.add_argument("--wait-seconds", type=int, default=420)
    a = ap.parse_args(argv)
    base = a.base if a.base.endswith("/") else a.base + "/"
    u = urlsplit(base)
    a.origin = a.origin or f"{u.scheme}://{u.netloc}"
    if a.wait_sha:
        end = time.time() + a.wait_seconds
        while True:
            st, _, body = fetch(base + "build-info.json?" + str(int(time.time())), headers={"Cache-Control": "no-cache"}, tries=1)
            try:
                seen = json.loads(body).get("sha") if st == 200 else None
            except ValueError:
                seen = None
            if seen == a.wait_sha:
                print(f"Published copy is {seen[:10]}")
                break
            if time.time() > end:
                fail(f"{base}build-info.json shows {seen!r} (HTTP {st}), not {a.wait_sha[:10]} after {a.wait_seconds} s; is Pages set to deploy the gh-pages branch?")
                return 1
            time.sleep(10)

    print("Entry page")
    st, h, body = fetch(base + "index.html")
    show("index.html", base + "index.html", st, h)
    if st in (301, 307, 308):  # Cloudflare serves the page at the directory and redirects index.html there
        st, h, body = fetch(base)
        show("directory", base, st, h)
    if st != 200:
        fail(f"index.html returned HTTP {st}")
    elif "html" not in h.get("content-type", ""):
        fail(f"index.html content type is {h.get('content-type')!r}, not HTML")
    elif b"<script" not in body:
        fail("index.html has no <script>; is it the right page?")

    print("Data manifest")
    murl = base + "data/manifest.json"
    st, h, body = fetch(murl, headers={"Origin": a.origin})
    show("manifest", murl, st, h)
    man = None
    try:
        man = json.loads(body)
        if not man.get("items"):
            fail("data/manifest.json has no items")
    except ValueError:
        fail(f"data/manifest.json is not valid JSON (HTTP {st})")
    dbase = (man or {}).get("dataBase") or base
    if dbase != base:
        fact(f"the data is on another host: {dbase}")
        origin = "{0.scheme}://{0.netloc}".format(urlsplit(dbase))
        st0, _, page = fetch(base + "index.html")
        if st0 == 200 and origin not in page.decode("utf-8", "replace"):
            fail(f"index.html's Content-Security-Policy does not name the data host {origin}; the browser would block the data")
    else:
        print("Where the site answers (facts, not failures)")
        for label, url in (("directory path with slash", base), ("directory path without slash", base.rstrip("/")),
                           ("bucket/host root", f"{u.scheme}://{u.netloc}/")):
            st2, h2, b2 = fetch(url)
            show(label, url, st2, h2)
            kind = "the page" if st2 == 200 and b"<script" in b2 else f"HTTP {st2}"
            fact(f"{label} {url} -> {kind} ({h2.get('content-type', 'no content type')})" + (f", redirects to {h2['location']}" if "location" in h2 else ""))



    print("Script")
    jurl = base + "js/main.js"
    st, h, body = fetch(jurl)
    show("main.js", jurl, st, h)
    if st != 200:
        fail(f"js/main.js returned HTTP {st}")
    elif "javascript" not in h.get("content-type", ""):
        fail(f"js/main.js is served as {h.get('content-type')!r}; module scripts need a JavaScript type")

    print("Packed file")
    packed = next((i for i in (man or {}).get("items", []) if i.get("features", {}).get("packed") and i.get("books")), None)
    if packed:
        gurl, part = data_file(dbase, packed, "text", f"{packed['books'][0]}.json.gz")
        st, h, body = fetch(gurl, headers={"Origin": a.origin})
        body = body[part]
        show("packed shard", gurl, st, h)
        acao = h.get("access-control-allow-origin")
        if dbase != base and st == 200 and acao not in ("*", a.origin):
            fail(f"the data host does not allow the page's origin {a.origin} (Access-Control-Allow-Origin is {acao!r}); the app could not read its data")
        if st != 200:
            fail(f"packed shard returned HTTP {st}")
        elif body[:2] != b"\x1f\x8b" and h.get("content-encoding") != "gzip":
            fail("the packed shard does not start with the gzip bytes 1f 8b")
        else:
            fact(f"packed shard: first bytes {body[:2].hex()}, Content-Type {h.get('content-type')}, Content-Encoding {h.get('content-encoding', 'none')}")
    else:
        fact("no packed item in the manifest (build without --pack); the .json.gz check was skipped")
        plain = next((i for i in (man or {}).get("items", []) if i.get("books") and i.get("type") in ("bible", "translation", "original")), None)
        if plain and dbase != base:
            gurl, _ = data_file(dbase, plain, "text", f"{plain['books'][0]}.json")
            st, h, body = fetch(gurl, headers={"Origin": a.origin})
            show("text file", gurl, st, h)
            if st != 200:
                fail(f"the data file {gurl} returned HTTP {st}")

    print("Shell list")
    surl = base + "data/shell.json"
    st, h, body = fetch(surl)
    show("shell.json", surl, st, h)
    try:
        files = json.loads(body)["files"]
        step = max(1, len(files) // 6)
        for rel in files[::step][:7]:  # a spread of the files the offline copy needs
            st, h, _ = fetch(base + rel, method="HEAD")
            if st != 200 and not (rel.endswith(".html") and st in (301, 307, 308)):
                fail(f"{rel} is listed in data/shell.json but returned HTTP {st}")
    except (ValueError, KeyError):
        fail(f"data/shell.json is missing or not valid (HTTP {st})")

    print()
    for f in FACTS:
        print("FACT:", f)
    print(f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
