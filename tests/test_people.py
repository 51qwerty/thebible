"""The who's who (scripts/people.py): the committed content matches the pinned source files."""
import contextlib
import gzip
import importlib.util
import io
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "content" / "people" / "theographic"


def load(name):
    return json.loads(gzip.decompress((OUT / name).read_bytes()))


class PeopleTest(unittest.TestCase):
    def test_matches_source(self):
        spec = importlib.util.spec_from_file_location("verify_people", ROOT / "scripts" / "verify" / "people.py")
        mod = importlib.util.module_from_spec(spec)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            spec.loader.exec_module(mod)
            failed = mod.main()
        self.assertFalse(failed, out.getvalue())

    def test_legal_father(self):
        index = load("index.json.gz")
        shard = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))["shard"]
        record = lambda n: load(f"{n // shard:03d}.json.gz")[str(n)]  # noqa: E731
        jesus = next(n for n, row in enumerate(index) if row[1] == "jesus_905")
        father, refs = record(jesus)["lf"]
        self.assertEqual(index[father][1], "joseph_1715")
        self.assertIn("Matt.1.18-Matt.1.25", refs)
        self.assertIn(jesus, record(father)["lc"])


if __name__ == "__main__":
    unittest.main()
