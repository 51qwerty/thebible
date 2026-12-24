import gzip
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import lsj  # noqa: E402
from lang_rules import fold  # noqa: E402


class Beta(unittest.TestCase):
    def test_words(self):
        for code, greek in {"lo/gos": "λόγος", "*)aqhnai/wn": "Ἀθηναίων", "*(/omhron": "Ὅμηρον", "tw=|d'": "τῷδ’", "ei)s": "εἰς",
                            "ai)gupti/ois": "αἰγυπτίοις", "yuxh/": "ψυχή", "a)lla\\": "ἀλλὰ", "ui(o/s": "υἱός", "*s": "Σ"}.items():
            self.assertEqual(lsj.beta(code), greek, code)

    def test_sigma(self):
        self.assertEqual(lsj.beta("sofi/a sofo\\s"), "σοφία σοφὸς")  # medial before a letter, final otherwise
        self.assertEqual(lsj.beta("s1 s2 s3"), "σ ς ϲ")

    def test_length_marks_and_unknown_characters_pass_through(self):
        self.assertEqual(lsj.beta("a_ a^"), "ᾱ ᾰ")
        self.assertEqual(lsj.beta("12.3 [x] ī´"), "12.3 [χ] ī´")  # numerals, brackets and accented Latin letters stay
        self.assertEqual(lsj.beta("o<*>ri/ganon"), "ο<*>ρίγανον")  # a * that capitalises nothing stays


class Fold(unittest.TestCase):
    def test_one_key_for_every_spelling(self):
        keys = {fold(w, "grc") for w in ("λόγος", "Λόγος", "λόγοσ", "λογος", "ΛΌΓΟΣ", "λόγοϲ")}
        self.assertEqual(keys, {"λογοσ"})

    def test_other_languages_unchanged(self):
        self.assertEqual(fold("ς", "en"), "ς")


XML = """<TEI.2><text><body>
<entryFree id="n1" key="lo/gos" type="main"><orth lang="greek">lo/gos</orth>, <orth lang="greek">o(</orth>, word
 <sense n="I" level="1"><tr>account</tr>, <foreign lang="greek">lo/gon</foreign> <bibl><author>Hdt.</author> <biblScope>3.142</biblScope></bibl></sense>
 <sense n="2" level="2"><hi rend="ital">speech</hi> 2*2 {x}</sense></entryFree>
<entryFree id="n2" key="lo/gos1" type="gloss"><orth lang="greek">lo/gos</orth> note</entryFree>
</body></text></TEI.2>"""


class Entries(unittest.TestCase):
    def test_entry_text(self):
        first = ET.fromstring(XML).findall(".//entryFree")[0]
        text = lsj.lines(lsj.render(first))
        self.assertEqual(text, "λόγος, ὁ, word\nI. *account*, λόγον Hdt. 3.142\n2. *speech* 2∗2 (x)")

    def test_every_entry_is_kept_and_a_homograph_number_is_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "a.xml.gz").write_bytes(gzip.compress(XML.encode()))
            import hashlib
            (tmp / "lsj.json").write_text(json.dumps({"a.xml": hashlib.sha256(XML.encode()).hexdigest()}))
            with mock.patch.object(lsj, "RAW", tmp), mock.patch.object(lsj, "PINS", tmp / "lsj.json"), mock.patch.object(lsj, "XML", ["a.xml"]):
                found, per_file = lsj.entries()
        self.assertEqual(per_file, {"a.xml": 2})
        self.assertEqual([h for h, _ in found], ["λόγος", "λόγος"])

    def test_a_changed_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "a.xml.gz").write_bytes(gzip.compress(b"<x/>"))
            (tmp / "lsj.json").write_text(json.dumps({"a.xml": "0" * 64}))
            with mock.patch.object(lsj, "RAW", tmp), mock.patch.object(lsj, "PINS", tmp / "lsj.json"):
                with self.assertRaises(SystemExit):
                    lsj.read("a.xml")


if __name__ == "__main__":
    unittest.main()
