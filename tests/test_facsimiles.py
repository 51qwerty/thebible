import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import facsimiles  # noqa: E402
from versify import kjv_counts  # noqa: E402


class Captions(unittest.TestCase):
    def test_printed_forms(self):
        self.assertEqual(facsimiles.captions("Gen. x. 8—xi. 7"), [("Gen", 10, 8, 11, 7)])
        self.assertEqual(facsimiles.captions("Amos v. 14-vi. 3."), [("Amos", 5, 14, 6, 3)])

    def test_readings(self):
        got = facsimiles.readings(["Matt 22 1.12-20; 23-24 1.21-2.4; 25 Hos 14.7-9, Amos 1.1-5"], kjv_counts())
        self.assertEqual(got[22], [("Matt", 1, 12, 1, 20)])
        self.assertEqual(got[23], got[24])
        self.assertEqual(got[25], [("Hos", 14, 7, 14, 9), ("Amos", 1, 1, 1, 5)])

    def test_bad_readings_stop(self):
        for line in ("Matt 1 29.1-2", "Matt 1 1.1-2; 1 1.3-4", "Matt one"):
            with self.assertRaises(SystemExit):
                facsimiles.readings([line], kjv_counts())

    def test_greek_order_of_exodus(self):
        row = facsimiles.entry("s", 1, "i", [("Exod", 36, 14, 37, 2)])
        self.assertEqual(row["ref"], ["Exod.36", "Exod.37", "Exod.38", "Exod.39"])
        self.assertEqual(row["label"], "Exodus 36:14–37:2 (Greek numbering)")


class Content(unittest.TestCase):
    def test_content_matches_importer(self):
        for item in json.loads(facsimiles.CONFIG.read_text(encoding="utf-8"))["items"]:
            rows = [facsimiles.entry(*row) for row in facsimiles.scans(item) if row[3]]
            have = json.loads((facsimiles.OUT / item["id"] / "images.json").read_text(encoding="utf-8"))
            self.assertEqual(rows, have, item["id"])


if __name__ == "__main__":
    unittest.main()
