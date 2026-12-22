import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sources  # noqa: E402


def make_zip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x_usfx.xml", "<usfx/>")
        z.writestr("copr.htm", "public domain")
    return b.getvalue()


class DownloadRepoTest(unittest.TestCase):
    def setUp(self):
        self.data = make_zip()
        self.reg = {"repos": {"ebible-x": {"url": "https://example.invalid/x_usfx.zip", "download": "x_usfx.zip",
                                           "extract": ["x_usfx.xml", "copr.htm"], "ref": hashlib.sha256(self.data).hexdigest()}}}
        self.tmp = Path(tempfile.mkdtemp())

    def fetch(self, reg):
        resp = mock.Mock()
        resp.read.return_value = self.data
        with mock.patch.object(sources, "RAW", self.tmp), mock.patch("urllib.request.urlopen", return_value=resp):
            sources.fetch_download(reg, "ebible-x")

    def test_keeps_the_zip_as_downloaded_and_unpacks_the_listed_files(self):
        self.fetch(self.reg)
        d = self.tmp / "ebible-x"
        self.assertEqual((d / "x_usfx.zip").read_bytes(), self.data)
        self.assertEqual((d / "x_usfx.xml").read_text(), "<usfx/>")
        self.assertEqual((d / "COMMIT").read_text().strip(), self.reg["repos"]["ebible-x"]["ref"])

    def test_a_different_file_is_refused(self):
        self.reg["repos"]["ebible-x"]["ref"] = "0" * 64
        with self.assertRaises(SystemExit):
            self.fetch(self.reg)

    def test_a_path_in_the_list_is_refused(self):
        self.reg["repos"]["ebible-x"]["extract"] = ["../evil"]
        with self.assertRaises(SystemExit):
            self.fetch(self.reg)

    def test_blob_url_is_the_download_address(self):
        it = {"repo": "ebible-x", "path": "x_usfx.xml", "format": "usfx"}
        self.assertEqual(sources.blob_url(self.reg, it), "https://example.invalid/x_usfx.zip")


if __name__ == "__main__":
    unittest.main()
