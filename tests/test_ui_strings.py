"""The list of the site's own wording, and the language files made from it (scripts/ui_strings.py)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ui_strings  # noqa: E402


class Collect(unittest.TestCase):
    def of(self, src):
        return list(ui_strings.of_script(src))

    def test_calls(self):
        self.assertEqual(self.of("a(tr('Copy {0}', x), msg(\"It's\"))"), [("Copy {0}", None), ("It's", None)])
        self.assertEqual(self.of("p(...trx('At {0}.', link))"), [("At {0}.", None)])
        self.assertEqual(self.of("trn(n, '{0} verse', '{0} verses', n)"), [("{0} verses", "{0} verse")])
        self.assertEqual(self.of("msgs({ a: 'One', 'b': 'Two', id: 'c' })"), [("One", None), ("Two", None)])

    def test_not_calls(self):
        self.assertEqual(self.of("x.tr('a'); str('b'); tr(name);\n// tr('c')\n"), [])

    def test_value_inside_the_text(self):
        with self.assertRaises(ValueError):
            self.of("tr(`Verse ${n}`)")


class Files(unittest.TestCase):
    def test_list_is_current(self):
        self.assertEqual(ui_strings.LIST.read_text(encoding="utf-8"), ui_strings.dumps(ui_strings.collect()),
                         "run python3 scripts/ui_strings.py")

    def test_languages(self):
        texts = ui_strings.collect()
        for path in sorted((ui_strings.SITE / "i18n").glob("*.json")):
            with self.subTest(path.stem):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["meta"]["language"], path.stem)
                self.assertTrue(data["meta"]["status"])
                self.assertEqual(ui_strings.problems(path.stem, data, texts)[0], [])


if __name__ == "__main__":
    unittest.main()
