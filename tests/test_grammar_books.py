"""Grammar books read as page images (scripts/grammar_books.py): the sections, their pages and the links to them."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import grammar_books  # noqa: E402


class GrammarBooks(unittest.TestCase):
    def test_the_pages_are_what_the_importer_makes(self):
        for b in grammar_books.books():
            with self.subTest(b["id"]):
                stored = json.loads((ROOT / "content/guide" / f"grammar-{b['id']}" / "guide.json").read_text(encoding="utf-8"))
                self.assertEqual(stored, grammar_books.guide_of(b))

    def test_sections_run_in_page_order_under_their_own_ids(self):
        for b in grammar_books.books():
            with self.subTest(b["id"]):
                ids = [s[0] for s in b["sections"]]
                self.assertEqual(len(ids), len(set(ids)))
                pages = [s[3] for s in b["sections"]]
                self.assertEqual(pages, sorted(pages))
                self.assertLessEqual(pages[-1], b["last_page"])

    def test_every_term_and_word_points_at_a_section(self):
        for b in grammar_books.books():
            with self.subTest(b["id"]):
                guide = grammar_books.guide_of(b)
                ids = {p["id"] for p in guide["pages"]}
                for links in [*guide.get("terms", {}).values(), *guide.get("words", {}).values()]:
                    self.assertTrue(links and set(links) <= ids, links)

    def test_every_section_of_gesenius_and_trench_is_there(self):
        by = {b["id"]: b for b in grammar_books.books()}
        gesenius = {s[0] for s in by["gesenius"]["sections"]}
        self.assertTrue({f"s{n:03d}" for n in range(1, 168) if n != 84} <= gesenius)
        self.assertTrue({f"s{n:03d}" for n in range(1, 108)} <= {s[0] for s in by["trench"]["sections"]})


if __name__ == "__main__":
    unittest.main()
