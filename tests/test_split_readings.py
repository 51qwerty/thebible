import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402


class SplitReadings(unittest.TestCase):
    def run_dump(self, data, limit_kb):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with mock.patch.object(build, "OUT", out), mock.patch.object(build, "SPLIT_READINGS_KB", limit_kb):
                chapters = build.dump_readings(out / "readings", "Rom", data, hashlib.sha1())
            files = {f.relative_to(out / "readings").as_posix(): json.loads(f.read_text(encoding="utf-8")) for f in out.rglob("*.json")}
        return chapters, files

    def test_small_book_stays_one_file(self):
        data = {"1.1": [["A", "λογος"]]}
        self.assertEqual(self.run_dump(data, 1), ([], {"Rom.json": data}))

    def test_large_book_is_split_by_chapter_without_losing_a_reading(self):
        data = {"2.1": [["A", "α" * 600]], "10.3": [["B", "β" * 600]], "2.2": [["C", "γ"]]}
        chapters, files = self.run_dump(data, 1)
        self.assertEqual(chapters, [2, 10])
        self.assertEqual(sorted(files), ["Rom/10.json", "Rom/2.json"])
        self.assertEqual({k: v for f in files.values() for k, v in f.items()}, data)


if __name__ == "__main__":
    unittest.main()
