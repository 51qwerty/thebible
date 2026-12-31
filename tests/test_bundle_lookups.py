import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from bundle import LOOKUPS, bundle  # noqa: E402


class Lookups(unittest.TestCase):
    def test_what_a_word_tap_reads_stays_one_file_each(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for folder in [*LOOKUPS, "words"]:
                for name in ("a.json", "b.json"):
                    p = out / folder / "x" / name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(b"{}")
            item = {"id": "x", "h": "abc"}
            bundle(out, [item])
            self.assertEqual(item["bundles"], ["words"])  # the word lists would pass the file limit unbundled
            for folder in LOOKUPS:
                self.assertEqual({p.name for p in (out / folder / "x").iterdir()}, {"a.json", "b.json"}, folder)
            index = json.loads((out / "words" / "x" / "_bundles.json").read_bytes())
            self.assertEqual(sorted(index["f"]), ["a.json", "b.json"])


if __name__ == "__main__":
    unittest.main()
