"""USX and USFM readers, and the hardened USFX reader (docs/WORK_QUEUE.md IMP-01, IMP-02). Offline: small fixtures built
from the format descriptions; the same verses are written once as USFM and once as USX and must read the same."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import convert  # noqa: E402
import textnotes  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import raw  # noqa: E402

USFM = """\\id JHN - A made-up edition
\\h John
\\toc1 John
\\mt1 John
\\c 1
\\s1 A heading that is not verse text
\\r (\\ref Genesis 1:1|GEN 1:1\\ref*)
\\p
\\v 1 \\w In|strong="G1722"\\w* \\w the beginning|strong="G746"\\w* was the Word,\\f + \\fr 1:1 \\ft a note\\f* and
the Word was with God.
\\q1 \\v 2 He was \\add there\\add* \\nd Lord\\nd*.
\\s1 Another heading
\\p \\v 3-4 \\wj Come and see.\\wj* \\qs Selah\\qs*
\\sp Speaker
\\p \\v 5 After. \\zms |x="1"\\* End.\\x - \\xo 1:5 \\xt Gen 1\\x*
\\c 2
\\p \\v 1 Second chapter\\ca 3\\ca*.
"""

USX = """﻿<?xml version="1.0" encoding="utf-8"?>
<usx version="3.0">
  <book code="JHN" style="id">A made-up edition</book>
  <para style="h">John</para>
  <para style="mt1">John</para>
  <chapter number="1" style="c" sid="JHN 1" />
  <para style="s1">A heading that is not verse text</para>
  <para style="r">(<ref loc="GEN 1:1">Genesis 1:1</ref>)</para>
  <para style="p"><verse number="1" style="v" sid="JHN 1:1" /><char style="w" strong="G1722">In</char> <char style="w" strong="G746">the beginning</char> was the Word,<note style="f" caller="+"><char style="fr">1:1 </char><char style="ft">a note</char></note> and
the Word was with God.<verse eid="JHN 1:1" /></para>
  <para style="q1"><verse number="2" style="v" sid="JHN 1:2" />He was <char style="add">there</char> <char style="nd">Lord</char>.<verse eid="JHN 1:2" /></para>
  <para style="s1">Another heading</para>
  <para style="p"><verse number="3-4" style="v" sid="JHN 1:3-4" /><char style="wj">Come and see.</char> <char style="qs">Selah</char><verse eid="JHN 1:3-4" /></para>
  <para style="sp">Speaker</para>
  <para style="p"><verse number="5" style="v" sid="JHN 1:5" />After. <ms style="zms" x="1" /> End.<note style="x" caller="-"><char style="xo">1:5 </char><char style="xt">Gen 1</char></note><verse eid="JHN 1:5" /></para>
  <chapter eid="JHN 1" />
  <chapter number="2" style="c" sid="JHN 2" />
  <para style="p"><verse number="1" style="v" sid="JHN 2:1" />Second chapter<char style="ca">3</char>.<verse eid="JHN 2:1" /></para>
  <chapter eid="JHN 2" />
</usx>
"""


def write(directory, name, text):
    p = Path(directory) / name
    p.write_text(text, encoding="utf-8")
    return p


def verses(tagged):
    return {(b["osisID"], c["n"], v["n"]): convert.render(v["w"]) if "w" in v else v["t"]
            for b in tagged["books"] for c in b["chapters"] for v in c["verses"]}


class ReaderTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.usfm = write(self.d, "44-JHN.usfm", USFM)
        self.usx = write(self.d, "JHN.usx", USX)

    def test_usfm_keeps_verse_text_and_drops_the_rest(self):
        t, red, info = convert.convert_bible(self.usfm)
        self.assertEqual(info["format"], "usfm")
        self.assertEqual(verses(t), {
            ("John", 1, 1): "In the beginning was the Word, and the Word was with God.",
            ("John", 1, 2): "He was there Lord.",
            ("John", 1, 3): "Come and see. Selah",
            ("John", 1, 5): "After. End.",
            ("John", 2, 1): "Second chapter.",
        })

    def test_usx_reads_the_same_as_usfm(self):
        a = convert.convert_bible(self.usfm)
        b = convert.convert_bible(self.usx)
        self.assertEqual(b[2]["format"], "usx")
        self.assertEqual(verses(a[0]), verses(b[0]))
        self.assertEqual(a[1], b[1])

    def test_words_keep_their_strongs_numbers(self):
        for src in (self.usfm, self.usx):
            v = [v for c in convert.convert_bible(src)[0]["books"][0]["chapters"][0]["verses"] if c["n"] == 1 for v in [c]][0]
            self.assertEqual([t[2] for t in v["w"] if len(t) > 2 and t[2]], ["G1722", "G746"], src.name)

    def test_red_letters_and_a_verse_bridge(self):
        for src in (self.usfm, self.usx):
            t, red, _ = convert.convert_bible(src)
            self.assertEqual(red, {"John.1.3": [[0, 3]]}, src.name)  # "Come and see." of "Come and see. Selah"
            self.assertIn("John.1.3", red)

    def test_bom_is_not_text_and_nfc_warning(self):
        t, _, info = convert.convert_bible(write(self.d, "bom.usfm", "﻿" + USFM))
        self.assertNotIn("﻿", "".join(verses(t).values()))
        self.assertEqual(info["warnings"], [])
        decomposed = USFM.replace("Second", "Sécond")
        _, _, info = convert.convert_bible(write(self.d, "nfd.usfm", decomposed))
        self.assertTrue(any("not in NFC" in w for w in info["warnings"]))
        t = convert.convert_bible(self.d / "nfd.usfm")[0]
        self.assertIn("Sécond", verses(t)[("John", 2, 1)])  # kept as the source has it

    def test_made_up_book_id_stops_the_import(self):
        with self.assertRaises(ValueError):
            convert.convert_bible(write(self.d, "x.usfm", USFM.replace("\\id JHN", "\\id XYZ")))
        with self.assertRaises(ValueError):
            convert.convert_bible(write(self.d, "x.usx", USX.replace('code="JHN"', 'code="XYZ"')))

    def test_front_matter_books_are_ignored_and_repeats_stop(self):
        f = write(self.d, "frt.usfm", "\\id FRT\n\\mt Preface\n\\p Some text\n")
        folder = self.d / "set"
        folder.mkdir()
        for name in ("a.usfm", "b.usfm"):
            (folder / name).write_text(USFM, encoding="utf-8")
        (folder / "00-FRT.usfm").write_text(f.read_text(), encoding="utf-8")
        with self.assertRaises(ValueError):
            convert.convert_bible(folder)
        (folder / "b.usfm").unlink()
        self.assertEqual(len(convert.convert_bible(folder)[0]["books"]), 1)

    def test_zip_and_folder_are_sniffed_and_read(self):
        z = self.d / "bible.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("JHN.usx", USX)
            zf.writestr("__MACOSX/._JHN.usx", "junk")
        self.assertEqual(convert.sniff(z), "usx")
        self.assertEqual(verses(convert.convert_bible(z)[0])[("John", 2, 1)], "Second chapter.")
        self.assertEqual(convert.sniff(self.d), "usx")  # a folder with both kinds: USX is named first
        self.assertEqual(convert.sniff(self.usfm), "usfm")

    def test_unclosed_note_does_not_swallow_the_next_verse(self):
        t = convert.convert_bible(write(self.d, "n.usfm", "\\id JHN\n\\c 1\n\\p\n\\v 1 One\\f + \\ft open note\n\\v 2 Two\n"))[0]
        self.assertEqual(verses(t), {("John", 1, 1): "One", ("John", 1, 2): "Two"})

    def test_text_after_a_verse_end_in_a_continuing_paragraph_stays_in_the_verse(self):
        x = USX.replace('<verse eid="JHN 2:1" /></para>', '</para>\n  <para style="p" vid="JHN 2:1">more.<verse eid="JHN 2:1" /></para>')
        self.assertEqual(verses(convert.convert_bible(write(self.d, "c.usx", x))[0])[("John", 2, 1)], "Second chapter. more.")


USFX = """<?xml version="1.0" encoding="utf-8"?><usfx>
<book id="EZR"><c id="1" /><p><v id="1" />Ezra one<ve /><v id="2" />two<ve /><c id="2" /><v id="1" />Ezra two<ve />
<c id="3" /><v id="1" />Neh one<ve /><c id="4" /><v id="1" />Neh two<ve /></p></book>
<book id="ESG"><c id="1" /><v id="1" />Esther one<ve /></book>
<book id="DAG"><c id="1" /><v id="1" />Daniel one<ve /></book>
</usfx>"""


class UsfxTest(unittest.TestCase):
    def setUp(self):
        self.f = Path(tempfile.mkdtemp()) / "x.usfx.xml"
        self.f.write_text(USFX, encoding="utf-8")

    def books(self, **kw):
        t = convert.convert_bible(self.f, "usfx", kw or None)[0]
        return {b["osisID"]: [len(c["verses"]) for c in b["chapters"]] for b in t["books"]}

    def test_default_reading_is_unchanged(self):
        self.assertEqual(self.books(), {"Ezra": [2, 1, 1, 1], "AddEsth": [1], "DanGr": [1]})

    def test_rename_and_split_are_optional_and_explicit(self):
        got = self.books(rename={"ESG": "Esth", "DAG": "Dan"}, split={"EZR": ["Neh", 3]})
        self.assertEqual(got, {"Ezra": [2, 1], "Neh": [1, 1], "Esth": [1], "Dan": [1]})

    def test_bad_options_and_repeated_or_unknown_books_stop(self):
        for bad in ({"bogus": 1}, {"rename": {"ESG": "Nowhere"}}):
            with self.assertRaises(ValueError):
                convert.convert_bible(self.f, "usfx", bad)
        for xml in (USFX.replace('id="DAG"', 'id="ESG"'), USFX.replace('id="DAG"', 'id="QQQ"')):
            self.f.write_text(xml, encoding="utf-8")
            with self.assertRaises(ValueError):
                convert.convert_bible(self.f, "usfx")

    def test_dropped_elements_leave_the_verses_whole(self):
        xml = ('<usfx><book id="SNG"><c id="1" /><q><v id="1" />One<bdit>(Gen 1:1) </bdit>two.</q><s>Heading</s><p><k>Bride</k><ve /></p>'
               '<q><v id="2" />Three</q><p style="sp">Friends</p><p style="r">Gen 2:2</p><q>four.<ve /></q></book></usfx>')
        self.f.write_text(xml, encoding="utf-8")
        get = lambda opt: list(verses(convert.convert_bible(self.f, "usfx", opt)[0]).values())  # noqa: E731
        self.assertEqual(get({"drop": ["bdit", "s", "k", "p:sp", "p:r"]}), ["One two.", "Three four."])
        self.assertIn("Heading", get(None)[0])  # only a text that asks for it is changed

    def test_checkers_leave_dropped_elements_out_of_italics_and_strongs(self):
        self.f.write_text('<usfx><book id="SNG"><c id="1" /><q><v id="1" />One <add>more</add></q>'
                          '<s><w s="H1">Heading</w><f>A note.</f></s><q><w s="H2">two</w><ve /></q></book></usfx>', encoding="utf-8")
        g = textnotes.Gather({"s"})
        textnotes.usfx(self.f, g)
        found = g.found[("Song", 1, 1)]
        self.assertEqual(textnotes.added_ranges("One more two", found["segments"]), [[1, 2]])
        self.assertEqual(found["f"], ["A note."])  # a footnote on a left-out heading is still shown
        self.assertEqual(raw.read_xml(self.f, "usfx", ["s"]).ids[("Song", 1, 1)], ["H2"])

    def test_usfx_zip_as_downloaded_is_read(self):
        z = self.f.parent / "x_usfx.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("x_usfx.xml", USFX)
            zf.writestr("xmetadata.xml", "<DBLMetadata/>")
            zf.writestr("copr.htm", "<html/>")
        self.assertEqual(convert.sniff(z), "usfx")
        a = convert.convert_bible(z)[0]
        self.assertEqual(a, convert.convert_bible(self.f, "usfx")[0])

    def test_books_option_is_refused_for_other_formats(self):
        with self.assertRaises(ValueError):
            convert.convert_bible(self.f, "osis", {"rename": {}} or None)


if __name__ == "__main__":
    unittest.main()
