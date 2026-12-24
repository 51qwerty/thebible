"""Smith's corrected references (scripts/sword.py) and the text CCEL restored inside <added> (scripts/ccel.py)."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel  # noqa: E402
import sword  # noqa: E402


class Errata(unittest.TestCase):
    def test_printed_reference_stays_and_the_correction_is_linked(self):
        entries = [{"word": "Lydia", "definition": "at Philippi. ({Acts.18.14|Acts 18:14,15}) also"}]
        sword.errata(entries, [["Lydia", "Acts", "18:14,15", "16:14,15"]])
        self.assertEqual(entries[0]["definition"],
                         "at Philippi. (Acts 18:14,15 [corrected: {Acts.16.14|16:14,15}]) also")


class Restored(unittest.TestCase):
    def text(self, xml):
        return ccel.inline(ET.fromstring(xml), ccel.Ctx())

    def test_quotation_mark_is_kept(self):
        self.assertEqual(self.text("<p>moment. <added>\u201d </added> (P. 29.)</p>"), "moment. \u201d (P. 29.)")

    def test_remark_of_the_editors_is_left_out(self):
        self.assertEqual(self.text("<p>Exodus, <added> [Ex 19:16] </added> though</p>"), "Exodus, though")


if __name__ == "__main__":
    unittest.main()
