import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import articles  # noqa: E402


class References(unittest.TestCase):
    def test_hebrew_numbers_become_english(self):
        self.assertEqual(articles.references([("01900300100002", "")]), ["{Ps.3.1|Ps 3:1}"])  # the title of Psalm 3
        self.assertEqual(articles.references([("01900300200002", "")]), ["{Ps.3.1|Ps 3:1}"])

    def test_repeats_are_counted(self):
        self.assertEqual(articles.references([("04300300100002", ""), ("04300300100004", "")]), ["{John.3.1|John 3:1} ×2"])

    def test_other_numberings_are_labelled_not_linked(self):
        self.assertEqual(articles.references([("L07102600700002", "")]), ["Sir 26:7 (Septuagint numbering)"])


class Marks(unittest.TestCase):
    def test_nested_links_and_emphasis(self):
        text = "{L:vine<SDBH:גֶּפֶן>} |iVitis|i* {A:NIV} {N:001} a*b"
        self.assertEqual(articles.marked(text, {"גֶּפֶן"}), "{>גֶּפֶן|vine} *Vitis* NIV [1] a∗b")

    def test_machine_made_senses_are_left_out(self):
        meaning = ET.fromstring('<LEXMeaning><LEXSenses><LEXSense AIGenerated="true"><DefinitionShort>invented</DefinitionShort>'
                                '<Glosses><Gloss>made</Gloss></Glosses></LEXSense></LEXSenses></LEXMeaning>')
        glosses = []
        lines = articles.meaning_lines(meaning, "1", set(), glosses)
        self.assertEqual(lines, ["## 1", articles.AI_LEFT_OUT])
        self.assertEqual(glosses, [])

    def test_unknown_element_stops_the_import(self):
        with self.assertRaises(SystemExit):
            articles.meaning_lines(ET.fromstring("<LEXMeaning><New>text</New></LEXMeaning>"), "1", set(), [])


if __name__ == "__main__":
    unittest.main()
