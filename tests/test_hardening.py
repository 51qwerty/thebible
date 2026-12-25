"""The importers take a pinned commit and refuse links and paths that leave their folder; site/_headers is not a file of
the app (Cloudflare does not serve it, so the service worker must not ask for it)."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import asset_report  # noqa: E402
import import_spurgeon  # noqa: E402
import pinned  # noqa: E402

IMPORTERS = {"import_brenton": "brenton", "import_byzantine": "byzantine", "cntr": "cntr", "import_sblgnt_apparatus": "sblgnt-apparatus"}


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class Pinned(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.up, self.to = Path(self.tmp.name, "up"), Path(self.tmp.name, "to")
        self.up.mkdir()
        self.to.mkdir()
        git(self.up, "init", "-q")

    def commit(self):
        git(self.up, "add", "-A")
        git(self.up, "commit", "-qm", "x")
        return git(self.up, "rev-parse", "HEAD")

    def test_the_pinned_commit_not_the_newest(self):
        (self.up / "a").write_text("old")
        sha = self.commit()
        (self.up / "a").write_text("new")
        self.commit()
        pinned.clone(str(self.up), sha, self.to)
        self.assertEqual((self.to / "a").read_text(), "old")

    def test_links_are_refused(self):
        for name, target in (("LICENSE", "/etc/hostname"), ("data", "/etc")):  # a file link and a folder link
            with self.subTest(name), tempfile.TemporaryDirectory() as to:
                (self.up / name).symlink_to(target)
                with self.assertRaises(SystemExit):
                    pinned.clone(str(self.up), self.commit(), to)
                (self.up / name).unlink()

    def test_each_importer_pins_the_commit_of_the_files_we_hold(self):
        for module, folder in IMPORTERS.items():
            with self.subTest(module):
                code = (ROOT / "scripts" / f"{module}.py").read_text(encoding="utf-8")
                self.assertEqual(re.search(r'^COMMIT = "(\w+)"', code, re.M)[1], (ROOT / "sources" / folder / "COMMIT").read_text().strip())
                self.assertNotIn('"clone"', code)


class Paths(unittest.TestCase):
    def test_spurgeon_names(self):
        self.assertTrue(import_spurgeon.inside("volume-1/sermon-1.md"))
        for bad in ("/tmp/x", "../x", "a/../../x"):
            self.assertFalse(import_spurgeon.inside(bad), bad)


class Headers(unittest.TestCase):
    def test_not_part_of_the_app(self):
        self.assertIn("frame-ancestors 'self'", (ROOT / "site" / "_headers").read_text())
        self.assertIn("_headers", asset_report.SKIP_NAMES)
        self.assertIn('"_headers"', (ROOT / "scripts" / "build.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
