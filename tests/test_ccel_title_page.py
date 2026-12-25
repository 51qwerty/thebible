import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel_commentary  # noqa: E402


class CcelOwnDivisions(unittest.TestCase):
    def test_a_title_page_that_wraps_the_book_is_kept(self):
        wrapper = ET.fromstring('<div1 title="Title Page"><div2 title="Title Page."/><div2 title="Preface."/></div1>')
        plain = ET.fromstring('<div1 title="Title Page"><p>Volume 1</p></div1>')
        self.assertFalse(ccel_commentary.own_division(wrapper))
        self.assertTrue(ccel_commentary.own_division(plain))
        self.assertTrue(ccel_commentary.own_division(ET.fromstring('<div1 title="Indexes"/>')))
        self.assertFalse(ccel_commentary.own_division(ET.fromstring('<div1 title="Subject Index"/>')))


if __name__ == "__main__":
    unittest.main()
