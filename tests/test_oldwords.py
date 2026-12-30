"""scripts/oldwords.py: the Oxford list of old King James words, placed in the verses it names."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oldwords  # noqa: E402


class OldWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found, cls.missed = oldwords.build()
        cls.guide = json.loads((ROOT / "content/guide/ccel-oxford-helps/guide.json").read_text(encoding="utf-8"))

    def test_references(self):
        self.assertEqual(oldwords.passages("1 Sam. xvii. 22; Acts xxi. 15."), [("1Sam", 17, 22), ("Acts", 21, 15)])
        self.assertEqual(oldwords.passages("Ex. ii. 5, 6; xxxvii. 1."), [("Exod", 2, 5), ("Exod", 2, 6), ("Exod", 37, 1)])
        self.assertEqual(oldwords.passages("(1) Phil. iii. 20; (2) 1 Pet. i. 15."), [("Phil", 3, 20), ("1Pet", 1, 15)])
        self.assertEqual(oldwords.passages("Num. xvi. 30; Ps. 1 v. 15; Heb. iv. 12."), [("Num", 16, 30), ("Ps", 55, 15), ("Heb", 4, 12)])
        self.assertEqual(oldwords.passages("Matt.xii. 1."), [("Matt", 12, 1)])
        self.assertEqual(oldwords.passages("1 Cor. xiii."), [("1Cor", 13, None)])

    def test_placed(self):
        self.assertEqual(self.found["1Thess.4.15"], [[["prevent"], "Prevent.", "1 Thess. iv. 15.", "Go before; precede."]])
        self.assertEqual(self.found["2Thess.2.7"][0][0], ["let", "letteth"])
        self.assertEqual(self.found["Judg.16.7"][0][0], ["withs"])
        self.assertEqual([r[3] for r in self.found["Acts.2.27"]], ["Hades, place of departed spirits."])

    def test_rows_are_as_the_book_has_them(self):
        cells = {c for p in self.guide["pages"] if p["title"] == oldwords.TITLE for b in p["blocks"] if b[0] == "table" for r in b[1] for c in r}
        for here in self.found.values():
            for _, head, where, text in here:
                self.assertLessEqual({head, where, text}, cells)

    def test_most_are_placed(self):
        self.assertLessEqual(len(self.missed), 11)


if __name__ == "__main__":
    unittest.main()
