import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel  # noqa: E402
import ccel_books  # noqa: E402


def thml(body):
    return f"<ThML><ThML.body>{body}</ThML.body></ThML>".encode("utf-8")


class CcelBooks(unittest.TestCase):
    def test_words_before_a_first_block_are_kept(self):
        li = ET.fromstring("<li>Chap. I.<ul><li>The Leper</li></ul></li>")
        self.assertEqual(ccel.blocks(li, ccel.Ctx()), ["Chap. I.", "\u2022 The Leper"])

    def test_a_note_inside_a_note_keeps_its_own_number(self):
        p = ET.fromstring('<p>Word<note n="1"><p>outer<note n="2"><p>inner</p></note></p></note></p>')
        out = ccel.blocks(p, ccel.Ctx())
        self.assertTrue(out[1].startswith("[1] outer"))
        self.assertEqual(out[2], "[2] inner")

    def test_a_book_is_plain_and_keeps_lines_of_verse(self):
        data = thml('<div1 title="Title Page."><p>no</p></div1><div1 title="One"><p><i>A</i> * word</p>'
                    "<verse><l>first</l><l>second</l></verse></div1>")
        guide, dropped = ccel_books.convert_book("ccel-torrey-pray", data)
        self.assertEqual(guide["pages"][0]["blocks"], [["p", "A * word"], ["p", "first\nsecond"]])
        self.assertEqual(dropped, ["Title Page"])

    def test_a_sermon_is_placed_by_the_passage_the_file_marks(self):
        data = thml('<div1 title="THE DOOR"><scripCom osisRef="Bible:John.10.9" passage="John 10:9"/><p>I am the door.</p></div1>')
        sermon, = ccel_books.convert_sermons("edwards-sermons", data)
        self.assertEqual((sermon["title"], sermon["ref"], sermon["osis"]), ("The Door", "John 10:9", ["John.10.9"]))


if __name__ == "__main__":
    unittest.main()
