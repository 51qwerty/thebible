import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import books  # noqa: E402


class Books(unittest.TestCase):
    def test_page_numbers_and_licence_are_left_out_and_tables_kept(self):
        page = ("<body><pre>licence\n*** START OF THIS PROJECT GUTENBERG EBOOK X ***\n</pre>"
                "<h2>CHAPTER I.</h2><p>A <i>word</i><span class=\"pagenum\"><a>[Pg 2]</a></span> more.</p>"
                "<table><tr><td>shekel</td><td>20 gerahs</td></tr></table>"
                "<pre>End of the Project Gutenberg EBook of X</pre></body>")
        blocks = books.html_blocks(page, {"file": "x.htm"})
        self.assertEqual(blocks, [["h2", "CHAPTER I."], ["p", "A word more."], ["table", [["shekel", "20 gerahs"]]]])

    def test_contents_title_joins_a_chapter_number_with_its_subject(self):
        pages = books.pages_of([["h2", "CHAPTER II."], ["p", "THE GOSPELS"], ["p", "text"]], {})
        self.assertEqual(pages[0]["title"], "Chapter II. The Gospels")

    def test_every_book_matches_its_raw_file(self):
        run = subprocess.run([sys.executable, str(ROOT / "scripts/verify/books.py")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_content_is_what_the_import_writes(self):
        for order, b in enumerate(books.books(), 10):
            folder = ROOT / "content/guide" / f"book-{b['id']}"
            self.assertEqual(json.loads((folder / "guide.json").read_text(encoding="utf-8")),
                             books.guide_of(b, books.convert(b)), b["id"])


if __name__ == "__main__":
    unittest.main()
