import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import books  # noqa: E402
import timeline  # noqa: E402


class Named(unittest.TestCase):
    def test_volume_and_title(self):
        for text in ('Battle of Marathon. See "THE BATTLE OF MARATHON," i, 322.', '"THE BATTLE OF MARATHON." See i, 322.',
                     "Persians defeated. See The Battle of Marathon, i, 322."):
            self.assertEqual(timeline.named(text), (1, "battleofmarathon"), text)

    def test_no_article(self):
        self.assertEqual(timeline.named("Birth of Plato."), (None, ""))


class Options(unittest.TestCase):
    def test_front_starts_and_titles(self):
        html = ("*** START OF THE BOOK ***</p><h2>Title</h2><p>a</p><h2>Contents</h2><p>b</p><h2>ONE D'ARC</h2><p>c</p>"
                "<h4>SMALL</h4><p>d</p><p>*** END OF THE BOOK ***</p>")
        real = books.read
        books.read = lambda b: html
        try:
            pages = books.convert({"file": "a.htm", "format": "html", "front_until": "One D'arc", "starts": ["SMALL"],
                                   "titles": {"One D'arc": "One d'Arc"}})
        finally:
            books.read = real
        self.assertEqual([p["title"] for p in pages], ["Title page and contents", "One d'Arc", "Small"])


if __name__ == "__main__":
    unittest.main()
