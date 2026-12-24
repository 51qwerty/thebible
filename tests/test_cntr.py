import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import cntr  # noqa: E402


class Reading(unittest.TestCase):
    def test_damaged_missing_and_supplied(self):
        self.assertEqual(cntr.reading("ι%ν^α^ ~ουκ =θ%ν"), "ι̣[να] [ουκ] θ̣̅ν̅")

    def test_breaks_and_gaps(self):
        self.assertEqual(cntr.reading("\\προ/φητου &5βασι|λευσ"), "προφητου ⋯βασιλευσ")

    def test_corrections(self):
        self.assertEqual(cntr.reading("ο x{} {τουτο} a{ουτοσ} ην"), "ο ⟨first hand: nothing; corrected: τουτο; second hand: ουτοσ⟩ ην")

    def test_empty_verse(self):
        self.assertEqual(cntr.reading("-"), "(verse left out)")
        self.assertEqual(cntr.reading("+~"), "(verse present, no letters recorded)")

    def test_unknown_code_stops(self):
        with self.assertRaises(ValueError):
            cntr.reading("ab@")


if __name__ == "__main__":
    unittest.main()
