"""Offline tests for scripts/s3_sync.py with an in-memory fake S3 client. Run: python3 -m unittest tests.test_s3_sync -v"""
import hashlib
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import s3_sync as S  # noqa: E402


class FakeS3:
    def __init__(self, page=1000):
        self.objects, self.log, self.page, self.lock = {}, [], page, threading.Lock()

    def list_objects_v2(self, Bucket, Prefix="", ContinuationToken=None):
        keys = sorted(k for k in self.objects if k.startswith(Prefix))
        start = int(ContinuationToken or 0)
        chunk = keys[start:start + self.page]
        with self.lock:
            self.log.append(("LIST", Prefix))
        r = {"Contents": [{"Key": k, "ETag": '"%s"' % self.objects[k]["etag"]} for k in chunk], "IsTruncated": start + self.page < len(keys)}
        if r["IsTruncated"]:
            r["NextContinuationToken"] = str(start + self.page)
        return r

    def put_object(self, Bucket, Key, Body, ContentType, CacheControl):
        with self.lock:
            self.objects[Key] = {"etag": hashlib.md5(Body).hexdigest(), "type": ContentType, "cache": CacheControl, "body": Body}
            self.log.append(("PUT", Key))
        return {"ETag": '"%s"' % self.objects[Key]["etag"]}

    def delete_object(self, Bucket, Key):
        with self.lock:
            self.objects.pop(Key, None)
            self.log.append(("DELETE", Key))


def build(root, files):
    for rel, data in files.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())


def site(**extra):
    files = {"index.html": "<html>", "sw.js": "//", "manifest.webmanifest": "{}", "js/main.js": "1", "css/app.css": "a",
             "data/manifest.json": "{}", "data/text/kjv/Gen.json.gz": b"\x1f\x8b1", "data/text/kjv/Exod.json.gz": b"\x1f\x8b2"}
    files.update(extra)
    files["data/shell.json"] = json.dumps({"version": "x", "files": ["index.html", "js/main.js", "data/manifest.json"]})
    return files


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.s3 = FakeS3()
        self.msgs = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_sync(self, prefix="prod/", **kw):
        return S.sync(self.s3, self.root, "b", prefix, log=self.msgs.append, **kw)

    def ops(self, kind):
        return [k for o, k in self.s3.log if o == kind]

    def test_first_upload_then_nothing_changes(self):
        build(self.root, site())
        r = self.run_sync()
        self.assertEqual(r["problems"], [])
        self.assertEqual(len(self.ops("PUT")), 9)
        self.s3.log.clear()
        r = self.run_sync()
        self.assertEqual(self.ops("PUT"), [])  # unchanged files are not uploaded
        self.assertEqual(r["counts"]["put"], 0)

    def test_data_only_uploads_just_the_hash_named_data_files(self):
        build(self.root, site())
        for stale in ("prod/index.html", "prod/js/main.js", "prod/data/manifest.json"):  # an earlier full upload
            self.s3.objects[stale] = {"etag": "x", "type": "", "cache": "", "body": b""}
        r = self.run_sync(data_only=True)
        self.assertEqual(r["problems"], [])
        self.assertEqual(sorted(self.ops("PUT")), ["prod/data/text/kjv/Exod.json.gz", "prod/data/text/kjv/Gen.json.gz"])
        self.assertEqual(sorted(k for k in self.s3.objects), ["prod/data/text/kjv/Exod.json.gz", "prod/data/text/kjv/Gen.json.gz"])  # strays removed
        self.s3.log.clear()
        self.run_sync(data_only=True)
        self.assertEqual(self.ops("PUT"), [])

    def test_data_only_refuses_a_site_without_data(self):
        build(self.root, {"index.html": "<html>", "data/manifest.json": "{}", "data/shell.json": "{}"})
        with self.assertRaises(SystemExit):
            self.run_sync(data_only=True)

    def test_changed_file_is_uploaded_alone(self):
        build(self.root, site())
        self.run_sync()
        self.s3.log.clear()
        build(self.root, {"js/main.js": "2"})
        self.run_sync()
        self.assertEqual(self.ops("PUT"), ["prod/js/main.js"])

    def test_multipart_etag_is_reuploaded(self):
        build(self.root, site())
        self.run_sync()
        self.s3.objects["prod/css/app.css"]["etag"] = "d41d8cd98f00b204e9800998ecf8427e-3"
        self.s3.log.clear()
        self.run_sync()
        self.assertEqual(self.ops("PUT"), ["prod/css/app.css"])

    def test_delete_only_inside_prefix(self):
        build(self.root, site(**{"old.js": "x"}))
        self.run_sync()
        self.s3.objects["stage/keep.js"] = {"etag": "0", "type": "", "cache": "", "body": b""}
        self.s3.objects["prod2/keep.js"] = {"etag": "0", "type": "", "cache": "", "body": b""}
        (Path(self.root) / "old.js").unlink()
        self.s3.log.clear()
        self.run_sync()
        self.assertEqual(self.ops("DELETE"), ["prod/old.js"])
        self.assertIn("stage/keep.js", self.s3.objects)
        self.assertIn("prod2/keep.js", self.s3.objects)

    def test_entry_files_are_last(self):
        build(self.root, site())
        self.run_sync()
        puts = self.ops("PUT")
        self.assertEqual(puts[-1], "prod/index.html")
        entry = [f"prod/{k}" for k in S.ENTRY_FILES if f"prod/{k}" in puts]
        self.assertEqual(puts[-len(entry):], entry)
        self.assertEqual({"prod/index.html", "prod/data/shell.json"} <= set(entry), True)
        # deletes come after every upload
        build(self.root, {"gone.js": "g"})
        self.run_sync()
        (Path(self.root) / "gone.js").unlink()
        build(self.root, {"js/main.js": "changed", "index.html": "<html>2"})
        self.s3.log.clear()
        self.run_sync()
        ops = [(o, k) for o, k in self.s3.log if o != "LIST"]
        self.assertEqual(ops, [("PUT", "prod/js/main.js"), ("PUT", "prod/index.html"), ("DELETE", "prod/gone.js")])

    def test_cap_refuses_unless_forced(self):
        build(self.root, site())
        with self.assertRaises(SystemExit) as e:
            self.run_sync(max_class_a=3)
        self.assertIn("REFUSED", str(e.exception))
        self.assertEqual(self.ops("PUT"), [])
        self.run_sync(max_class_a=3, force=True)
        self.assertEqual(len(self.ops("PUT")), 9)

    def test_mass_delete_refused(self):
        build(self.root, site())
        self.run_sync()
        for i in range(60):
            self.s3.objects[f"prod/x{i}"] = {"etag": "0", "type": "", "cache": "", "body": b""}
        with self.assertRaises(SystemExit):
            self.run_sync()
        self.assertEqual(self.ops("DELETE"), [])

    def test_dry_run_changes_nothing(self):
        build(self.root, site())
        r = self.run_sync(dry_run=True)
        self.assertEqual(self.ops("PUT") + self.ops("DELETE"), [])
        self.assertEqual(r["plan"]["new"], 9)

    def test_operation_counting(self):
        self.s3 = FakeS3(page=4)
        build(self.root, site())
        r = self.run_sync()
        puts = len(self.ops("PUT"))
        lists = len(self.ops("LIST"))
        self.assertEqual(r["counts"]["put"], puts)
        self.assertEqual(r["counts"]["list"], lists)
        self.assertEqual(r["class_a"], puts + lists)
        self.assertEqual(lists, 1 + 3)  # first listing is empty (1 page); the check lists 9 keys in pages of 4

    def test_bad_prefix_and_empty_site(self):
        build(self.root, site())
        for bad in ("", "/", "../x/", "a//b/"):
            with self.assertRaises(SystemExit):
                self.run_sync(prefix=bad)
        empty = tempfile.TemporaryDirectory()
        with self.assertRaises(SystemExit):
            S.sync(self.s3, empty.name, "b", "prod/", log=self.msgs.append)
        empty.cleanup()

    def test_manifest_check_reports_missing_files(self):
        build(self.root, site())
        local = S.local_files(self.root)
        self.assertEqual(S.check_manifest(self.root, local, set(local)), [])
        self.assertTrue(S.check_manifest(self.root, local, set(local) - {"js/main.js"}))
        (Path(self.root) / "js/main.js").unlink()
        self.assertTrue(any("did not produce" in p for p in S.check_manifest(self.root, S.local_files(self.root), set(S.local_files(self.root)))))


class HeadersTest(unittest.TestCase):
    def test_content_types(self):
        for key, t in {"js/main.js": "text/javascript; charset=utf-8", "data/manifest.json": "application/json; charset=utf-8",
                       "css/app.css": "text/css; charset=utf-8", "icons/x.svg": "image/svg+xml", "index.html": "text/html; charset=utf-8",
                       "manifest.webmanifest": "application/manifest+json", "data/text/kjv/Gen.json.gz": "application/gzip",
                       "icons/icon-192.png": "image/png", "unknown.bin": "application/octet-stream"}.items():
            self.assertEqual(S.content_type(key), t, key)

    def test_cache_control(self):
        for key in ("index.html", "sw.js", "manifest.webmanifest", "data/shell.json", "data/manifest.json", "build-info.json", "js/main.js", "css/app.css"):
            self.assertEqual(S.cache_control(key), "no-cache", key)
        for key in ("data/text/kjv/Gen.json.gz", "data/xrefs/x/Gen.json", "data/map/a/places.json"):
            self.assertIn("immutable", S.cache_control(key), key)
        self.assertIn("max-age=31536000", S.cache_control("data/text/kjv/Gen.json.gz"))

    def test_upload_never_sets_content_encoding(self):
        import inspect
        self.assertNotIn("ContentEncoding", inspect.getsource(S))


class MissingBucketTest(unittest.TestCase):
    class Client:
        def __init__(self, names=None, fail=False):
            self.names, self.fail = names, fail
        def list_buckets(self):
            if self.fail:
                raise RuntimeError("no")
            return {"Buckets": [{"Name": n} for n in self.names]}

    def run_explain(self, client, endpoint="https://s3.filebase.com", bucket="thebible"):
        out = []
        S.explain_missing_bucket(client, endpoint, bucket, out.append)
        return "\n".join(out)

    def test_error_code(self):
        class E(Exception):
            response = {"Error": {"Code": "NoSuchBucket"}}
        self.assertEqual(S.error_code(E()), "NoSuchBucket")
        self.assertEqual(S.error_code(ValueError("x")), "")

    def test_shows_what_the_key_can_see(self):
        text = self.run_explain(self.Client(["other"]))
        self.assertIn("'other'", text)
        self.assertIn("not among them", text)

    def test_close_name_is_pointed_out(self):
        self.assertIn("Closest match: 'TheBible'", self.run_explain(self.Client(["TheBible"])))

    def test_no_buckets_means_another_account_or_endpoint(self):
        self.assertIn("sees no buckets at all", self.run_explain(self.Client([])))

    def test_bucket_inside_the_endpoint_is_flagged(self):
        self.assertIn("starts with the bucket name", self.run_explain(self.Client([]), endpoint="https://thebible.s3.filebase.com"))

    def test_path_in_the_endpoint_is_flagged(self):
        self.assertIn("has a path", self.run_explain(self.Client([]), endpoint="https://s3.filebase.com/thebible"))

    def test_listing_failure_is_reported_without_crashing(self):
        self.assertIn("Could not list", self.run_explain(self.Client(fail=True)))


if __name__ == "__main__":
    unittest.main()
