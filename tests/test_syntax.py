"""The import of word meanings, references and sentence trees (scripts/syntax.py). Runs offline on small examples."""
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import syntax  # noqa: E402


class SyntaxTest(unittest.TestCase):
    def test_place(self):
        self.assertEqual(syntax.place("010010010012"), ("Gen", 1, 1, 1))
        self.assertEqual(syntax.place("n40001001002"), ("Matt", 1, 1, 2))

    def test_letters_ignore_points_and_accents(self):
        self.assertEqual(syntax.letters("בְּרֵאשִׁ֖ית"), "בראשית")
        self.assertEqual(syntax.letters("Λόγος,"), "λογοσ")

    def test_a_name_of_two_words_is_two_words_of_the_text(self):
        part = {"id": "010040220061", "text": "תּ֣וּבַל קַ֔יִן", "gloss": "Tubal-cain", "subject": [], "refers": []}
        first, second = syntax.pieces([part])
        self.assertEqual((first[0]["gloss"], second[0]["gloss"]), ("Tubal-cain", ""))
        self.assertEqual(len(syntax.pieces([{**part, "text": "עַל־"}])), 1)  # a joining stroke at the end is no second word

    def test_fold_keeps_roles_and_clauses(self):
        tree = ET.fromstring('<Node Cat="S"><Node Cat="CL"><Node Cat="V"><Node Cat="vp"><Node Cat="verb" morphId="1"/></Node></Node>'
                             '<Node Cat="S"><Node Cat="np"><Node Cat="art" morphId="2"/><Node Cat="noun" morphId="0"/></Node></Node>'
                             '<Node Cat="O"><Node Cat="CL"><Node Cat="V"><Node Cat="verb" morphId="3"/></Node></Node></Node></Node></Node>')
        out = syntax.fold(tree, lambda n: int(n.get("morphId")))
        self.assertEqual(out, ["S", ["CL", ["V", 1], ["S", 2, 0], ["O", ["CL", ["V", 3]]]]])
        self.assertEqual(syntax.ordered(out)[0], ["S", ["CL", ["S", 0, 2], ["V", 1], ["O", ["CL", ["V", 3]]]]])

    def test_nothing_of_the_permission_only_fields(self):
        for f in (ROOT / "content" / "syntax").glob("*/meta.json"):
            m = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(m["license"], "CC BY 4.0")
        source = (ROOT / "scripts" / "syntax.py").read_text(encoding="utf-8").split('"""', 2)[2]
        for field in ("LexDomain", "LN", "SenseNumber", "sdbh"):
            self.assertNotIn(f'"{field}"', source)


if __name__ == "__main__":
    unittest.main()
