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

    def test_chapters_alone(self):
        got = facsimiles.readings(["Matt 27-28 1-2; 29 3"], kjv_counts())
        self.assertEqual(got[27], [("Matt", 1, 0, 2, 0)])
        self.assertEqual(got[29], [("Matt", 3, 0, 3, 0)])

    def test_labels_and_notes(self):
        item = {"labels": {"s": {"2": "as printed"}}, "notes": {"s": {"1-2": " (Greek numbering)"}}}
        self.assertEqual(facsimiles.override(item, "s", 2, {"label": "x"})["label"], "as printed (Greek numbering)")
        self.assertEqual(facsimiles.override(item, "s", 3, {"label": "x"})["label"], "x")

    def test_bad_readings_stop(self):
        for line in ("Matt 1 29.1-2", "Matt 1 1.1-2; 1 1.3-4", "Matt one"):
            with self.assertRaises(SystemExit):
                facsimiles.readings([line], kjv_counts())

    def test_greek_order_of_exodus(self):
        row = facsimiles.entry("s", 1, "i", [("Exod", 36, 14, 37, 2)])
        self.assertEqual(row["ref"], ["Exod.36", "Exod.37", "Exod.38", "Exod.39"])
        self.assertEqual(row["label"], "Exodus 36:14–37:2 (Greek numbering)")


class Pages(unittest.TestCase):
    def test_headings(self):
        got = facsimiles.headings(["1: Gen1 Gen4 _ Gen9 Exod2"], {"3": "Lev1"}, kjv_counts())
        self.assertEqual(got[1], [("Gen", 1, 0, 4, 0)])
        self.assertEqual(got[3], [("Lev", 1, 0, 1, 0)])  # "also" on a page with no heading of its own
        self.assertEqual(got[4], [("Gen", 9, 0, 50, 0), ("Exod", 1, 0, 2, 0)])

    def test_greek_psalm_numbers(self):
        self.assertEqual([facsimiles.english_psalms(n) for n in (8, 9, 10, 113, 115, 147, 151)],
                         [[8], [9, 10], [11], [114, 115], [116], [147], [151]])

    def test_hebrew_codices(self):
        for item in json.loads(facsimiles.CONFIG.read_text(encoding="utf-8"))["items"]:
            for scan, spec in item.get("anchored", {}).items():
                placed = facsimiles.anchored(spec)
                anchors = json.loads((ROOT / spec["anchors"]).read_text(encoding="utf-8"))
                for n, a in anchors.items():  # a reference page is captioned from the chapter read on it
                    book, chapter, verse = a["ref"].split(".")
                    english = facsimiles.org_to_english(book, int(chapter), int(verse))[0]
                    self.assertEqual(placed[int(n)][0][0][:2], english[:2], f"{scan} {n}")
                for n in spec.get("skip", []):
                    self.assertNotIn(n, placed)


class Content(unittest.TestCase):
    def test_content_matches_importer(self):
        for item in json.loads(facsimiles.CONFIG.read_text(encoding="utf-8"))["items"]:
            rows = facsimiles.rows(item)
            have = json.loads((facsimiles.OUT / item["id"] / "images.json").read_text(encoding="utf-8"))
            self.assertEqual(rows, have, item["id"])


if __name__ == "__main__":
    unittest.main()
