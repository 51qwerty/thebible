import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from lang_rules import fold  # noqa: E402

ALLAH = "\u0627\u0644\u0644\u0647"


class ArabicFold(unittest.TestCase):
    def test_allah_in_any_written_form(self):
        for form in ("\u0671\u0644\u0644\u064e\u0651\u0647\u064f", "\u0671\u0644\u0644\u0651\u064e\u0647\u064f", "\u0627\u0644\u0644\u0651\u0670\u0647",
                     "\u0627\u0644\u0644\u0640\u0647", ALLAH):
            self.assertEqual(fold(form, "ar"), ALLAH, form)

    def test_marks_in_either_order_are_one_word(self):
        a, b = "\u0644\u064e\u0651", "\u0644\u0651\u064e"  # fatha then shadda, and the canonical shadda then fatha
        self.assertNotEqual(a, b)
        self.assertEqual(unicodedata.normalize("NFC", a), unicodedata.normalize("NFC", b))
        self.assertEqual(fold(a, "ar"), fold(b, "ar"))

    def test_hamza_on_alef(self):
        self.assertEqual(fold("\u0623\u064e\u0628\u0652", "ar"), "\u0627\u0628")

    def test_other_languages_unchanged(self):
        self.assertEqual(fold("\u0671", "en"), unicodedata.normalize("NFC", "\u0671"))


if __name__ == "__main__":
    unittest.main()
