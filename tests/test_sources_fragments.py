import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sources  # noqa: E402


def item(i, **kw):
    return {"id": i, "repo": "r", "path": i, "format": "osis", "type": "bible", "enabled": True, **kw}


class Fragments(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.old = (sources.REG, sources.FRAG)
        sources.REG, sources.FRAG = t / "sources.json", t / "sources.d"
        sources.FRAG.mkdir()
        sources.REG.write_text(json.dumps({"repos": {"r": {"url": "u", "ref": "a"}}, "items": [item("a"), item("b")]}))

    def tearDown(self):
        sources.REG, sources.FRAG = self.old
        self.tmp.cleanup()

    def frag(self, name, data):
        (sources.FRAG / name).write_text(json.dumps(data))

    def test_merge_in_file_name_order(self):
        self.frag("B.json", {"items": [item("d")]})
        self.frag("A.json", [item("c")])
        self.assertEqual([i["id"] for i in sources.load()["items"]], ["a", "b", "c", "d"])

    def test_no_directory(self):
        sources.FRAG.rmdir()
        self.assertEqual(len(sources.load()["items"]), 2)

    def test_duplicate_id_fails(self):
        self.frag("A.json", {"items": [item("b")]})
        with self.assertRaises(SystemExit) as c:
            sources.load()
        self.assertIn("'b'", str(c.exception))
        self.frag("A.json", {"items": [item("x")]})
        self.frag("B.json", {"items": [item("x")]})
        with self.assertRaises(SystemExit):
            sources.load()

    def test_duplicate_repo_fails(self):
        self.frag("A.json", {"repos": {"r": {"url": "v", "ref": "b"}}})
        with self.assertRaises(SystemExit):
            sources.load()

    def test_save_keeps_fragments_apart(self):
        self.frag("A.json", {"items": [item("c")], "repos": {"q": {"url": "u", "ref": "z"}}})
        before = sources.REG.read_text()
        reg = sources.load()
        reg["checked"] = "2026-01-01"
        reg["repos"]["q"]["ref"] = "y"
        reg["items"][2]["name"] = "changed"
        sources.save(reg)
        main = json.loads(sources.REG.read_text())
        self.assertEqual([i["id"] for i in main["items"]], ["a", "b"])
        self.assertEqual(list(main["repos"]), ["r"])
        self.assertEqual(main["checked"], "2026-01-01")
        frag = json.loads((sources.FRAG / "A.json").read_text())
        self.assertEqual(frag["items"][0]["name"], "changed")
        self.assertEqual(frag["repos"]["q"]["ref"], "y")
        self.assertNotEqual(before, sources.REG.read_text())

    def test_pick_sees_fragment_items(self):
        self.frag("A.json", {"items": [item("c"), item("e", enabled=False)]})
        reg = sources.load()
        self.assertEqual([i["id"] for i in sources.pick(reg, ["c"])], ["c"])
        self.assertEqual([i["id"] for i in sources.pick(reg, [])], ["a", "b", "c"])
        self.assertEqual(len(sources.pick(reg, [], include_disabled=True)), 4)


if __name__ == "__main__":
    unittest.main()
