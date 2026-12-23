"""The book names and left-out-verse marks of the Geneva, Wycliffe, Finnish, Slavonic and Nynorsk files (LANG-07 to LANG-09)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import canon  # noqa: E402
import convert  # noqa: E402


class ScrollmapperMore(unittest.TestCase):
    def test_book_names(self):
        for name, osis in {"III Maccabees": "3Macc", "IV Maccabees": "4Macc", "I Esdras": "1Esd", "II Esdras": "2Esd",
                           "Prayer of Manasses": "PrMan", "Epistle of Jeremiah": "EpJer", "Prayer of Azariah": "PrAzar",
                           "Susanna": "Sus", "Bel and the Dragon": "Bel", "Additional Psalm": "Ps151",
                           "Esther (Greek)": "EsthGr", "Laodiceans": "EpLao", "Esther": "Esth"}.items():
            self.assertEqual(convert.scrollmapper_book(name), osis, name)
        self.assertEqual(canon.APOCRYPHA["EpLao"], "Letter to the Laodiceans")

    def test_placeholder_verses_are_left_out_and_text_is_unchanged(self):
        kept = "Og  Herren [sagde]: «Gå.»"
        data = {"books": [{"name": "Numbers", "chapters": [{"chapter": 5, "verses": [
            {"verse": 1, "text": kept}, {"verse": 2, "text": "[-]"}, {"verse": 3, "text": "[]"}, {"verse": 4, "text": ""}]}]}]}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.json"
            f.write_text(json.dumps(data), encoding="utf-8")
            verses = convert.scrollmapper_to_tagged(f)["books"][0]["chapters"][0]["verses"]
        self.assertEqual([(v["n"], v.get("t") or v["w"][0][0]) for v in verses], [(1, kept)])


if __name__ == "__main__":
    unittest.main()
