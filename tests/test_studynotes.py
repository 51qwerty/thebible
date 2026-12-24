"""python3 -m unittest discover -s tests -p 'test_*.py'"""
import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import studynotes  # noqa: E402


class References(unittest.TestCase):
    def test_table_references(self):
        self.assertEqual(studynotes.places("Gen", "front:intro"), (None, {}))
        self.assertEqual(studynotes.places("Gen", "3:intro"), (3, {}))
        self.assertEqual(studynotes.places("Ps", "3:front"), (3, {"v": 1, "title": 1}))
        self.assertEqual(studynotes.places("Lev", "20:1–2"), (20, {"v": 1, "ve": 2}))
        self.assertEqual(studynotes.places("Ps", "5:1,5:3,5:8, 5:12"), (5, {"v": 1, "also": [3, 8, 12]}))

    def test_numbers_the_kjv_lacks_move(self):
        self.assertEqual(studynotes.places("3John", "1:15"), (1, {"v": 14}))
        self.assertEqual(studynotes.places("Rev", "12:18"), (13, {"v": 1}))
        with self.assertRaises(ValueError):
            studynotes.places("Gen", "1:99")

    def test_tyndale_references(self):
        self.assertEqual(studynotes.osis_ref("Gen.1.1-2.3"), ("Gen", 1, 1, 2, 3))
        self.assertEqual(studynotes.osis_ref("Pr.8.22-31"), ("Prov", 8, 22, 8, 31))
        self.assertEqual(studynotes.link_of("1:3–2:3", "?bref=Gen.1.3-2"), ["1:3–2:3", "Gen.1.3-2.3"])
        self.assertEqual(studynotes.link_of("21", "?bref=Gen.1.21"), ["21", "Gen.1.21"])
        self.assertIsNone(studynotes.link_of("x", "?item=Deut.1"))


class Biblica(unittest.TestCase):
    def test_html_becomes_the_note_markup(self):
        link = studynotes.note_link({"7": ("AD 70", "ad70")})
        source = ('<p><strong>Who?</strong></p><ul><li><p>In <data class="resource-ref" data-content-id="7" '
                  'data-resource-code="BiblicaStudyNotesKeyTerms">AD 70</data></p></li><li><p>See <data class="bible-ref" '
                  'data-start-ref="01001001" data-end-ref="01002003">Genesis 1</data>.</p></li></ul>')
        self.assertEqual(studynotes.markdown(studynotes.markup(source, link)),
                         "**Who?**\n\n* In [AD 70](dict:biblica-terms/ad70)\n* See [Genesis 1](bible:Gen.1.1-2.3).")

    def test_an_unknown_tag_stops_the_import(self):
        with self.assertRaises(ValueError):
            studynotes.markup("<table></table>", lambda a, label: label)


class Comparison(unittest.TestCase):
    def test_only_listed_insertions_are_allowed(self):
        inserted = ["/Yisrael", "(Yahweh)"]
        self.assertTrue(studynotes.same_text("Israel/Yisrael saw the Lord (Yahweh).", "Israel saw the Lord.", inserted))
        self.assertFalse(studynotes.same_text("Israel saw the LORD.", "Israel saw the Lord.", inserted))
        self.assertFalse(studynotes.same_text("Israel/Judah saw.", "Israel saw.", inserted))


class Content(unittest.TestCase):
    def test_content_matches_the_sources(self):
        spec = importlib.util.spec_from_file_location("audit_notes", ROOT / "scripts" / "verify" / "notes.py")
        mod = importlib.util.module_from_spec(spec)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            spec.loader.exec_module(mod)
            failed = mod.main()
        self.assertEqual(failed, 0, out.getvalue())
        self.assertIn("97,037 translation notes, 16,923 study notes, 233 articles", out.getvalue())

    def test_licences_are_recorded(self):
        for item in ("uw-notes", "uw-academy", "tyndale-notes", "biblica-notes"):
            meta = json.loads((ROOT / "content" / "notes" / item / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["license"], "CC BY-SA 4.0")
            self.assertTrue(meta["attribution"] and meta["commit"])


if __name__ == "__main__":
    unittest.main()
