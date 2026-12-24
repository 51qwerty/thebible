"""INFRA-01: `via` and `via_url` reach NOTICE.md, the manifest and the build check; items without them are unchanged."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402
import sources  # noqa: E402

OB = {"id": "x", "name": "X", "short": "X", "type": "bible", "lang": "en", "license": "CC BY-SA 4.0", "attribution": "Credit.",
      "source_url": "https://example.org/x", "via": "open.bible", "via_url": "https://open.bible/bibles/x/"}


class Notices(unittest.TestCase):
    def test_via_is_printed_with_its_link(self):
        self.assertEqual(sources.via_note(OB), " Obtained through [open.bible](https://open.bible/bibles/x/).")

    def test_via_without_address_is_still_named(self):
        self.assertEqual(sources.via_note({"via": "open.bible"}), " Obtained through open.bible.")

    def test_item_without_via_is_unchanged(self):
        self.assertEqual(sources.via_note({"id": "kjv"}), "")


class Manifest(unittest.TestCase):
    def test_public_carries_the_fields(self):
        d = build.public(dict(OB, publisher="Biblica", publisher_url="https://www.biblica.com/"))
        for k in ("via", "via_url", "publisher", "publisher_url"):
            self.assertIn(k, d)

    def test_public_without_via_has_no_new_keys(self):
        m = {k: v for k, v in OB.items() if k not in ("via", "via_url")}
        self.assertFalse(set(build.public(m)) & set(build.CREDIT_KEYS))


class Check(unittest.TestCase):
    def errors(self, m):
        build.ERR.clear()
        build.check_credit(m, "t")
        out = list(build.ERR)
        build.ERR.clear()
        return out

    def test_good(self):
        self.assertEqual(self.errors(OB), [])
        self.assertEqual(self.errors({"id": "kjv"}), [])

    def test_via_needs_an_address(self):
        self.assertEqual(len(self.errors({"via": "open.bible"})), 1)
        self.assertEqual(len(self.errors({"via": "open.bible", "via_url": "javascript:x"})), 1)

    def test_publisher_needs_an_address(self):
        self.assertEqual(len(self.errors({"publisher": "Biblica"})), 1)

    def test_address_needs_a_name(self):
        self.assertEqual(len(self.errors({"via_url": "https://open.bible/"})), 1)


if __name__ == "__main__":
    unittest.main()
