import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import books  # noqa: E402

PAGE = ('*** START OF THE BOOK ***</pre>'
        '<p>Text<a href="#f1"\n class="anchor">7</a> goes on.</p>'
        '<table><tr><td>1</td><td><p>First note.</p>\n<p>Second note.</p></td></tr></table>'
        '<p>*** END OF THE BOOK ***</p>')


class ChurchHistoryOptions(unittest.TestCase):
    def test_footnote_link_is_raised_and_cell_paragraphs_keep_their_lines(self):
        b = {"file": "x.htm", "sup": True, "sup_anchor": True, "cell_lines": True, "cell_paragraphs": True}
        blocks = books.html_blocks(PAGE, b)
        self.assertIn(["p", "Text⁷ goes on."], blocks)
        self.assertIn(["table", [["1", "First note.\nSecond note."]]], blocks)

    def test_without_the_options_nothing_changes(self):
        blocks = books.html_blocks(PAGE, {"file": "x.htm", "cell_lines": True})
        self.assertIn(["p", "Text7 goes on."], blocks)
        self.assertIn(["table", [["1", "First note. Second note."]]], blocks)


if __name__ == "__main__":
    unittest.main()
