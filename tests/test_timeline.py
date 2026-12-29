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

    def test_every_event_is_whole(self):
        self.assertEqual(len({e["i"] for e in self.events}), len(self.events))
        for e in self.events:
            self.assertTrue(e["t"].strip() and e["k"] in ("bible", "empire", "world", "church"), e)
            self.assertGreaterEqual(e.get("e", e["y"]), e["y"], e)
            if e["k"] == "bible":
                self.assertTrue(e["v"], e)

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
