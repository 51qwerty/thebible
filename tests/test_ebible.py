"""scripts/ebible.py fetch helper and the independent USX/USFM readers of scripts/verify/raw.py. Offline."""
import collections
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import convert  # noqa: E402
import ebible  # noqa: E402
import raw  # noqa: E402
from test_usx import USFM, USX  # noqa: E402

USFX = ('<?xml version="1.0" encoding="utf-8"?><usfx><book id="GEN"><c id="1" /><p><v id="1" />In the beginning<ve />'
        '<v id="2" />Then<ve /></p></book></usfx>')
META = "<DBLMetadata><identification><name>Test Bible</name><abbreviationLocal>TB</abbreviationLocal><scope>Bible</scope></identification><language><iso>eng</iso></language></DBLMetadata>"


def zip_bytes(**members):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, t in members.items():
            z.writestr(n, t)
    return b.getvalue()


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def opener_for(files):
    seen = []

    def opener(req, timeout=0):
        url = req.full_url
        seen.append((url, req.get_header("User-agent")))
        if url.endswith("/robots.txt"):
            return FakeResponse(b"User-agent: Baiduspider\nDisallow: /\n")
        if url in files:
            return FakeResponse(files[url])
        raise ebible.urllib.error.HTTPError(url, 404, "not found", {}, None)
    opener.seen = seen
    return opener


class FetchTest(unittest.TestCase):
    def args(self, d, **kw):
        ns = dict(id="tst", format="usfx", out=str(d), fragment=str(d / "frag.json"), force=False)
        ns.update(kw)
        return type("A", (), ns)()

    def test_fetch_keeps_the_zip_as_downloaded_and_writes_a_fragment(self):
        data = zip_bytes(**{"tst_usfx.xml": USFX, "tstmetadata.xml": META, "copr.htm": "<html/>"})
        d = Path(tempfile.mkdtemp())
        op = opener_for({"https://ebible.org/Scriptures/tst_usfx.zip": data})
        ebible.cmd_fetch(self.args(d), op)
        self.assertEqual((d / "tst_usfx.zip").read_bytes(), data)
        item = json.loads((d / "frag.json").read_text())["items"][0]
        self.assertEqual(item["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual((item["id"], item["repo"], item["path"], item["format"], item["enabled"]), ("tst", "ebible", "tst_usfx.zip", "usfx", False))
        self.assertEqual((item["name"], item["short"], item["license"]), ("Test Bible", "TB", ""))
        self.assertIn("1 books, 1 chapters and 2 verses", item["note"])
        self.assertTrue(all(agent == "bible-study-catalogue-script" for _, agent in op.seen))

    def test_a_changed_file_is_not_replaced_without_force(self):
        d = Path(tempfile.mkdtemp())
        (d / "tst_usfx.zip").write_bytes(b"old")
        data = zip_bytes(**{"tst_usfx.xml": USFX})
        with self.assertRaises(SystemExit):
            ebible.cmd_fetch(self.args(d), opener_for({"https://ebible.org/Scriptures/tst_usfx.zip": data}))
        self.assertEqual((d / "tst_usfx.zip").read_bytes(), b"old")
        ebible.cmd_fetch(self.args(d, force=True), opener_for({"https://ebible.org/Scriptures/tst_usfx.zip": data}))
        self.assertEqual((d / "tst_usfx.zip").read_bytes(), data)

    def test_unknown_book_code_or_not_a_zip_or_missing_file_stops(self):
        d = Path(tempfile.mkdtemp())
        bad = zip_bytes(**{"tst_usfx.xml": USFX.replace('id="GEN"', 'id="QQQ"')})
        for body in (bad, b"<html>not a zip</html>"):
            with self.assertRaises(SystemExit):
                ebible.cmd_fetch(self.args(d), opener_for({"https://ebible.org/Scriptures/tst_usfx.zip": body}))
        self.assertFalse((d / "tst_usfx.zip").exists())
        with self.assertRaises(Exception):
            ebible.cmd_fetch(self.args(d, id="nothere"), opener_for({}))

    def test_ids_and_formats_are_checked_and_robots_is_obeyed(self):
        for bad in ("../x", "a b", "", "x;y"):
            with self.assertRaises(ValueError):
                ebible.url_for(bad, "usfx")
        with self.assertRaises(ValueError):
            ebible.url_for("tst", "pdf")

        def closed(req, timeout=0):
            return FakeResponse(b"User-agent: *\nDisallow: /Scriptures/\n")
        with self.assertRaises(PermissionError):
            ebible.download("https://ebible.org/Scriptures/tst_usfx.zip", closed)


class RawReaderTest(unittest.TestCase):
    """verify/raw.py reads USX and USFM with its own code; it must agree with convert.py on the fixtures."""

    def check(self, fmt, text, name):
        d = Path(tempfile.mkdtemp())
        src = d / name
        src.write_text(text, encoding="utf-8")
        out = d / "text.json"
        out.write_text(json.dumps(convert.convert_bible(src, fmt)[0], ensure_ascii=False), encoding="utf-8")
        r = {"usx": raw.read_usx, "usfm": raw.read_usfm}[fmt](src)
        return r, raw.compare(r, raw.content_verses(out), {}, collections.Counter())

    def test_both_readers_agree_with_the_importer(self):
        for fmt, text, name in (("usfm", USFM, "JHN.usfm"), ("usx", USX, "JHN.usx")):
            r, faults = self.check(fmt, text, name)
            self.assertEqual(faults, [], fmt)
            self.assertEqual(r.done()[("John", 1, 1)], "In the beginning was the Word, and the Word was with God.")
            self.assertEqual(r.ids[("John", 1, 1)], ["G1722", "G746"])

    def test_a_changed_word_is_a_fault(self):
        d = Path(tempfile.mkdtemp())
        src = d / "JHN.usfm"
        src.write_text(USFM, encoding="utf-8")
        out = d / "t.json"
        out.write_text(json.dumps(convert.convert_bible(src, "usfm")[0]), encoding="utf-8")
        src.write_text(USFM.replace("Second chapter", "Third chapter"), encoding="utf-8")
        faults = raw.compare(raw.read_usfm(src), raw.content_verses(out), {}, collections.Counter())
        self.assertEqual(len(faults), 1)


if __name__ == "__main__":
    unittest.main()
