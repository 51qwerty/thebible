import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import books  # noqa: E402


class TeiBooks(unittest.TestCase):
    def test_page_numbers_are_left_out_and_footnote_numbers_raised(self):
        text = ("<pre>*** START OF THE PROJECT GUTENBERG EBOOK X ***</pre>"
                '<p>one <span class="tei tei-pb" id="page1">[pg 1]</span> two.<span class=\n"tei tei-noteref">'
                '<span style="x">12</span></span></p><pre>*** END OF THE PROJECT GUTENBERG EBOOK X ***</pre>')
        self.assertEqual(books.html_blocks(text, {"file": "x.html", "tei": True, "sup": True}), [["p", "one two.¹²"]])


if __name__ == "__main__":
    unittest.main()
