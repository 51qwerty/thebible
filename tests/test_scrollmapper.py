import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import convert  # noqa: E402

DANISH = ROOT / "sources" / "scrollmapper" / "sources" / "da" / "DaOT1871NT1907" / "DaOT1871NT1907.json"


def write(books):
    f = Path(tempfile.mkdtemp()) / "x.json"
    f.write_text(json.dumps({"books": books}), encoding="utf-8")
    return f


def book(name, *verses):
    return {"name": name, "chapters": [{"chapter": 1, "verses": [{"verse": i + 1, "text": t} for i, t in enumerate(verses)]}]}


class ScrollmapperTest(unittest.TestCase):
    def test_book_names(self):
        for name, osis in (("Genesis", "Gen"), ("I Samuel", "1Sam"), ("II Kings", "2Kgs"), ("III John", "3John"),
                           ("Song of Solomon", "Song"), ("Revelation of John", "Rev"), ("Psalms", "Ps"), ("John", "John"), ("I John", "1John")):
            self.assertEqual(convert.scrollmapper_book(name), osis, name)
        for name, osis in (("Tobit", "Tob"), ("Judith", "Jdt"), ("Wisdom", "Wis"), ("Sirach", "Sir"), ("Baruch", "Bar"),
                           ("I Maccabees", "1Macc"), ("II Maccabees", "2Macc")):
            self.assertEqual(convert.scrollmapper_book(name), osis, name)
        self.assertEqual(convert.scrollmapper_book("III Maccabees"), "3Macc")
        self.assertIsNone(convert.scrollmapper_book("Enoch"))

    def test_text_is_kept_with_its_brackets_and_empty_verses_are_left_out(self):
        t = convert.scrollmapper_to_tagged(write([book("Genesis", "Og [for hine] sagde", "", "(tre)")]))
        verses = t["books"][0]["chapters"][0]["verses"]
        self.assertEqual([(v["n"], v["t"]) for v in verses], [(1, "Og [for hine] sagde"), (3, "(tre)")])

    def test_unknown_or_repeated_books_and_verses_are_errors(self):
        with self.assertRaises(ValueError):
            convert.scrollmapper_to_tagged(write([book("Enoch", "x")]))
        with self.assertRaises(ValueError):
            convert.scrollmapper_to_tagged(write([book("Genesis", "x"), book("Genesis", "y")]))
        bad = book("Genesis", "x")
        bad["chapters"][0]["verses"].append({"verse": 1, "text": "y"})
        with self.assertRaises(ValueError):
            convert.scrollmapper_to_tagged(write([bad]))

    @unittest.skipUnless(DANISH.exists(), "sources/ does not have the Danish file")
    def test_danish_1871(self):
        self.assertEqual(hashlib.sha256(DANISH.read_bytes()).hexdigest(), "f2321426df4d6a82cd90947fcde3651e31a9cdb47828df1b6444609290e79de8")
        t = convert.scrollmapper_to_tagged(DANISH)
        self.assertEqual(len(t["books"]), 66)
        self.assertEqual([b["osisID"] for b in t["books"]], convert.ORDER[:66])
        self.assertEqual(sum(len(c["verses"]) for b in t["books"] for c in b["chapters"]), 31063)

    def test_crampon_deuterocanon_is_kept_in_the_files_order(self):
        t = convert.scrollmapper_to_tagged(write([book("Genesis", "a"), book("Tobit", "b"), book("Esther", "c"), book("II Maccabees", "d"), book("Sirach", "e")]))
        self.assertEqual([b["osisID"] for b in t["books"]], ["Gen", "Esth", "Tob", "Sir", "2Macc"])

    def test_french_files(self):
        base = ROOT / "sources" / "scrollmapper" / "sources" / "fr"
        for name, sha, books, verses in (
                ("FreCrampon", "38d366ec4f99fb576694a11412f1ac746032482e3477f5acd863f516eb7c2118", 73, 35486),
                ("FreBDM1744", "f86c5a7902b579d159629474a6f451c28cf361728d718e59b5be94b9e6f8a49c", 66, 31166),
                ("FreSynodale1921", "14e222695d216d2bccd121dd31b7bb9480e34043e8948cac142f577f856ab593", 28, 10418)):
            f = base / name / (name + ".json")
            if not f.exists():
                self.skipTest(f"sources/ does not have {name}")
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), sha)
            t = convert.scrollmapper_to_tagged(f)
            self.assertEqual((len(t["books"]), sum(len(c["verses"]) for b in t["books"] for c in b["chapters"])), (books, verses), name)


if __name__ == "__main__":
    unittest.main()
