"""Books read from page images (scripts/scans.py): what is shown against what the software read."""
import collections
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import scans  # noqa: E402


def word(text, conf=96, x=100, y=100):
    return [text, conf, x, y, 20 * len(text), 30]


def letters(text):
    return collections.Counter(re.sub(r"[^A-Za-z0-9]", "", text.replace("[?]", "")))


class Readings(unittest.TestCase):
    def test_a_disputed_unsure_word_is_marked_and_not_changed(self):
        leaf = {"lines": [[word("tne", 40), word("house", 96)]], "second": ["the", "house"]}
        self.assertEqual([scans.shown(w) for w in scans.readings(leaf)[0]], ["tne [?]", "house"])

    def test_one_for_i_takes_the_second_reading(self):
        leaf = {"lines": [[word("1s"), word("1", 96), word("1647")]], "second": ["is", "I", "1647"]}
        self.assertEqual([w["t"] for w in scans.readings(leaf)[0]], ["is", "1", "1647"])


class Books(unittest.TestCase):
    def test_the_pages_are_what_the_importer_makes(self):
        for b in scans.books():
            with self.subTest(b["id"]):
                stored = json.loads((ROOT / "content/guide" / f"scan-{b['id']}" / "guide.json").read_text(encoding="utf-8"))
                self.assertEqual(stored, json.loads(json.dumps(scans.guide_of(b, scans.convert(b)))))

    def test_nearly_every_character_read_is_shown_and_none_is_added(self):
        for b in scans.books():
            with self.subTest(b["id"]):
                shown = collections.Counter()
                for page in scans.convert(b):
                    for kind, value in page["blocks"]:
                        shown += letters("".join(v for v in value if isinstance(v, str)) if kind == "sp" else value)
                read = collections.Counter()
                for leaf in scans.raw(b)["leaves"]:
                    if leaf["leaf"] in b.get("image_only", ()) or leaf["leaf"] in b.get("skip", ()):  # no text shown
                        continue
                    lines = scans.readings(leaf)
                    if str(leaf["leaf"]) in b.get("figures", {}):  # engravings and their captions: on the page image
                        lines = scans.without_figures(lines, b["figures"][str(leaf["leaf"])])
                    for words in lines:
                        read += letters("".join(w["t"] for w in words))
                added = shown - read  # only from lines and margin notes read against the image
                checked = letters("".join(v for leaf in b.get("checked", {}).values() for v in leaf.values()))
                checked += letters("".join(n[3] for leaf in b.get("sidenotes", {}).values() for n in leaf))
                self.assertFalse(added - checked)
                # left out: running heads, page numbers and stamps
                self.assertGreater(sum(shown.values()), 0.95 * sum(read.values()))

    def test_every_page_of_text_links_its_image(self):
        for b in scans.books():
            links = [v[1] for p in scans.convert(b) for k, value in p["blocks"] if k == "sp" for v in value if not isinstance(v, str)]
            self.assertEqual(len(links), len(set(links)))
            self.assertTrue(all(u.startswith("https://iiif.archive.org/") and b["archive_id"] in u for u in links))


if __name__ == "__main__":
    unittest.main()
