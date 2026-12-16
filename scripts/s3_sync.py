#!/usr/bin/env python3
"""Upload a built site to one prefix of an S3 bucket (Filebase), touching only what changed.

Class A operations (PUT, COPY, POST, LIST) are scarce on the free plan (100,000 a month; a full copy is ~13,700 files), so:
  1. list the remote prefix (one LIST request per 1000 keys, all counted);
  2. compare each local file's MD5 with the remote ETag (a plain single-part upload has the MD5 as its ETag; an ETag
     that is not 32 hex digits, such as a multipart "abc-3", cannot be compared and the file is uploaded again);
  3. upload new and changed files; the entry files (index.html, manifest, sw.js, data/manifest.json, data/shell.json ...)
     go LAST, so a half-finished upload never serves a page whose scripts or data are missing;
  4. only then delete remote keys that no longer exist locally, and only keys under this prefix;
  5. check that every local file (and every file data/shell.json lists) is now on the bucket;
  6. print and log the exact operation counts.

  s3_sync.py --dir site --bucket thebible --prefix prod/ --endpoint https://... [--dry-run] [--max-class-a 20000] [--force]

Keys come from FILEBASE_ACCESS_KEY and FILEBASE_SECRET_KEY in the environment; they are never printed or logged.
Library choice: boto3 (pip installs on the runner, handles SigV4, retries and path-style addressing for custom endpoints)."""
import argparse
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---- Content-Type and Cache-Control -----------------------------------------------------------------------------------
# Explicit, so the host never has to guess: browsers refuse module scripts that are not served as JavaScript.
CONTENT_TYPES = {
    ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
    ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2", ".pdf": "application/pdf",
}
# A packed shard is gzip bytes that the page unpacks itself (site/js/core/data.js getPacked sniffs the 1f 8b header),
# so it is stored as application/gzip and NEVER with Content-Encoding.
GZIP_TYPE = "application/gzip"

# Entry files: requested without ?v=, so they must be revalidated. They are also uploaded last, in this order.
ENTRY_FILES = [
    "data/manifest.json", "data/shell.json",      # data first: the new pages need it, the old pages ignore it
    "sw.js", "manifest.webmanifest", "admin.html", "build-info.json",
    "index.html",                                   # the very last file
]
# The free Filebase plan refuses HTML, so the app (pages, scripts, styles, these two data files) is published on GitHub Pages
# (scripts/pages_publish.py) and the bucket holds only the hash-named data files: every key under data/ except these.
PAGES_DATA_FILES = ("data/manifest.json", "data/shell.json")
NO_CACHE = "no-cache"
IMMUTABLE = "public, max-age=31536000, immutable"   # data files are always requested with ?v=<content hash>
STATIC = "public, max-age=86400"                    # icons and the like


def content_type(key):
    if key.endswith(".json.gz"):
        return GZIP_TYPE
    ext = os.path.splitext(key)[1].lower()
    return CONTENT_TYPES.get(ext, "application/octet-stream")


def cache_control(key):
    if key in ENTRY_FILES:
        return NO_CACHE
    if key.startswith("data/"):
        return IMMUTABLE
    if key.startswith("icons/"):
        return STATIC
    return NO_CACHE  # scripts, styles, variants/: not versioned by name, so always revalidate


# ---- Planning -------------------------------------------------------------------------------------------------------
def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def local_files(root):
    """{relative key: path} for every file below root, except hidden ones."""
    root = Path(root)
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not any(part.startswith(".") for part in rel.parts):
            out[rel.as_posix()] = p
    return out


def check_prefix(prefix):
    if not prefix or prefix.startswith("/") or ".." in prefix.split("/") or "//" in prefix:
        raise SystemExit(f"refusing prefix {prefix!r}: it must be a non-empty relative path such as prod/")
    return prefix if prefix.endswith("/") else prefix + "/"


def list_remote(client, bucket, prefix, counts):
    """{relative key: ETag without quotes}. Every LIST request is counted."""
    out, token = {}, None
    while True:
        args = {"Bucket": bucket, "Prefix": prefix}
        if token:
            args["ContinuationToken"] = token
        r = client.list_objects_v2(**args)
        counts["list"] += 1
        for o in r.get("Contents", []):
            if o["Key"].startswith(prefix):  # never trust anything outside the prefix
                out[o["Key"][len(prefix):]] = o["ETag"].strip('"')
        if not r.get("IsTruncated"):
            return out
        token = r["NextContinuationToken"]


def plan(local, remote, workers=8):
    """Which keys to upload (new or changed), which are unchanged, which remote keys to delete."""
    with ThreadPoolExecutor(workers) as ex:
        sums = dict(zip(local, ex.map(md5_of, local.values())))
    new = [k for k in local if k not in remote]
    changed = [k for k in local if k in remote and remote[k] != sums[k]]  # includes multipart ETags: re-uploaded, safely
    same = [k for k in local if k in remote and remote[k] == sums[k]]
    gone = sorted(k for k in remote if k not in local)
    return {"upload": new + changed, "new": new, "changed": changed, "same": same, "delete": gone, "md5": sums}


def upload_order(keys):
    """Bulk files first (any order), entry files last in ENTRY_FILES order."""
    entry = [k for k in ENTRY_FILES if k in keys]
    return [k for k in sorted(keys) if k not in entry], entry


# ---- Running --------------------------------------------------------------------------------------------------------
def put(client, bucket, prefix, key, path, counts, sums):
    with open(path, "rb") as f:
        body = f.read()
    r = client.put_object(Bucket=bucket, Key=prefix + key, Body=body, ContentType=content_type(key), CacheControl=cache_control(key))
    counts["put"] += 1
    etag = (r or {}).get("ETag", "").strip('"')
    return key, bool(etag) and etag != sums[key]  # True when the host's ETag is not the MD5 (noted, not fatal)


def check_manifest(root, local, present, data_only=False):
    """Every local file, and every file data/shell.json lists, must be on the bucket (data only: the data files)."""
    problems = [f"not uploaded: {k}" for k in local if k not in present]
    if data_only:
        return problems
    shell = Path(root) / "data" / "shell.json"
    if shell.exists():
        for rel in json.loads(shell.read_text("utf-8")).get("files", []):
            if rel not in local:
                problems.append(f"data/shell.json lists {rel}, which the build did not produce")
            elif rel not in present:
                problems.append(f"data/shell.json lists {rel}, which is not on the bucket")
    else:
        problems.append("data/shell.json is missing from the build")
    return problems


def sync(client, root, bucket, prefix, dry_run=False, max_class_a=20000, force=False, workers=8, verify=True, log=print, data_only=False):
    prefix = check_prefix(prefix)
    counts = {"list": 0, "put": 0, "delete": 0}
    local = local_files(root)
    if "index.html" not in local or "data/manifest.json" not in local:
        raise SystemExit(f"{root} does not look like a built site (index.html or data/manifest.json is missing); nothing done")
    if data_only:
        local = {k: v for k, v in local.items() if k.startswith("data/") and k not in PAGES_DATA_FILES}
        if not local:
            raise SystemExit(f"{root}/data has no files to upload; nothing done")
    remote = list_remote(client, bucket, prefix, counts)
    p = plan(local, remote, workers)
    bulk, entry = upload_order(p["upload"])
    pages = lambda n: max(1, -(-n // 1000))  # noqa: E731  LIST requests needed for n keys
    # LIST already done + uploads + the verification listing
    class_a = counts["list"] + len(p["upload"]) + (pages(len(local)) if verify and not dry_run else 0)
    log(f"prefix {prefix}: {len(local)} local files, {len(remote)} remote; {len(p['new'])} new, {len(p['changed'])} changed, "
        f"{len(p['same'])} unchanged, {len(p['delete'])} to delete")
    log(f"planned Class A operations: {class_a} (limit {max_class_a}); deletes (not Class A on the plan, counted apart): {len(p['delete'])}")
    if class_a > max_class_a and not force:
        raise SystemExit(f"REFUSED: {class_a} Class A operations planned, over the limit of {max_class_a}. Use --force if this is intended.")
    if remote and len(p["delete"]) > max(20, len(remote) // 2) and not force:
        raise SystemExit(f"REFUSED: {len(p['delete'])} of {len(remote)} remote files would be deleted. Is the build complete? Use --force if intended.")
    if dry_run:
        log("dry run: nothing uploaded or deleted")
        return {"counts": counts, "planned_class_a": class_a, "plan": {k: len(v) for k, v in p.items() if k != "md5"}, "problems": []}
    odd = 0
    with ThreadPoolExecutor(workers) as ex:
        for _, differs in ex.map(lambda k: put(client, bucket, prefix, k, local[k], counts, p["md5"]), bulk):
            odd += differs
    for k in entry:  # strictly one after another, in order
        odd += put(client, bucket, prefix, k, local[k], counts, p["md5"])[1]
    for k in p["delete"]:
        assert (prefix + k).startswith(prefix)
        client.delete_object(Bucket=bucket, Key=prefix + k)
        counts["delete"] += 1
    present = set(p["same"]) | set(p["upload"])
    if verify:
        after = list_remote(client, bucket, prefix, counts)
        present &= set(after)
        stale = [k for k in after if k not in local]
        problems = check_manifest(root, local, present, data_only) + [f"still on the bucket after deletion: {k}" for k in stale]
    else:
        problems = check_manifest(root, local, present, data_only)
    if odd:
        log(f"note: {odd} uploads returned an ETag that is not the file's MD5 (host-specific; unchanged files will be re-uploaded next time)")
    result = {"counts": counts, "class_a": counts["list"] + counts["put"], "planned_class_a": class_a, "problems": problems,
              "plan": {k: len(v) for k, v in p.items() if k != "md5"}}
    log(f"done: {counts['list']} LIST + {counts['put']} PUT = {result['class_a']} Class A operations; {counts['delete']} DELETE; "
        f"{len(p['same'])} files skipped as unchanged")
    for x in problems:
        log("PROBLEM: " + x)
    return result


def error_code(exc):
    """The S3 error code of a botocore ClientError ('' for anything else)."""
    return str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))


def explain_missing_bucket(client, endpoint, bucket, log):
    """Say why 'the bucket does not exist' may be wrong. Prints only names that are not secret; costs one LIST (Class A)."""
    host = endpoint.split("://", 1)[-1]
    log(f"The endpoint answered, but it has no bucket named {bucket!r} for this key.")
    log(f"  endpoint used: {endpoint!r}   bucket used: {bucket!r}")
    if "/" in host.rstrip("/"):
        log("  The endpoint has a path in it; it should be only the host, for example https://s3.filebase.com")
    if host.lower().startswith(bucket.lower() + "."):
        log("  The endpoint starts with the bucket name: use the plain S3 endpoint, not the bucket's own address.")
    try:
        names = [b["Name"] for b in client.list_buckets().get("Buckets", [])]
    except Exception as e:  # noqa: BLE001
        log(f"  Could not list the buckets this key can see ({error_code(e) or type(e).__name__}).")
        return
    log(f"  Buckets this key can see: {names!r}")
    close = [n for n in names if n.strip().lower() == bucket.strip().lower() and n != bucket]
    if close:
        log(f"  Closest match: {close[0]!r}. Set FILEBASE_BUCKET to exactly that.")
    elif not names:
        log("  This key sees no buckets at all: it may belong to another Filebase account, or the bucket is on another "
            "endpoint or storage network. Check the key and the endpoint in the Filebase console.")
    else:
        log("  The bucket is not among them: check the name in FILEBASE_BUCKET, or that this key is from the account that owns it.")


def make_client(endpoint):
    import boto3
    from botocore.config import Config
    key, secret = os.environ.get("FILEBASE_ACCESS_KEY"), os.environ.get("FILEBASE_SECRET_KEY")
    if not key or not secret:
        raise SystemExit("FILEBASE_ACCESS_KEY and FILEBASE_SECRET_KEY must be set in the environment")
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=key, aws_secret_access_key=secret, region_name="us-east-1",
                        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 5, "mode": "standard"}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default="site")
    ap.add_argument("--bucket", default=os.environ.get("FILEBASE_BUCKET"))
    ap.add_argument("--prefix", required=True, help="prod/ or stage/; only keys under it are listed, written or deleted")
    ap.add_argument("--endpoint", default=os.environ.get("FILEBASE_ENDPOINT"), help="S3 endpoint URL, confirmed from the Filebase console")
    ap.add_argument("--data-only", action="store_true", help="upload only the hash-named data/ files; the app itself is published on GitHub Pages")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-class-a", type=int, default=20000)
    ap.add_argument("--force", action="store_true", help="go ahead although a safety limit is exceeded")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--no-verify", action="store_true", help="skip the closing LIST that checks the bucket")
    ap.add_argument("--log", help="also write the messages and the counts (JSON on the last line) to this file")
    a = ap.parse_args(argv)
    if not a.bucket or not a.endpoint:
        raise SystemExit("--bucket and --endpoint (or FILEBASE_BUCKET and FILEBASE_ENDPOINT) are required")
    a.bucket, a.endpoint = a.bucket.strip(), a.endpoint.strip().rstrip("/")  # a pasted value often carries a space or newline
    lines = []
    def log(m):
        print(m, flush=True)
        lines.append(m)
    try:
        client = make_client(a.endpoint)
        try:
            r = sync(client, a.dir, a.bucket, a.prefix, a.dry_run, a.max_class_a, a.force, a.workers, not a.no_verify, log, a.data_only)
        except Exception as e:  # noqa: BLE001
            if error_code(e) != "NoSuchBucket":
                raise
            explain_missing_bucket(client, a.endpoint, a.bucket, log)
            raise SystemExit(1)
    finally:
        if a.log:
            Path(a.log).write_text("\n".join(lines) + "\n", "utf-8")
    if a.log:
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({k: v for k, v in r.items()}) + "\n")
    sys.exit(1 if r["problems"] else 0)


if __name__ == "__main__":
    main()
