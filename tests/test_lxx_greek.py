"""scripts/lxx_greek.py: Brenton's Greek USFX placed as the English Brenton is. Offline, with a made-up file."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lxx_greek  # noqa: E402

USFX = """<?xml version="1.0" encoding="utf-8"?><usfx>
<book id="PSA"><id id="PSA">x</id><toc level="1">T</toc><c id="10" />
<d style="d"><v id="1" />alpha beta<ve /></d>
<p style="p"><v id="2" />gamma<ve /><v id="2a" />delta
 epsilon<ve /></p></book>
<book id="LAM"><p sfm="mt" style="mt">TITLE</p><p sfm="ip" style="ip">Opening words,</p><c id="1" />
<p style="p"><v id="1" />first<ve /></p></book>
<book id="SIR"><p sfm="is" style="is">PROLOG.</p><c id="1" /><p style="p"><v id="1" />a<ve /><v id="1a" />b<ve /><v id="1g" />c<ve /><v id="1h" />poem<ve /></p></book>
</usfx>"""


class PlaceTest(unittest.TestCase):
    def read(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t_usfx.xml"
            f.write_text(USFX, encoding="utf-8")
            return lxx_greek.usfx_verses(f), lxx_greek.to_tagged(f)

    def test_reader_keeps_labels_and_the_opening_of_lamentations_only(self):
        (books, loose), _ = self.read()
        d = dict(books)
        self.assertEqual(d["PSA"], [(10, "1", "alpha beta"), (10, "2", "gamma"), (10, "2a", "delta epsilon")])
        self.assertEqual(d["LAM"], [(1, "1", "Opening words, first")])
        self.assertEqual(loose, [("LAM", 0, "Opening words,")])  # headings (mt, is) are not text outside a verse

    def test_psalm_is_placed_by_the_lxx_table_and_letters_are_joined(self):
        _, (tagged, labels) = self.read()
        books = {b["osisID"]: {c["n"]: {v["n"]: v["t"] for v in c["verses"]} for c in b["chapters"]} for b in tagged["books"]}
        self.assertEqual(books["Ps"][11][1], "alpha beta")      # Greek Psalm 10 is English Psalm 11
        self.assertEqual(books["Ps"][11][2], "gamma delta epsilon")
        self.assertEqual(labels["Ps.11.2"], "10:2–2a")
        self.assertEqual(labels["Ps.11.1"], "10:1")

    def test_sirach_prologue_is_chapter_zero(self):
        _, (tagged, labels) = self.read()
        sir = {c["n"]: [v["t"] for v in c["verses"]] for b in tagged["books"] if b["osisID"] == "Sir" for c in b["chapters"]}
        self.assertEqual(sir[0], ["a", "b", "c"])
        self.assertEqual(sir[1], ["poem"])
        self.assertEqual(labels["Sir.0.3"], "1:1g")


if __name__ == "__main__":
    unittest.main()
