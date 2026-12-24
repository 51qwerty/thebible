import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from bundle import PACKED_TARGET, bundle  # noqa: E402


def read(folder, index, rel):
    n, start, length = index["f"][rel]
    return (folder / "_b" / index["b"][n][0]).read_bytes()[start:start + length]


class Bundle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.files = {f"Gen/{c}.json": json.dumps([c] * 50).encode() for c in (1, 2, 10)}
        self.files["s/000.json.gz"] = gzip.compress(b"[1]", mtime=0)
        self.files["s/001.json.gz"] = gzip.compress(b"[2]", mtime=0)
        self.files["big.json.gz"] = bytes(PACKED_TARGET)
        for rel, data in self.files.items():
            p = self.out / "commentary" / "x" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

    def test_every_file_is_kept_byte_for_byte(self):
        item = {"id": "x", "h": "abc"}
        bundle(self.out, [item])
        folder = self.out / "commentary" / "x"
        index = json.loads((folder / "_bundles.json").read_bytes())
        self.assertEqual(item["bundles"], ["commentary"])
        self.assertNotEqual(item["h"], "abc")
        self.assertNotIn("big.json.gz", index["f"])
        self.assertEqual((folder / "big.json.gz").read_bytes(), self.files["big.json.gz"])
        for rel, data in self.files.items():
            if rel in index["f"]:
                self.assertEqual(read(folder, index, rel), data, rel)
                self.assertFalse((folder / rel).exists(), rel)
        self.assertEqual(sorted(index["f"], key=lambda r: index["f"][r][:2])[:3], ["Gen/1.json", "Gen/2.json", "Gen/10.json"])
        self.assertEqual({p.name for p in folder.iterdir()}, {"_b", "_bundles.json", "big.json.gz"})

    def test_a_lone_file_is_left_alone(self):
        p = self.out / "map" / "y" / "places.json"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"{}")
        item = {"id": "y", "h": "abc"}
        bundle(self.out, [item])
        self.assertEqual(item, {"id": "y", "h": "abc"})
        self.assertTrue(p.exists())


if __name__ == "__main__":
    unittest.main()
