"""Red-letter ranges count words the way the site splits them, and the KJV's marks come from kjv-ob."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from convert import LETTERWORD  # noqa: E402
from kjv_red import transfer, verses, words  # noqa: E402
from web_red import carry  # noqa: E402

BIBLES = ROOT / "content" / "bible"


class Words(unittest.TestCase):
    def test_combining_marks_stay_in_their_word(self):
        # Hindi vowel signs and the virama, a Yoruba tone written as a combining mark, an apostrophe
        self.assertEqual(LETTERWORD.findall("परमेश्वर ने कहा"), ["परमेश्वर", "ने", "कहा"])
        self.assertEqual(LETTERWORD.findall("Ọlọ\u0301run wí pé"), ["Ọlọ\u0301run", "wí", "pé"])
        self.assertEqual(LETTERWORD.findall("God’s 3 sons."), ["God’s", "sons"])

    def test_same_pattern_as_the_site(self):
        js = (ROOT / "site/js/core/text.js").read_text(encoding="utf-8")
        self.assertIn(r"export const WORD = /([\p{L}\p{M}][\p{L}\p{M}’'-]*)/u;", js)

    def test_every_range_is_inside_its_verse(self):
        for red in BIBLES.glob("*/redletter*.json"):
            text = red.parent / ("text.generated.json" if "generated" in red.name else "text.json")
            all_verses = verses(json.loads(text.read_text(encoding="utf-8")))
            tagged = {f"{b['osisID']}.{c['n']}.{v['n']}": len(v["w"])
                      for b in json.loads(text.read_text(encoding="utf-8"))["books"]
                      for c in b["chapters"] if "verses" in c for v in c["verses"] if "w" in v}
            for ref, value in json.loads(red.read_text(encoding="utf-8")).items():
                if value == 1 or ref not in all_verses:
                    continue
                total = tagged.get(ref) or len(words(all_verses[ref]))
                self.assertTrue(all(0 <= a < z <= total for a, z in value), f"{red.parent.name} {ref} {value} of {total}")


class King(unittest.TestCase):
    def test_transfer(self):
        self.assertEqual(transfer([[1, 3]], list("abc"), list("abc")), [[1, 3]])
        self.assertEqual(transfer([[1, 2]], ["he", "seeit"], ["he", "see", "it"]), [[1, 3]])
        self.assertEqual(transfer(1, ["a"], ["b"]), 1)

    def test_sermon_on_the_mount(self):
        red = json.loads((BIBLES / "kjv/redletter.json").read_text(encoding="utf-8"))
        spoken = [(5, range(3, 49)), (6, range(1, 35)), (7, range(1, 28))]
        self.assertEqual([f"Matt.{c}.{v}" for c, vs in spoken for v in vs if f"Matt.{c}.{v}" not in red], [])


class Web(unittest.TestCase):
    def test_carry(self):
        self.assertEqual(carry(1, ["a"], ["b"]), 1)
        self.assertEqual(carry([[1, 3]], list("abc"), list("abc")), [[1, 3]])
        self.assertIsNone(carry([[1, 3]], list("abc"), list("xbc")))


if __name__ == "__main__":
    unittest.main()
