"""CCEL sermon collections (scripts/ccel_sermons.py): the block reader and the headings. Offline fixtures."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel  # noqa: E402
import ccel_sermons  # noqa: E402

DIV = """<div1 id="x" title="X"><h1>UNDER THE TREE.\u201cI sat down.\u201d\u2014<scripRef>Song of Solomon ii. 3.</scripRef></h1>
<p>One <i>two</i>.<note n="9"><p>A note.</p></note> Three.<note n="10"/></p>
<verse><l>First <i>line</i></l><l>Second</l></verse><argument>A</argument><argument>B</argument></div1>"""


def blocks(xml):
    div = ET.fromstring(xml)
    ccel_sermons.number_notes(div)
    out = []
    ccel_sermons.walk(div, ccel.Ctx(), out)
    return out


class Blocks(unittest.TestCase):
    def test_text_notes_and_verse_keep_their_order(self):
        self.assertEqual(blocks(DIV)[1:], [["p", "One *two*.[1] Three."], ["p", "[1] A note."],
                                           ["q", "First *line*\nSecond"], ["q", "A\nB"]])

    def test_a_text_run_into_a_heading_is_put_on_its_own_line(self):
        head, text = ccel_sermons.split_headings(blocks(DIV))[:2]
        self.assertEqual(head, ["h", 1, "UNDER THE TREE."])
        self.assertEqual(text, ["p", "\u201cI sat down.\u201d\u2014Song of Solomon ii. 3."])

    def test_loose_text_stops_the_import(self):
        with self.assertRaises(ccel.CcelError):
            blocks("<div1>stray<p>x</p></div1>")

    def test_italics_over_two_lines_are_marked_line_by_line(self):
        self.assertEqual(ccel_sermons.per_line("*a\nb*"), "*a*\n*b*")

    def test_capitals_are_reduced_in_headings_only_when_all_capitals(self):
        self.assertEqual(ccel_sermons.titled("THE SIN-BEARER"), "The Sin-Bearer")
        self.assertEqual(ccel_sermons.titled("Walking with God"), "Walking with God")


if __name__ == "__main__":
    unittest.main()
