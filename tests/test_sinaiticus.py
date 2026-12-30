import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sinaiticus  # noqa: E402


def shown(xml):
    return sinaiticus.tidy(sinaiticus.render(ET.fromstring(f"<ab>{xml}</ab>")))


class Reading(unittest.TestCase):
    def test_uncertain_supplied_and_gap(self):
        self.assertEqual(shown('<w>τα<unclear>υ</unclear><supplied>τ</supplied>α</w> <gap unit="chars" extent="2"/>'),
                         "ταυ\u0323[τ]α ⋯")

    def test_abbreviations(self):
        self.assertEqual(shown('<w><abbr type="nomSac"><hi rend="overline">θυ</hi></abbr></w> <w>μω<ex rend="¯">ν</ex></w> <w>μ<ex>ου</ex></w>'),
                         "θ\u0305υ\u0305 μω¯ μ(ου)")

    def test_corrections(self):
        self.assertEqual(shown('<app><rdg type="orig" hand="firsthand"><w/></rdg><rdg type="corr" hand="ca"><w>και</w></rdg></app>'),
                         "⟨first hand: nothing; ca: και⟩")

    def test_a_divided_word_is_whole_and_the_margins_are_left_out(self):
        self.assertEqual(shown('<w>προϲ<note type="hyphen"/>\n<seg type="margin"><ptr/></seg>\n<lb break="no"/>ενεγκειν</w>'),
                         "προϲενεγκειν")
        self.assertEqual(shown('<w>ευρε<lb/>θηϲαν</w><w>απο</w>\n<lb/><w>των</w>'), "ευρεθηϲαν απο των")

    def test_two_words_stay_two_at_a_marked_break(self):
        self.assertEqual(shown('<w n="28">τον</w>\n<lb break="no"/><w n="29">δε</w>'), "τον δε")

    def test_unknown_markup_stops(self):
        with self.assertRaises(ValueError):
            shown("<del>α</del>")

    def test_greek_numbers_become_english(self):
        rows = [("B26", "PS", 22, "1", "ψαλμοϲ"), ("B8", "2ESD", 17, "5", "και")]
        books = sinaiticus.assemble(rows)
        self.assertEqual(books["Ps"][23, 1], [["01 (Greek 22:1)", "ψαλμοϲ"]])
        self.assertEqual(books["Neh"][7, 5], [["01 (Greek 17:5)", "και"]])


if __name__ == "__main__":
    unittest.main()
