#!/usr/bin/env python3
"""Check a Filebase S3 setup from this machine. Read-only: it never writes, changes or deletes anything.

  export FILEBASE_ACCESS_KEY=...   FILEBASE_SECRET_KEY=...        (never paste these into chat or a file)
  export FILEBASE_BUCKET=thebible
  export FILEBASE_ENDPOINT=https://s3.filebase.com                (optional: both .com and .io are tried if unset)
  export FILEBASE_PUBLIC_URL=https://<public host>/               (optional: tests anonymous reads)
  python3 scripts/filebase_diagnose.py [prefix]                   (prefix: prod/ or stage/, default stage/)

Needs boto3 (python3 -m pip install boto3) for the authenticated checks; the DNS and public-read checks need nothing.
Cost: about 3 LIST requests (Class A) per endpoint, and 2 public reads (Class B). The keys are never printed.
"""
import os
import socket
import sys
import urllib.error
import urllib.request

ENDPOINTS = ["https://s3.filebase.com", "https://s3.filebase.io"]
CIDS = []


def say(ok, msg):
    print(("  ok    " if ok is True else "  FAIL  " if ok is False else "  note  ") + msg)


def dns(host):
    try:
        say(True, f"{host} resolves to {socket.gethostbyname(host)}")
        return True
    except OSError as e:
        say(False, f"{host} does not resolve ({e}). Check this machine's network or DNS.")
        return False


def code(e):
    return str(getattr(e, "response", {}).get("Error", {}).get("Code", "")) or type(e).__name__


def authenticated(endpoint, bucket, prefix, key, secret):
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        say(False, "boto3 is not installed: python3 -m pip install boto3")
        return None
    c = boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=key, aws_secret_access_key=secret, region_name="us-east-1",
                     config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 2},
                                   connect_timeout=10, read_timeout=20))
    try:
        names = [b["Name"] for b in c.list_buckets().get("Buckets", [])]
        say(True, f"the key is accepted; it can see the buckets {names!r}")
    except Exception as e:  # noqa: BLE001
        say(False, f"list buckets failed: {code(e)}. InvalidAccessKeyId / SignatureDoesNotMatch means a wrong or mistyped key "
                   "(or this endpoint belongs to another account); AccessDenied means the key may not list buckets.")
        names = None
    if names is not None and bucket not in names:
        near = [n for n in names if n.strip().lower() == bucket.strip().lower()]
        say(False, f"the bucket {bucket!r} is not among them" + (f"; closest match {near[0]!r}" if near else
            ". Wrong name, or the key is from a different Filebase account."))
    try:
        r = c.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=5)
        keys = [o["Key"] for o in r.get("Contents", [])]
        say(True, f"bucket {bucket!r} is listable; first keys under {prefix!r}: {keys or 'none yet (nothing uploaded)'}")
        if keys:
            try:
                h = c.head_object(Bucket=bucket, Key=keys[0])
                meta = h.get("Metadata", {})
                say(None, f"HEAD {keys[0]}: ContentType {h.get('ContentType')}, Metadata {meta} "
                          f"({'it has a CID: the bucket is on the IPFS network, and a public gateway serves it by CID, not by path' if 'cid' in meta else 'no cid'})")
                if "cid" in meta:
                    CIDS.append(meta["cid"])
            except Exception as e:  # noqa: BLE001
                say(False, f"HEAD {keys[0]} failed: {code(e)}")
        return keys
    except Exception as e:  # noqa: BLE001
        say(False, f"list {bucket!r} failed: {code(e)}. NoSuchBucket = wrong name/endpoint/account for this key.")
        return None


def public(url, only=False):
    for u in ((url,) if only else (url, url + "index.html")):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "diagnose"})
            with urllib.request.urlopen(req, timeout=20) as r:
                h = r.headers
                say(True, f"GET {u} -> {r.status}, Content-Type {h.get('Content-Type')}, Cache-Control {h.get('Cache-Control')}, "
                          f"Content-Encoding {h.get('Content-Encoding')}")
        except urllib.error.HTTPError as e:
            say(False, f"GET {u} -> HTTP {e.code}. 403 = the bucket is not public (or the path is wrong); 404 = nothing there (yet) "
                       "or this address does not serve index.html for a folder.")
        except Exception as e:  # noqa: BLE001
            say(False, f"GET {u} failed: {e}")


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "stage/"
    prefix = prefix if prefix.endswith("/") else prefix + "/"
    bucket = (os.environ.get("FILEBASE_BUCKET") or "").strip()
    key, secret = os.environ.get("FILEBASE_ACCESS_KEY", "").strip(), os.environ.get("FILEBASE_SECRET_KEY", "").strip()
    one = (os.environ.get("FILEBASE_ENDPOINT") or "").strip().rstrip("/")
    pub = (os.environ.get("FILEBASE_PUBLIC_URL") or "").strip()

    print("1. Settings seen here (values are not shown for keys)")
    say(bool(bucket), f"FILEBASE_BUCKET = {bucket!r}")
    say(bool(key), f"FILEBASE_ACCESS_KEY is {'set, %d characters' % len(key) if key else 'NOT set'}")
    say(bool(secret), f"FILEBASE_SECRET_KEY is {'set, %d characters' % len(secret) if secret else 'NOT set'}")
    if key != os.environ.get("FILEBASE_ACCESS_KEY", key) or secret != os.environ.get("FILEBASE_SECRET_KEY", secret):
        say(None, "a key had a leading or trailing space or newline; it was trimmed here, so remove it in GitHub too")
    say(None, f"FILEBASE_ENDPOINT = {one!r}" if one else "FILEBASE_ENDPOINT not set: both known endpoints are tried")
    if not (bucket and key and secret):
        sys.exit("Set the missing values above and run again.")

    for ep in ([one] if one else ENDPOINTS):
        print(f"\n2. Endpoint {ep}")
        if "/" in ep.split("://", 1)[-1] or ep.split("://", 1)[-1].lower().startswith(bucket.lower() + "."):
            say(False, "the endpoint must be the plain host (https://s3.filebase.com), without the bucket or a path")
        if dns(ep.split("://", 1)[-1]):
            authenticated(ep, bucket, prefix, key, secret)

    print("\n3. Anonymous (public) reads")
    if pub:
        public(pub.rstrip("/") + "/" + prefix)
        for cid in CIDS[:1]:
            public(pub.rstrip("/") + "/ipfs/" + cid, only=True)
    else:
        say(None, "FILEBASE_PUBLIC_URL is not set; skipped. Take the address from the Filebase console, up to but not including the prefix.")


if __name__ == "__main__":
    main()
