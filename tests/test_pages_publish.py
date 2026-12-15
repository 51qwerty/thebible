"""scripts/pages_publish.py against a local bare repository (offline). Run: python3 -m unittest tests.test_pages_publish"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pages_publish as P  # noqa: E402

CSP = "default-src 'self'; script-src 'self'; img-src 'self' data: https:"
PAGE = f'<html><head><meta http-equiv="Content-Security-Policy" content="{CSP}"></head><body></body></html>'


def make_site(root, tag="a"):
    files = {"index.html": PAGE, "admin.html": PAGE, "sw.js": tag, "js/main.js": tag, "data/manifest.json": "{}", "data/shell.json": "{}",
             "data/text/kjv/Gen.json": "big", ".hidden": "x"}
    for rel, text in files.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class AssembleTest(unittest.TestCase):
    def test_only_the_app_is_copied(self):
        with tempfile.TemporaryDirectory() as d:
            site, tree = Path(d, "site"), Path(d, "tree")
            make_site(site); tree.mkdir()
            P.assemble(tree, site, "prod")
            got = sorted(p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file())
            self.assertEqual(got, [".nojekyll", "admin.html", "data/manifest.json", "data/shell.json", "index.html", "js/main.js", "sw.js"])

    def test_csp_gets_the_data_origin(self):
        out = P.allow_data_origin(PAGE, "https://bucket.example")
        self.assertIn("connect-src 'self' https://bucket.example", out)
        self.assertIn("default-src 'self'", out)
        again = P.allow_data_origin('<meta http-equiv="Content-Security-Policy" content="connect-src \'self\'; img-src x">', "https://b.example")
        self.assertIn("connect-src 'self' https://b.example; img-src x", again)
        with self.assertRaises(SystemExit):
            P.allow_data_origin("<html></html>", "https://b.example")

    def test_stage_leaves_prod_alone_and_the_reverse(self):
        with tempfile.TemporaryDirectory() as d:
            site, tree = Path(d, "site"), Path(d, "tree")
            make_site(site, "prod"); tree.mkdir()
            P.assemble(tree, site, "prod", "https://b.example")
            make_site(site, "stage")
            P.assemble(tree, site, "stage", "https://b.example")
            self.assertEqual((tree / "sw.js").read_text(), "prod")
            self.assertEqual((tree / "stage" / "sw.js").read_text(), "stage")
            make_site(site, "prod2")
            (tree / "old.js").write_text("gone")
            P.assemble(tree, site, "prod", "https://b.example")
            self.assertEqual((tree / "sw.js").read_text(), "prod2")
            self.assertFalse((tree / "old.js").exists())
            self.assertEqual((tree / "stage" / "sw.js").read_text(), "stage")
            self.assertIn("https://b.example", (tree / "index.html").read_text())

    def test_incomplete_site_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "site").mkdir(); Path(d, "tree").mkdir()
            with self.assertRaises(SystemExit):
                P.assemble(Path(d, "tree"), Path(d, "site"), "prod")


class PublishTest(unittest.TestCase):
    def test_publish_twice_keeps_one_commit_and_both_environments(self):
        fmt = git("rev-parse", "--show-object-format")
        with tempfile.TemporaryDirectory() as d:
            remote = str(Path(d, "remote.git"))
            git("init", "-q", "--bare", f"--object-format={fmt}", remote)
            site = Path(d, "site")
            make_site(site, "p1")
            P.publish(site, "prod", "https://b.example", remote, log=lambda m: None)
            make_site(site, "s1")
            P.publish(site, "stage", "https://b.example", remote, log=lambda m: None)
            make_site(site, "p2")
            P.publish(site, "prod", "https://b.example", remote, log=lambda m: None)
            self.assertEqual(git("--git-dir", remote, "rev-list", "--count", "gh-pages"), "1")
            show = lambda path: git("--git-dir", remote, "show", f"gh-pages:{path}")  # noqa: E731
            self.assertEqual(show("sw.js"), "p2")
            self.assertEqual(show("stage/sw.js"), "s1")
            self.assertIn("connect-src 'self' https://b.example", show("index.html"))

    def test_dry_run_pushes_nothing(self):
        fmt = git("rev-parse", "--show-object-format")
        with tempfile.TemporaryDirectory() as d:
            remote = str(Path(d, "remote.git"))
            git("init", "-q", "--bare", f"--object-format={fmt}", remote)
            site = Path(d, "site"); make_site(site)
            P.publish(site, "prod", "", remote, dry_run=True, log=lambda m: None)
            self.assertEqual(subprocess.run(["git", "--git-dir", remote, "rev-parse", "--verify", "-q", "gh-pages"], capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
