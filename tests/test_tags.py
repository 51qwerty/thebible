import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import tags  # noqa: E402


class RemoveTags(unittest.TestCase):
    def test_numbers_go_and_words_stay(self):
        books = {"Gen": [[[["la", "", "H8064"], ["terre", ".", "H8064"]], "plain verse", None]]}
        tags.remove_tags(books)
        self.assertEqual(books["Gen"][0], [[["la"], ["terre", "."]], "plain verse", None])


if __name__ == "__main__":
    unittest.main()
