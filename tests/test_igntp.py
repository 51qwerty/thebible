import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import igntp  # noqa: E402


def shown(xml):
    return igntp.verse(ET.fromstring(f'<ab xmlns="http://www.tei-c.org/ns/1.0">{xml}</ab>'))


class Reading(unittest.TestCase):
    def test_signs(self):
        self.assertEqual(shown('<w>ε<unclear>κ</unclear></w><w><unclear>τ</unclear><supplied>ου</supplied></w><gap/>'
                               '<w><abbr><hi rend="overline">θυ</hi></abbr></w>'), "εκ\u0323 τ\u0323[ου] ⋯ θ\u0305υ\u0305")

    def test_a_divided_word_is_whole(self):
        self.assertEqual(shown('<w>γαλα\n<lb break="no"/>τιας</w>\n<lb/><w>και</w>'), "γαλατιας και")

    def test_corrections_surplus_and_margin(self):
        self.assertEqual(shown('<app><rdg type="orig" hand="firsthand"><w>ημας</w></rdg>'
                               '<rdg type="corr" hand="corrector"><seg type="margin"><w>υμας</w></seg></rdg></app>'
                               '<seg type="margin"><fw><w>προς</w></fw><pc>&gt;</pc></seg><surplus><w>και</w></surplus>'
                               '<note>not text</note>'),
                         "⟨first hand: ημας; corrector: υμας⟩ {και}")

    def test_a_gap_alone_is_not_listed(self):
        self.assertEqual(shown("<gap/>"), "")

    def test_unknown_markup_stops(self):
        with self.assertRaises(ValueError):
            shown("<del><w>α</w></del>")

    def test_references_and_sigla(self):
        self.assertEqual(igntp.reference("Rom.1.2"), (1, 2))
        self.assertEqual(igntp.reference("B14K3V18"), (3, 18))
        self.assertIsNone(igntp.reference("Gal.inscriptio"))
        self.assertEqual(igntp.siglum("NT_GRC_075S_Gal.xml"), "075S")
        self.assertEqual(igntp.siglum("14_1912.xml"), "1912")


if __name__ == "__main__":
    unittest.main()
