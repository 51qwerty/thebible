"""CCEL-03 to CCEL-07: words and paragraphs survive the commentary, guide and background importers. Offline fixtures."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel  # noqa: E402
import ccel_background  # noqa: E402
import ccel_commentary  # noqa: E402
import ccel_guides  # noqa: E402


def thml(body):
    return f"<ThML><ThML.head/><ThML.body>{body}</ThML.body></ThML>".encode()


def com(ref):
    return f'<scripCom osisRef="Bible:{ref}" passage="x"/>'


class Spaces(unittest.TestCase):
    def test_italics_and_references_keep_the_spaces_at_their_edges(self):
        el = ccel.ET.fromstring('<p><i>are </i>the sons;<scripRef osisRef="Bible:Gen.1.1"> Ge 1:1; </scripRef><scripRef>2</scripRef></p>')
        self.assertEqual(ccel.inline(el, ccel.Ctx()), "*are* the sons; Ge 1:1; 2")


class Commentary(unittest.TestCase):
    def test_marks_place_paragraphs_on_verses(self):
        data = thml(f'<div1 title="Genesis"><p>Before.</p><div2 title="Chapter 1">{com("Gen.1.1")}<p>One, <i>two </i>three.</p>'
                    f'<p>Still one.</p>{com("Gen.1.3")}<p>3-5. Three to five.</p></div2></div1>')
        out, tally = ccel_commentary.convert("jfb", [data])
        entries = out["Gen"]["1"]
        self.assertEqual((entries[0]["kind"], entries[0]["text"]), ("intro", "Before."))
        self.assertEqual((entries[1]["vs"], entries[1]["text"]), (1, "One, *two* three.\n\nStill one."))
        self.assertEqual((entries[2]["vs"], entries[2]["ve"]), (3, 5))

    def test_a_mark_at_the_end_of_a_paragraph_covers_the_next(self):
        data = thml(f'<div1 title="Matthew"><p>Summary.{com("Matt.1.1")}</p><p>1. A.{com("Matt.1.2")}{com("Matt.1.3")}</p><p>2. B.</p></div1>')
        entries = ccel_commentary.convert("pnt", [data])[0]["Matt"]["1"]
        self.assertEqual([(e.get("vs"), e.get("ve"), e["text"]) for e in entries[1:]], [(1, 1, "1. A."), (2, 3, "2. B.")])


class Guide(unittest.TestCase):
    def test_divisions_are_pages_and_lines_are_kept(self):
        data = thml('<div1 title="Catechism"><div2 title="First"><h2>First</h2><p>Question.<br/>Answer.</p></div2></div1>')
        page = ccel_guides.convert("ccel-heidelberg", data)[0]["pages"][0]
        self.assertEqual((page["title"], page["group"]), ("First", "Catechism"))
        self.assertEqual(page["blocks"], [["h", "First"], ["p", "Question.\nAnswer."]])


class Background(unittest.TestCase):
    def test_nodes_keep_notes_and_spaces_and_drop_indexes(self):
        data = thml('<div1 title="Work"><p><i>are </i>the<note><p>A note.</p></note> sons.</p></div1><div1 title="Indexes"><p>x</p></div1>')
        books, _ = ccel_background.convert(data)
        self.assertEqual(books, [("Work", [["p", [["i", ["are "]], "the", ["note", "footnote", [["p", ["A note."]]]], " sons."]]])])


if __name__ == "__main__":
    unittest.main()
