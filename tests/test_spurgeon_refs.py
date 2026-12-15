"""python3 -m unittest tests.test_spurgeon_refs  (or: python3 tests/test_spurgeon_refs.py)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from spurgeon_refs import parse_reference as p  # noqa: E402


class Refs(unittest.TestCase):
    def test_single_and_ranges(self):
        self.assertEqual(p("Malachi 3:6"), ["Mal.3.6"])
        self.assertEqual(p("Matthew 8:11-12"), ["Matt.8.11-Matt.8.12"])
        self.assertEqual(p("Genesis 1:1-2:3"), ["Gen.1.1-Gen.2.3"])
        self.assertEqual(p("Psalm 23"), ["Ps.23"])
        self.assertEqual(p("Isaiah 40-41"), ["Isa.40-Isa.41"])

    def test_lists(self):
        self.assertEqual(p("Revelation 14:4,5"), ["Rev.14.4", "Rev.14.5"])
        self.assertEqual(p("Luke 1:46, 47"), ["Luke.1.46", "Luke.1.47"])
        self.assertEqual(p("John 1:1 and John 3:3"), ["John.1.1", "John.3.3"])
        self.assertEqual(p("Isaiah 53:1-12; 54:1"), ["Isa.53.1-Isa.53.12", "Isa.54.1"])

    def test_book_names(self):
        self.assertEqual(p("1 Corinthians 13:1"), ["1Cor.13.1"])
        self.assertEqual(p("I Corinthians 13:1"), ["1Cor.13.1"])
        self.assertEqual(p("2 Chron 5:1"), ["2Chr.5.1"])
        self.assertEqual(p("Song of Solomon 2:1"), ["Song.2.1"])
        self.assertEqual(p("Solomon's Song 2:1"), ["Song.2.1"])
        self.assertEqual(p("Isaiah 53:1"), ["Isa.53.1"])  # not "I" + "saiah"

    def test_single_chapter_books(self):
        self.assertEqual(p("Jude 24,25"), ["Jude.1.24", "Jude.1.25"])
        self.assertEqual(p("Jude 1:24,25"), ["Jude.1.24", "Jude.1.25"])
        self.assertEqual(p("Philemon 1:15"), ["Phlm.1.15"])

    def test_refused_not_guessed(self):
        for text in ("C.H.S.", "", "Title of Psalm 142", "Isaiah 53:1-12; 54-55", "Revelation 4:4; 10, 11",
                     "Psalm 151:1", "John 3:99", "John 3:16-10", "Nowhere 1:1", "John 3:16 and", "by William O'Neill (message five)"):
            self.assertIsNone(p(text), text)


if __name__ == "__main__":
    unittest.main()
