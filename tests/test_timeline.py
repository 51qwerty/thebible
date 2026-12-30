"""The timeline (scripts/timeline.py): the committed content matches its sources, and its links open something."""
import contextlib
import gzip
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "content" / "timeline" / "history"


class TimelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = json.loads(gzip.decompress((OUT / "events.json.gz").read_bytes()))

    def one(self, track, words):
        found = [e for e in self.events if e["k"] == track and words in e["t"]]
        self.assertEqual(len(found), 1, words)
        return found[0]

    def test_matches_source(self):
        spec = importlib.util.spec_from_file_location("verify_timeline", ROOT / "scripts" / "verify" / "timeline.py")
        mod = importlib.util.module_from_spec(spec)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            spec.loader.exec_module(mod)
            failed = mod.main()
        self.assertFalse(failed, out.getvalue())

    def test_importer_gives_the_committed_file(self):
        spec = importlib.util.spec_from_file_location("timeline_import", ROOT / "scripts" / "timeline.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            mod.OUT = Path(folder)
            self.assertEqual(mod.build(), self.events)
            self.assertEqual((mod.OUT / "meta.json").read_bytes(), (OUT / "meta.json").read_bytes())

    def test_years(self):
        self.assertEqual(self.one("bible", "Exodus from Egypt")["y"], -1490)  # 1491 BC: 1 BC is year 0
        self.assertEqual(self.one("world", "THE BATTLE OF ARBELA")["y"], -330)
        self.assertEqual(self.one("world", "Hyksos, or Shepherd kings")["e"], -1699)
        rome = self.one("empire", "The Roman Empire")
        self.assertEqual((rome["y"], rome["e"]), (-59, 476))

    def test_only_counted_years_are_on_the_bible_line(self):
        by = {e["i"]: e for e in self.events}
        starts = {e["t"] for e in self.events if e["k"] == "bible" and not e["c"].get("f")}
        self.assertEqual(starts, {"Birth of Jesus", "Cyrus decrees the rebuilding of the Temple"})
        exodus = self.one("bible", "Exodus from Egypt")
        self.assertEqual((by[exodus["c"]["f"]]["t"], exodus["c"]["v"]), ("Construction of Solomon's Temple", ["1Kgs.6.1"]))
        for words in ("Creation of all things", "The Great Flood begins", "Tower of Babel", "Esther is made queen"):
            self.assertEqual(self.one("jones", words)["k"], "jones")

    def test_chronologies(self):
        creation = self.one("ussher", "IN the beginning God created Heaven and Earth")
        self.assertEqual(creation["y"], -4003)
        self.assertEqual(self.one("ussher", "God called Abraham out of Uz")["y"], -1920)
        misprint = self.one("ussher", "Simeon was borne.")  # the margin has 1457 BC beside the year of the world 2247
        self.assertEqual((misprint["y"], misprint["m"], misprint["w"]), (-1756, "1457 BC", 2247))
        self.assertEqual(self.one("creation", "Constantinopolitan")["y"], -5508)
        self.assertEqual(self.one("hales", "Flood")["y"], -3154)

    def test_every_event_is_whole(self):
        self.assertEqual(len({e["i"] for e in self.events}), len(self.events))
        for e in self.events:
            self.assertTrue(e["t"].strip() and e["k"] in ("bible", "jones", "ussher", "hales", "creation", "empire", "world", "church", "manuscript", "translation", "edition"), e)
            self.assertGreaterEqual(e.get("e", e["y"]), e["y"], e)
            if e["k"] in ("bible", "jones"):
                self.assertTrue(e["v"], e)

    def test_words_that_give_a_date(self):
        spec = importlib.util.spec_from_file_location("timeline_texts", ROOT / "scripts" / "timeline_texts.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for words, years in {"350–375": (350, 375), "c. 150–75": (150, 175), "third century": (201, 300), "third century BC": (-299, -200),
                             "late second century": (151, 200), "10th century, second third": (934, 967), "8th century, first half": (701, 750),
                             "ninth or tenth century": (801, 1000), "25 BC to AD 50": (-24, 50), "Middle of second century BCE": (-174, -125),
                             "Text dated June 4, 1594; miniatures added by 1596": (1594, 1596)}.items():
            self.assertEqual(mod.years_of(words), years, words)
        self.assertIsNone(mod.years_of("no date"))

    def test_manuscripts_and_translations(self):
        by = {e["i"]: e for e in self.events}
        vulgate = self.one("translation", "Vulgate")
        self.assertEqual((vulgate["y"], vulgate["e"]), (382, 404))
        kjv = self.one("translation", "King James Version")
        self.assertEqual((kjv["y"], kjv["e"]), (1607, 1611))
        self.assertIn("kjv", kjv["b"])
        self.assertTrue(any("Textus" in by[i]["t"] or "Greek" in by[i]["t"] or "Bishops" in by[i]["t"] for i in kjv["r"]))
        for e in self.events:
            if e["k"] in ("manuscript", "translation", "edition"):
                self.assertTrue(all(a[1].strip() for a in e["a"]), e)

    def test_links_open_something(self):
        pages, books = {}, {}
        for link in (x for e in self.events for x in e.get("l", [])):
            if "page" in link:
                if link["item"] not in pages:
                    guide = json.loads((ROOT / "content/guide" / link["item"] / "guide.json").read_text(encoding="utf-8"))
                    pages[link["item"]] = {p["id"] for p in guide["pages"]}
                self.assertIn(link["page"], pages[link["item"]])
            else:
                key = link["item"], link["w"]
                if key not in books:
                    f = ROOT / "content/background" / key[0] / f"{key[1]}.en.json"
                    data = f.read_bytes() if f.exists() else gzip.decompress(f.with_name(f.name + ".gz").read_bytes())
                    books[key] = len(json.loads(data)["books"])
                self.assertLess(link["b"], books[key])


if __name__ == "__main__":
    unittest.main()
