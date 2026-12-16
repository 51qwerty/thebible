"""The Calvin and Rashi importers on small made-up inputs."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import calvin  # noqa: E402
import rashi  # noqa: E402


class Rashi(unittest.TestCase):
    def test_footnote_moves_after_its_comment(self):
        parts = rashi.comment('<b>A word.</b> Meaning<sup class="footnote-marker">1</sup><i class="footnote">See <i>there</i>.</i> this.')
        self.assertEqual(parts, ["*A word.* Meaning[1] this.", "Note 1. See *there*."])

    def test_hebrew_numbers_become_english(self):
        chapters = [[[]]] * 50 + [[[], [], ["a"]]]  # Psalm 51:3 in Hebrew is 51:1 in English
        entries, moved, lost = rashi.convert("Ps", chapters)
        self.assertEqual(entries["51"], [{"vs": 1, "ve": 1, "text": "a", "title": "Hebrew 51:3"}])
        self.assertEqual((moved, lost), (1, []))


class Calvin(unittest.TestCase):
    def test_line_ends_and_page_breaks_do_not_split_a_paragraph(self):
        p = ET.fromstring('<p xmlns="http://www.tei-c.org/ns/1.0">chosen to\n<pb n="2"/>\ndeliuer the do<g ref="char:EOLhyphen"/>'
                          'ctrine <note>Acts 2.</note>ſo</p>')
        self.assertEqual(calvin.block(p), ("chosen to deliuer the doctrine so", ["Acts 2."]))

    def test_comment_starts_at_its_verse(self):
        book = calvin.Book("Rom", [])
        book.chapter(3)
        book.quote([1, 2], "1 What 2 Much")
        book.comment(None, "Paul")
        book.comment(2, "2 Much euery way")
        entries = book.finish([])["3"]
        self.assertEqual([(e["vs"], e["ve"]) for e in entries], [(1, 2), (1, 1), (2, 2)])


if __name__ == "__main__":
    unittest.main()
