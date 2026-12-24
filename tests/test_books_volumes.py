import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import books  # noqa: E402


class Volumes(unittest.TestCase):
    def test_each_volume_has_its_own_raw_file(self):
        b = {"id": "x", "title": "X", "volumes": [{"file": "1.htm"}, {"file": "2.txt"}]}
        self.assertEqual([books.raw_path(v).name for v in books.volumes(b)], ["x-1.htm.gz", "x-2.txt.gz"])

    def test_page_numbers_of_every_kind_are_left_out(self):
        page = books.Page()
        page.feed("<p>one<span class='pagenum2'><a>ix</a></span> two</p>")
        page.close()
        page.flush()
        self.assertEqual(page.out, [["p", "one two"]])

    def test_wikitext_keeps_the_words_and_drops_the_markup(self):
        text = "{{header|title=T}}\n=== 1 ===\nRome was [[w:Rome|great]]. ''([[:la:Liber I#I|Latin]])''\n\n===2===\nMore.\n\n[[fr:Annales]]\n"
        self.assertEqual(books.wikitext_blocks(text, {"id": "x", "label": "Book 1"}),
                         [["h2", "Book 1"], ["h4", "1"], ["p", "Rome was great."], ["h4", "2"], ["p", "More."]])

    def test_unknown_wiki_markup_stops(self):
        with self.assertRaises(ValueError):
            books.wikitext_blocks("=== 1 ===\nA {{note|x}}.\n", {"id": "x", "label": "Book 1"})


if __name__ == "__main__":
    unittest.main()
