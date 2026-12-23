"""Psalm titles that a source sets outside the verses are collected for the Bible viewer, and nothing else changes."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import textnotes  # noqa: E402

USFX = """<usfx><book id="PSA"><c id="3"/><p sfm="ms">Book One</p><p sfm="p">A plain title.</p><p sfm="p"><v id="1"/>one<ve/></p>
<c id="4"/><p sfm="p">Another title.
<v id="1"/>two<ve/></p>
<c id="5"/><d><v id="1"/>a title that is verse one<ve/></d></book></usfx>"""


def run(text, reader, **kw):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x"
        f.write_text(text, encoding="utf-8")
        g = textnotes.Gather()
        reader(f, g, **kw)
    return {(c, v): x["t"] for (_, c, v), x in g.found.items() if x["t"]}


class PsalmTitles(unittest.TestCase):
    def test_plain_paragraphs_before_the_first_verse(self):
        self.assertEqual(run(USFX, textnotes.usfx, plain_titles=True), {(3, 1): "A plain title.", (4, 1): "Another title."})
        self.assertEqual(run(USFX, textnotes.usfx), {})  # only for the sources that are known to do this

    def test_scrollmapper_twin(self):
        verse = 'last words. <title type="psalm">A title.</title><chapter eID="x"/>'
        data = {"books": [{"name": "Psalms", "chapters": [{"chapter": 150, "verses": [{"verse": 6, "text": verse}]}]}]}
        self.assertEqual(run(json.dumps(data), textnotes.twin), {(151, 1): "A title."})

    def test_fragment_items_are_found_and_give_titles_only(self):
        found = textnotes.source_of("diodati")
        self.assertEqual((found[1], found[3]), ("usfx", True))
        self.assertFalse(textnotes.source_of("web-ob")[3])

    def test_kjv_titles_come_from_its_own_source(self):
        g = textnotes.Gather()
        g.found[("Ps", 35, 1)] = {"h": [], "f": [], "segments": [], "t": "A Psalm of David."}  # the donor's wording
        textnotes.own_titles(textnotes.ROOT / textnotes.OWN_TITLES["kjv"], g)
        self.assertEqual(g.found[("Ps", 35, 1)]["t"], "Psalm of David.")


if __name__ == "__main__":
    unittest.main()
