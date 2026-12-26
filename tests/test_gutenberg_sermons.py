"""Sermon books from Project Gutenberg (scripts/gutenberg_sermons.py): the reader and the split. Offline fixtures."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import gutenberg_sermons as g  # noqa: E402

HTML = """<html><head><title>T</title></head><body><header class="pg-boilerplate">Licence</header>
<h2>CONTENTS</h2><p>ONE</p>
<h2>SERMON I.</h2><p>The Lapse of Time.</p><p>"Text."\u2014Eccles. ix. 10.</p>
<p><span class="pagenum">p. 2</span>A <i>word</i>*<span class="pagenum">3</span> here.<a href="#footnote1" class="citation">[1]</a></p>
<blockquote><div>Quoted</div></blockquote>
<div class="poetry"><div class="stanza"><div class="line">First</div><div class="line">Second</div></div></div>
<h2>SERMON II.</h2><p>Second Title.</p><p>Body.</p><h2>END OF VOL.</h2><p>Advertisement</p>
<p><a id="footnote1"></a><a class="footnote" href="#citation1">[1]</a> A note.</p></body></html>"""

SPEC = {"id": "x", "levels": [2], "start": "^SERMON", "title": "next", "stop": "^END OF"}


class Reader(unittest.TestCase):
    def test_sermons_keep_the_text_in_order(self):
        first, second = g.convert_book(SPEC, HTML.encode())
        self.assertEqual(first["title"], "The Lapse of Time")
        self.assertEqual(first["osis"], ["Eccl.9.10"])
        self.assertEqual(first["blocks"], [["p", '"Text."\u2014Eccles. ix. 10.'], ["p", "A *word*\u2217 here.[1]"],
                                           ["p", "[1] A note."], ["q", "Quoted"], ["q", "First\nSecond"]])
        self.assertEqual(second["blocks"], [["p", "Body."]])


if __name__ == "__main__":
    unittest.main()
