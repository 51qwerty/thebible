"""The primer's paragraphs behind the grammar terms (scripts/grammar.py)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import grammar  # noqa: E402


class GrammarTest(unittest.TestCase):
    def test_paragraphs_run_to_the_next_number_or_heading(self):
        guide = {"pages": [{"blocks": [["p", "Before."], ["p", "§ 1. One."], ["p", "More on one."], ["p", "§ 2. Two."], ["h", "Next"], ["p", "Other."]]}]}
        self.assertEqual(grammar.paragraphs(guide), {1: ["§ 1. One.", "More on one."], 2: ["§ 2. Two."]})

    def test_every_term_is_explained_by_the_book(self):
        found = grammar.build()
        self.assertTrue(all(found.values()))
        self.assertIn("The Aorists indicate", found["aorist"][0])


if __name__ == "__main__":
    unittest.main()
