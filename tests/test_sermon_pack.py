"""Round trip: the gzip-packed sermon files decompress to exactly the converted content, and the passage index
agrees with the passages read. Builds only the sermon item, one volume at a time.
    python3 tests/test_sermon_pack.py"""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import checks  # noqa: E402


class Pack(unittest.TestCase):
    def test_round_trip(self):
        meta = json.loads((ROOT / "content/sermon/spurgeon/meta.json").read_text(encoding="utf-8"))
        meta["_dir"] = ROOT / "content/sermon/spurgeon"
        with tempfile.TemporaryDirectory() as tmp:
            build.OUT = Path(tmp) / "data"
            r = build.build_sermon(meta)
            self.assertEqual(checks.sermons(build.OUT / "sermon/spurgeon", meta, r, "sermon/spurgeon"), [])
            # byte level: every packed text decompresses to the JSON of the content record
            first = json.loads((meta["_dir"] / "vol-01.json").read_text(encoding="utf-8"))["sermons"][0]
            packed = json.loads(gzip.decompress((build.OUT / "sermon/spurgeon/s/000.json.gz").read_bytes()))
            self.assertEqual(packed[first["id"]]["blocks"], first["blocks"])
            self.assertEqual(json.dumps(packed[first["id"]]["blocks"], ensure_ascii=False), json.dumps(first["blocks"], ensure_ascii=False))

    def test_places(self):
        self.assertEqual(build.sermon_places(["Rev.14.4", "Ps.23", "Isa.40-Isa.41", "Gen.1.1-Gen.2.3"]),
                         [("Rev", 14, 4, 14, 4), ("Ps", 23, 0, 23, 0), ("Isa", 40, 0, 41, 0), ("Gen", 1, 1, 2, 3)])


if __name__ == "__main__":
    unittest.main()
