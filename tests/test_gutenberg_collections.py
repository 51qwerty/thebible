import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gutenberg_collections as gc  # noqa: E402

PAGE = """<html><body><h2>Contents</h2><h2>SERMON I.</h2><p>The first title.</p><p>Genesis iii. 15.</p>
<p>Said<a href="#note_1" id="noteref_1">1</a> here.<a href="#tn">\u2666</a></p><div class="tnote"><p>a transcriber's note</p></div>
<h2>INDEX</h2><p>page 5</p>
<dl class="tei tei-list-footnotes"><dt><a id="note_1">1.</a></dt><dd><p>The note.</p><p>Its second paragraph.</p></dd></dl>
</body></html>"""


class Collections(unittest.TestCase):
    def test_entry(self):
        part = {"series": "x", "levels": [2], "start": "^SERMON", "title": "next", "stop": "^INDEX"}
        [e] = gc.entries(part, *gc.read(PAGE.encode()))
        self.assertEqual(e["title"], "The first title")
        self.assertEqual(e["osis"], ["Gen.3.15"])
        self.assertEqual([b[-1] for b in e["blocks"]],
                         ["Genesis iii. 15.", "Said[1] here.", "[1] The note.", "Its second paragraph."])

    def test_roman_numerals_stay_capitals(self):
        self.assertEqual(gc.title_of({}, ("h", 2, "PART II.", []), [])[0], "Part II")


if __name__ == "__main__":
    unittest.main()
