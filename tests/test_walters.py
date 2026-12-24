import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from walters import passages  # noqa: E402


class Passages(unittest.TestCase):
    def test_forms_in_the_catalogue(self):
        self.assertEqual(passages("Matthew 1:1-3"), ["Matt.1"])
        self.assertEqual(passages("Gospel of Luke (Lūqā), 1:1"), ["Luke.1"])
        self.assertEqual(passages("1 John 1:1-5"), ["1John.1"])
        self.assertEqual(passages("Matthew 1:18-2:1"), ["Matt.1", "Matt.2"])

    def test_opening_of_a_gospel(self):
        self.assertEqual(passages("Opening of Matthew's Gospel"), ["Matt.1"])

    def test_no_chapter_no_passage(self):
        self.assertEqual(passages("Holy Gospel of Jesus Christ, according to St. Luke"), [])
        self.assertEqual(passages("Eusebian canon 2"), [])


if __name__ == "__main__":
    unittest.main()
