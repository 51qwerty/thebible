"""The typed text of the grammar books (scripts/grammar_text.py): nothing typed is lost or added on the way to a page."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import grammar_books  # noqa: E402
import grammar_text  # noqa: E402


def letters(parts):
    return Counter(c for part in parts for c in part if not c.isspace() and c != "-")


class TypedText(unittest.TestCase):
    def test_the_pages_hold_the_typed_characters_and_no_others(self):
        for b in grammar_books.books():
            pages = grammar_text.typed(b)
            if not pages:
                continue
            with self.subTest(b["id"]):
                guide = json.loads((ROOT / "content/guide" / f"grammar-{b['id']}" / "guide.json").read_text(encoding="utf-8"))
                shown = []
                for page in guide["pages"]:
                    for kind, value in page["blocks"]:
                        shown += [s for s in value if isinstance(s, str)] if kind == "sp" else [value]
                typed = []
                for lines in pages.values():
                    body, notes = grammar_text.split(lines)
                    typed += [ln.removeprefix("¶ ") for ln in body + notes]
                raised = grammar_text.raised([["p", "\n".join(typed)]])[0][1]
                self.assertEqual(letters(shown), letters([raised]))

    def test_every_typed_page_has_its_link(self):
        for b in grammar_books.books():
            pages = grammar_text.typed(b)
            if not pages:
                continue
            with self.subTest(b["id"]):
                guide = grammar_books.guide_of(b)
                linked = {s[1] for p in guide["pages"] for kind, value in p["blocks"] if kind == "sp" for s in value if not isinstance(s, str)}
                for n in pages:
                    self.assertTrue(any(f"_{n:04d}.jp2" in a for a in linked), n)


if __name__ == "__main__":
    unittest.main()
