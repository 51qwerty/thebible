"""scripts/asset_report.py. Run: python3 -m unittest tests.test_asset_report"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import asset_report as A  # noqa: E402


class ReportTest(unittest.TestCase):
    def run_report(self, d):
        out = []
        return A.report(d, out.append), "\n".join(out)

    def test_counts_only_what_is_uploaded(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("a.json", "b.js", ".DS_Store", ".assetsignore", "x.pyc"):
                Path(d, name).write_text("12")
            rc, text = self.run_report(d)
            self.assertEqual(rc, 0)
            self.assertIn("Files: 2 of 20,000", text)

    def test_too_big_or_too_many_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with open(Path(d, "big"), "wb") as f:
                f.truncate(A.MAX_BYTES + 1)
            self.assertEqual(self.run_report(d)[0], 1)
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a").write_text("1"); Path(d, "b").write_text("1")
            old, A.MAX_FILES = A.MAX_FILES, 1
            try:
                self.assertEqual(self.run_report(d)[0], 1)
            finally:
                A.MAX_FILES = old

    def test_empty_folder_fails(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_report(d)[0], 1)


if __name__ == "__main__":
    unittest.main()
