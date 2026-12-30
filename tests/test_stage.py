"""Offline tests for scripts/stage.py with an in-memory fake S3 client. Run: python3 -m unittest tests.test_stage -v"""
import contextlib
import copy
import gzip
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import stage as S  # noqa: E402


class Missing(Exception):
    response = {"Error": {"Code": "NoSuchKey"}}


class FakeS3:
    def __init__(self, page=1000):
        self.objects, self.log, self.page = {}, [], page

    def list_objects_v2(self, Bucket, Prefix="", ContinuationToken=None):
        keys = sorted(k for k in self.objects if k.startswith(Prefix))
        start = int(ContinuationToken or 0)
        r = {"Contents": [{"Key": k, "Size": len(self.objects[k])} for k in keys[start:start + self.page]],
             "IsTruncated": start + self.page < len(keys)}
        if r["IsTruncated"]:
            r["NextContinuationToken"] = str(start + self.page)
        return r

    def upload_file(self, Filename, Bucket, Key, ExtraArgs=None):
        self.objects[Key] = Path(Filename).read_bytes()
        self.log.append(("PUT", Key))

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)
        self.log.append(("DELETE", Key))

    def get_object(self, Bucket, Key):
        self.log.append(("GET", Key))
        if Key not in self.objects:
            raise Missing(Key)
        return {"Body": io.BytesIO(self.objects[Key])}


FILES = {
    "content/bible/kjv/meta.json": b'{"id":"kjv"}',
    "content/bible/kjv/text.json": "In the beginning בראשית\r\n".encode(),
    "content/map/starter/places.json": b"{}",
    "content/bible/README.md": b"loose in a type folder",
    "sources/webster/a.gz": bytes(range(256)) * 100,
    "sources/webster/deep/er/" + "n" * 120 + ".txt": b"a long name",
    "sources/webster/.gitattributes": b"* -text\n",
    "sources/webster/empty": b"",
    "sources/NOTES": b"loose under sources",
}


def write(root, files):
    for rel, data in files.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def contents(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in Path(root).rglob("*") if p.is_file()}


def archive(members, gz=True):
    """members: [(name, bytes) or a prepared TarInfo]."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for m in members:
            if isinstance(m, tarfile.TarInfo):
                tar.addfile(m)
            else:
                info = tarfile.TarInfo(m[0])
                info.size = len(m[1])
                tar.addfile(info, io.BytesIO(m[1]))
    return gzip.compress(out.getvalue(), mtime=0) if gz else out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root, self.dest = base / "repo", base / "dest"
        write(self.root, FILES)
        self.lock_path = self.root / S.LOCK
        self.s3, self.msgs = FakeS3(page=2), []

    def lock(self, **kw):
        return S.lock(self.root, self.lock_path, log=self.msgs.append, **kw)

    def items(self):
        return S.items_of(S.read_lock(self.lock_path))

    def push(self, **kw):
        return S.push(self.s3, self.root, "b", S.read_lock(self.lock_path), log=self.msgs.append, **kw)

    def pull(self, packs=None, **kw):
        return S.pull(self.s3, "b", packs or S.read_lock(self.lock_path), self.dest, log=self.msgs.append, **kw)


class LockTest(Base):
    def test_items(self):
        self.assertEqual([e["path"] for e in S.items_of(self.lock())],
                         ["content/bible", "content/bible/kjv", "content/map/starter", "sources", "sources/webster"])
        self.assertEqual(self.items()[-1]["files"], 4)

    def test_deterministic_with_other_times_and_modes(self):
        self.lock()
        first = self.lock_path.read_bytes()
        for p in self.root.rglob("*"):
            if p.is_file() and p != self.lock_path:
                os.utime(p, (12345, 67890))
                p.chmod(0o755)
        self.lock(repack=True)
        self.assertEqual(self.lock_path.read_bytes(), first)

    def test_check_finds_changed_missing_and_new(self):
        entries = self.lock()
        self.assertEqual(S.check(self.root, entries), [])
        (self.root / "content/bible/kjv/text.json").write_bytes(b"changed")
        (self.root / "content/map/starter/places.json").unlink()
        write(self.root, {"sources/new/x": b"1"})
        found = " | ".join(S.check(self.root, entries))
        for expected in ("content/bible/kjv: differs", "content/map/starter: missing", "sources/new: not in the lock"):
            self.assertIn(expected, found)

    def test_links_are_refused(self):
        os.symlink("/etc/passwd", self.root / "sources/webster/link")
        with self.assertRaises(S.StageError):
            self.lock()

    def test_ignored_junk_is_not_staged(self):
        first = self.lock()
        write(self.root, {"sources/webster/.DS_Store": b"x", "sources/webster/__pycache__/m.pyc": b"x"})
        self.assertEqual(S.check(self.root, first), [])

    def test_dry_run_writes_nothing(self):
        self.lock(dry_run=True)
        self.assertFalse(self.lock_path.exists())

    def test_lock_file_paths_are_validated(self):
        for bad in ("/etc", "content/../x", "scripts", "content/a/b/c", "sources/a/b", "sources/.."):
            with self.assertRaises(S.StageError, msg=bad):
                S.check_item_path(bad)

    def test_lock_and_check_need_no_boto3(self):
        code = ("import sys; sys.modules['boto3'] = None; sys.path.insert(0, sys.argv[1]); import stage; "
                "stage.main(['lock', '--root', sys.argv[2]]); stage.main(['check', '--root', sys.argv[2]])")
        subprocess.run([sys.executable, "-c", code, str(SCRIPTS), str(self.root)], check=True, capture_output=True)


class BucketTest(Base):
    def setUp(self):
        super().setUp()
        self.entries = self.lock()

    def test_round_trip(self):
        self.push()
        self.assertTrue(all(k.startswith("raw/") and k.endswith(".tar.gz") for k in self.s3.objects))
        self.assertEqual(len(self.s3.objects), 1)  # the items are small, so they share one pack
        for p in self.entries:
            self.assertEqual(hashlib.sha256(self.s3.objects[S.object_key(p)]).hexdigest(), p["archive_sha256"])
        self.pull()
        self.assertEqual(contents(self.dest), FILES)  # and no working folder left behind

    def test_present_objects_are_not_uploaded_or_downloaded_again(self):
        self.push()
        self.pull()
        self.s3.log.clear()
        self.assertEqual(self.push(), [])
        self.assertEqual(self.pull(), [])
        self.assertEqual(self.s3.log, [])

    def test_only_the_changed_item_is_uploaded_and_old_objects_stay(self):
        self.push()
        old = set(self.s3.objects)
        (self.root / "content/bible/kjv/text.json").write_bytes(b"new text")
        self.lock()
        self.s3.log.clear()
        self.push()
        self.assertEqual(len(self.s3.log), 1)
        self.assertTrue(old < set(self.s3.objects))

    def test_dry_runs(self):
        self.push(dry_run=True)
        self.assertEqual(self.s3.objects, {})
        self.push()
        self.s3.log.clear()
        self.pull(dry_run=True)
        self.assertEqual(self.s3.log, [])
        self.assertFalse(self.dest.exists())

    def test_push_refuses_files_that_do_not_match_the_lock(self):
        (self.root / "sources/NOTES").write_bytes(b"edited")
        with self.assertRaises(S.StageError):
            self.push()
        self.assertEqual(self.s3.objects, {})

    def test_push_refuses_to_overwrite_an_object_of_the_wrong_size(self):
        key = S.object_key(self.entries[0])
        self.s3.objects[key] = b"half"
        with self.assertRaises(S.StageError):
            self.push()
        self.assertEqual(self.s3.objects[key], b"half")

    def test_checksum_mismatch_writes_nothing(self):
        with mock.patch.object(S, "PACK_SIZE", 1), mock.patch.object(S, "SMALL_PACK", 0):
            self.lock_path.unlink()
            self.entries = self.lock()
        self.push()
        key = S.object_key(self.entries[-1])  # the last one: the earlier items are already downloaded and verified
        data = bytearray(self.s3.objects[key])
        data[-1] ^= 1
        for broken in (bytes(data), self.s3.objects[key] + b"more", self.s3.objects[key][:-5]):
            self.s3.objects[key] = broken
            with self.assertRaisesRegex(S.StageError, "checksum mismatch"):
                self.pull()
            self.assertEqual(contents(self.dest), {})

    def test_missing_object(self):
        self.push()
        del self.s3.objects[S.object_key(self.entries[-1])]
        with self.assertRaisesRegex(S.StageError, "missing on the bucket"):
            self.pull()
        self.assertEqual(contents(self.dest), {})

    def test_tree_hash_mismatch(self):
        self.push()
        entries = copy.deepcopy(self.entries)
        entries[0]["items"][0]["tree_sha256"] = "0" * 64
        with self.assertRaisesRegex(S.StageError, "do not match the lock"):
            self.pull(entries)
        self.assertEqual(contents(self.dest), {})

    def test_differing_local_files_need_force(self):
        self.push()
        write(self.dest, {"sources/webster/a.gz": b"my own work"})
        with self.assertRaisesRegex(S.StageError, "local files differ"):
            self.pull()
        self.assertEqual(contents(self.dest), {"sources/webster/a.gz": b"my own work"})
        self.pull(force=True)
        self.assertEqual(contents(self.dest), FILES)

    def test_extra_local_files_are_kept_and_reported(self):
        self.push()
        write(self.dest, {"sources/webster/mine": b"keep"})
        with self.assertRaisesRegex(S.StageError, "does not match"):
            self.pull()
        self.assertEqual(contents(self.dest), {**FILES, "sources/webster/mine": b"keep"})

    def test_pull_does_not_write_through_a_link(self):
        self.push()
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (self.dest / "sources").mkdir(parents=True)
        os.symlink(outside, self.dest / "sources/webster")
        with self.assertRaisesRegex(S.StageError, "symbolic link"):
            self.pull(force=True)
        self.assertEqual(list(outside.iterdir()), [])


class PackingTest(Base):
    """Small packs (100 bytes), so that the few test files fill several."""

    def setUp(self):
        super().setUp()
        for name, value in (("PACK_SIZE", 100), ("SMALL_PACK", 10)):
            patch = mock.patch.object(S, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def layout(self):
        return {tuple(e["path"] for e in p["items"]): p["archive_sha256"] for p in S.read_lock(self.lock_path)}

    def test_round_trip_over_several_packs(self):
        self.assertGreater(len(self.lock()), 1)
        self.push()
        self.pull()
        self.assertEqual(contents(self.dest), FILES)

    def test_a_large_item_has_its_own_pack(self):
        self.lock()
        self.assertIn(("sources/webster",), self.layout())

    def test_a_new_item_does_not_move_or_change_unchanged_packs(self):
        self.lock()
        before = self.layout()
        write(self.root, {"content/bible/asv/text.json": b"x" * 40})
        self.lock()
        after = self.layout()
        self.assertEqual({k: v for k, v in after.items() if k in before}, before)
        self.assertEqual([k for k in after if k not in before], [("content/bible/asv",)])

    def test_a_removed_item_leaves_its_pack(self):
        self.lock()
        (self.root / "content/map/starter/places.json").unlink()
        self.lock()
        self.assertEqual(S.check(self.root, S.read_lock(self.lock_path)), [])
        self.push()
        self.pull()
        self.assertNotIn("content/map/starter/places.json", contents(self.dest))

    def test_an_old_format_lock_file_is_replaced(self):
        write(self.root, {S.LOCK: b'{"version": 1, "items": []}'})
        with self.assertRaisesRegex(S.StageError, "old format"):
            S.read_lock(self.lock_path)
        self.lock()
        self.assertEqual(S.check(self.root, S.read_lock(self.lock_path)), [])


class PruneTest(Base):
    def setUp(self):
        super().setUp()
        self.lock()
        self.push()
        self.kept = set(self.s3.objects)
        self.old = {"prod/data/a.json": b"1", "stage/data/b.json": b"2", "raw/sources/webster/old.tar.gz": b"3"}
        self.s3.objects.update(self.old)
        self.s3.objects["other/mine"] = b"4"

    def prune(self, *folders, **kw):
        return S.prune(self.s3, "b", list(folders), self.root, self.lock_path, log=self.msgs.append, **kw)

    def test_without_delete_it_only_lists(self):
        before = dict(self.s3.objects)
        self.assertEqual(self.prune("prod", "stage", "raw"), sorted(self.old))
        self.assertEqual(self.s3.objects, before)

    def test_delete_keeps_the_locked_packs_and_other_folders(self):
        self.prune("prod", "stage", "raw", delete=True)
        self.assertEqual(set(self.s3.objects), self.kept | {"other/mine"})

    def test_only_the_named_folder(self):
        self.prune("prod", delete=True)
        self.assertNotIn("prod/data/a.json", self.s3.objects)
        self.assertIn("stage/data/b.json", self.s3.objects)

    def test_refusals(self):
        before = dict(self.s3.objects)
        for folders in ((), ("other",), ("",), ("prod", "raw/")):
            with self.assertRaises(S.StageError):
                self.prune(*folders, delete=True)
        (self.root / "sources/NOTES").write_bytes(b"edited")
        with self.assertRaisesRegex(S.StageError, "match the lock"):
            self.prune("raw", delete=True)
        self.assertEqual(self.s3.objects, before)

    def test_push_stops_at_the_file_limit(self):
        for key in self.kept:
            del self.s3.objects[key]
        with mock.patch.object(S, "MAX_OBJECTS", len(self.s3.objects)):
            with self.assertRaisesRegex(S.StageError, "limit"):
                self.push()
        self.assertFalse(self.kept & set(self.s3.objects))

    def test_keep_leaves_the_old_archives_of_an_item(self):
        self.prune("raw", keep_items=["sources/webster"], delete=True)
        self.assertIn("raw/sources/webster/old.tar.gz", self.s3.objects)
        before = dict(self.s3.objects)
        for folders, keep in ((("prod", "raw"), ["sources/wiktionary"]), (("prod",), ["sources/webster"])):
            with self.assertRaises(S.StageError):
                self.prune(*folders, keep_items=keep, delete=True)
        self.assertEqual(self.s3.objects, before)

    def test_push_over_the_file_limit_only_when_asked_and_never_over_the_size(self):
        for key in self.kept:
            del self.s3.objects[key]
        with mock.patch.object(S, "MAX_OBJECTS", 1):
            with self.assertRaisesRegex(S.StageError, "file limit"):
                self.push()
            with mock.patch.object(S, "MAX_BYTES", 1), self.assertRaisesRegex(S.StageError, "size limit"):
                self.push(over_file_limit=True)
            self.push(over_file_limit=True)
        self.assertLessEqual(self.kept, set(self.s3.objects))

    def test_verify(self):
        S.verify(self.s3, "b", S.read_lock(self.lock_path), log=self.msgs.append)
        key = sorted(self.kept)[0]
        good = self.s3.objects[key]
        for broken in (good[:-1], good[:-1] + bytes([good[-1] ^ 1]), good + b"x", None):
            if broken is None:
                del self.s3.objects[key]
            else:
                self.s3.objects[key] = broken
            with self.assertRaisesRegex(S.StageError, "do not prune"):
                S.verify(self.s3, "b", S.read_lock(self.lock_path), log=self.msgs.append)

    def test_usage(self):
        tops = S.usage(self.s3, "b", log=self.msgs.append)
        self.assertEqual(sorted(tops), ["other/", "prod/", "raw/", "stage/"])


class CommandLineTest(Base):
    """Every command through main(), with its options, against the fake bucket."""

    def run_main(self, *argv, bucket=True):
        args = [*argv, "--root", str(self.root)] + (["--bucket", "b", "--endpoint", "https://example.invalid"] if bucket else [])
        out = io.StringIO()
        with mock.patch.object(S, "make_client", return_value=self.s3), contextlib.redirect_stdout(out):
            S.main(args)
        return out.getvalue()

    def test_every_command(self):
        self.run_main("lock", "--dry-run", bucket=False)
        self.assertFalse(self.lock_path.exists())
        self.run_main("lock", bucket=False)
        self.run_main("lock", "--repack", bucket=False)
        self.run_main("check", bucket=False)
        self.run_main("check", "--into", str(self.root), bucket=False)
        self.run_main("push", "--dry-run")
        self.run_main("push", "--over-file-limit", "--dry-run")
        self.assertEqual(self.s3.objects, {})
        self.run_main("push")
        self.run_main("push", "--over-file-limit")
        self.assertTrue(self.s3.objects)
        self.assertIn("verified", self.run_main("verify"))
        self.assertIn("raw/", self.run_main("usage"))
        self.run_main("pull", "--into", str(self.dest), "--dry-run")
        self.run_main("pull", "--into", str(self.dest))
        self.run_main("pull", "--into", str(self.dest), "--force")
        self.assertEqual(contents(self.dest), FILES)
        self.s3.objects.update({"prod/a": b"1", "raw/sources/webster/old.tar.gz": b"2"})
        self.run_main("prune", "prod", "raw")
        self.assertIn("prod/a", self.s3.objects)
        self.run_main("prune", "prod", "raw", "--keep", "sources/webster", "--delete")
        self.assertNotIn("prod/a", self.s3.objects)
        self.assertIn("raw/sources/webster/old.tar.gz", self.s3.objects)
        self.run_main("prune", "raw", "--delete")
        self.assertNotIn("raw/sources/webster/old.tar.gz", self.s3.objects)


class MaliciousArchiveTest(Base):
    """The archive's hash matches the lock file, so only the unpacking rules stand between it and the disk."""

    def attack(self, data, path="sources/evil"):
        item = {"path": path, "files": 1, "size": 1, "tree_sha256": "0" * 64}
        entry = {"archive_sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "items": [item]}
        self.s3.objects[S.object_key(entry)] = data
        with self.assertRaises(S.StageError) as cm:
            self.pull([entry], force=True)
        self.assertEqual(contents(self.dest), {})
        self.assertFalse((Path(self.tmp.name) / "escaped").exists())
        return str(cm.exception)

    def test_names(self):
        for name in ("/tmp/escaped", "../escaped", "../../../escaped", "a/../../escaped", "a//b", "./a", "a\\..\\b"):
            with self.subTest(name):
                self.assertIn("unsafe archive member", self.attack(archive([("sources/evil/ok", b"1"), (name, b"x")])))
        for name in ("sources/evil/../escaped", "sources/other/x", "sources/x", "content/bible/kjv/x", "sources/evil"):
            with self.subTest(name):
                self.assertIn("unsafe archive member", self.attack(archive([(name, b"x")])))

    def test_links_folders_and_devices(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE, tarfile.CHRTYPE, tarfile.FIFOTYPE):
            info = tarfile.TarInfo("sources/evil/thing")
            info.type, info.linkname = kind, "../../escaped"
            with self.subTest(kind):
                self.assertIn("unsafe archive member", self.attack(archive([info])))

    def test_duplicate_and_file_as_folder(self):
        self.assertIn("twice", self.attack(archive([("sources/evil/a", b"1"), ("sources/evil/a", b"2")])))
        self.assertIn("cannot unpack", self.attack(archive([("sources/evil/a", b"1"), ("sources/evil/a/b", b"2")])))

    def test_loose_item_cannot_make_folders(self):
        self.assertIn("unsafe archive member", self.attack(archive([("content/bible/kjv/text.json", b"x")]), "content/bible"))

    def test_not_an_archive(self):
        self.assertIn("cannot unpack", self.attack(b"not a gzip file"))


if __name__ == "__main__":
    unittest.main()
