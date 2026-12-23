"""python3 -m unittest discover -s tests -p 'test_*.py'"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import convert  # noqa: E402
import openbible  # noqa: E402

BOOK = ('<usx version="3.0"><book code="PSA" style="id"/><chapter number="3" style="c"/><para style="d">A title</para>'
        '<para style="p"><verse number="1" style="v"/>Words (see <char style="xt">1 Sam 22</char>).'
        '<note style="f" caller="+">a footnote</note></para></usx>')
META = ('<DBLMetadata><publications><publication id="p2" default="true"><structure><content src="release/a/PSA.usx"/>'
        '</structure></publication></publications></DBLMetadata>')


class OpenBible(unittest.TestCase):
    def test_only_open_licences_are_accepted(self):
        self.assertEqual(openbible.licence("Released under Creative Commons Version 4 BY-SA")[0], "CC BY-SA 4.0")
        self.assertEqual(openbible.licence("http://creativecommons.org/licenses/by/4.0")[0], "CC BY 4.0")
        self.assertIsNone(openbible.licence("creativecommons.org/licenses/by-nc-nd/4.0"))
        self.assertIsNone(openbible.licence("Copyright 2023"))

    def test_the_default_publication_and_a_reference_in_the_text(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("metadata.xml", META)
                z.writestr("release/a/PSA.usx", BOOK)
                z.writestr("release/b/PSA.usx", BOOK)  # the same book again: not read
            tagged = convert.convert_bible(path, "usx")[0]
        verse = tagged["books"][0]["chapters"][0]["verses"][0]
        self.assertEqual(verse["t"], "Words (see 1 Sam 22).")

    def test_registered_files_are_the_pinned_ones(self):
        for task in openbible.TASK.values():
            reg = json.loads((ROOT / "config" / "sources.d" / f"{task}.json").read_text(encoding="utf-8"))
            for item in reg["items"]:
                self.assertEqual(item["sha256"], reg["repos"][item["repo"]]["ref"], item["id"])
                self.assertTrue(item["license"].startswith("CC BY") and item["via"] == "open.bible", item["id"])


if __name__ == "__main__":
    unittest.main()
