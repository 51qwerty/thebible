import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import openbible_catalogue as oc

LISTING = """# Open.Bible catalog

## All translations

- [Dutch: Gods Boek](https://open.bible/bibles/gods-boek.md): Belgium — Bible — text — Bible Translation in Dutch (Belgium)
- [Dutch: Gods Boek](https://open.bible/bibles/gods-boek.md): Belgium — Bible — text — Bible Translation in Dutch (Belgium)
- [Ahirani: Drama](https://open.bible/bibles/ahirani-drama.md): India — New Testament — audio — Ahirani

## Abureni

- [Dutch: Gods Boek](https://open.bible/bibles/gods-boek.md): Belgium — Bible — text — again
"""

PAGE = """# Dutch: Gods Boek

> Bible Translation in Dutch (Belgium)

- **Slug:** `gods-boek`
- **Language:** Dutch
- **Scope:** Bible
- **Rights holder:** Operation Mobilization International
- **Publication date:** Thu Mar 13 2025 00:00:00 GMT+0000 (Coordinated Universal Time)
- **Last update:** 2026-07-11T00:30:11.619Z

## Availability

- **Content types:** text
- **Text formats:** USFM, USX, WORD

## Licenses

- [CC-BY-SA](http://creativecommons.org/licenses/by-sa/4.0)
- CC-BY-ND

## Downloads
"""


class Catalogue(unittest.TestCase):
    def test_entries_dedupe_and_stop_at_language_sections(self):
        e = oc.entries(LISTING)
        self.assertEqual([x[0] for x in e], ["gods-boek", "ahirani-drama"])

    def test_parse_page(self):
        p = oc.parse_page(PAGE)
        self.assertEqual(p["license"], "CC-BY-SA + CC-BY-ND")
        self.assertEqual(p["rights_holder"], "Operation Mobilization International")
        self.assertEqual(p["content"], "text")
        self.assertEqual(p["updated"], "2026-07-11")

    def test_proposed_status(self):
        base = {"content": "text", "license": "CC-BY-SA"}
        self.assertEqual(oc.proposed(base), "to add")
        self.assertEqual(oc.proposed({**base, "license": "CC-BY-NC-ND"}), "excluded")
        self.assertEqual(oc.proposed({**base, "license": "CC-BY-SA + CC-BY-ND"}), "mixed")
        self.assertEqual(oc.proposed({**base, "content": "audio"}), "audio")
        self.assertEqual(oc.proposed({**base, "content": "none listed"}), "no download")

    def test_ai_words(self):
        self.assertTrue(oc.AI_WORDS.search("Machine translated"))
        self.assertTrue(oc.AI_WORDS.search("made with AI"))
        self.assertFalse(oc.AI_WORDS.search("Bible Translation in Dutch (Belgium)"))


if __name__ == "__main__":
    unittest.main()
