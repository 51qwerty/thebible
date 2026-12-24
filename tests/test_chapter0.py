"""Chapter 0: the Prologue of Sirach in Brenton (scripts/import_brenton.py, build.py, checks.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import checks  # noqa: E402
import import_brenton as ib  # noqa: E402
import versify  # noqa: E402

Z = checks.ZERO
PRO = ["1"] + [f"1{x}" for x in "abcdefg"]


class Importer(unittest.TestCase):
    def test_prologue_is_the_verses_before_the_poem_in_file_order(self):
        raw = [(1, lab) for lab in PRO + ["1h", "2", "3"]]
        self.assertEqual(ib.prologue("SIR", raw), {(1, lab): n for n, lab in enumerate(PRO, 1)})

    def test_other_books_and_chapters_have_no_prologue(self):
        self.assertEqual(ib.prologue("ESG", [(1, "1"), (1, "1a")]), {})
        self.assertEqual(ib.prologue("SIR", [(2, "1"), (1, "1"), (1, "1g"), (1, "1h")]), {(1, "1"): 1, (1, "1g"): 2})

    def test_a_prologue_that_never_ends_is_an_error(self):
        with self.assertRaises(ValueError):
            ib.prologue("SIR", [(1, "1"), (1, "1a")])

    def test_place_puts_it_in_chapter_zero_and_nothing_else_there(self):
        moves = versify.table("lxx")
        self.assertEqual(ib.place(moves, "SIR", "Sir", 1, 1, 3), ("Sir", 0, 3))
        self.assertEqual(ib.place(moves, "SIR", "Sir", 1, 1), ("Sir", 1, 1))  # 1h: the first verse of the poem
        self.assertEqual(ib.place(moves, "WIS", "Wis", 1, 1), ("Wis", 1, 1))

    def test_content_has_chapter_zero_with_the_source_numbers_as_labels(self):
        data = json.loads((ROOT / "content/bible/brenton/text.json").read_text(encoding="utf-8"))
        sir = next(b for b in data["books"] if b["osisID"] == "Sir")
        self.assertEqual([c["n"] for c in sir["chapters"]][:3], [0, 1, 2])
        zero = sir["chapters"][0]["verses"]
        self.assertEqual([v["n"] for v in zero], list(range(1, 9)))
        self.assertTrue(zero[0]["t"].startswith("Whereas many and great things"))
        self.assertEqual(sir["chapters"][1]["verses"][0]["t"], "All wisdom cometh from the Lord, And is with him forever.")
        labels = json.loads((ROOT / "content/bible/brenton/labels.json").read_text(encoding="utf-8"))
        self.assertEqual([labels[f"Sir.0.{n}"] for n in range(1, 9)], [f"1:{x}" for x in PRO])
        self.assertEqual(labels["Sir.1.1"], "1:1h")
        # no other book of any text has a chapter 0
        for book in data["books"]:
            if book["osisID"] != "Sir":
                self.assertNotIn(0, [c["n"] for c in book["chapters"]], book["osisID"])

    def test_no_other_loaded_bible_has_chapter_zero(self):
        for f in sorted((ROOT / "content").glob("*/*/text.json")):
            if f.parent.name == "brenton":
                continue
            data = json.loads(f.read_text(encoding="utf-8"))
            for b in data.get("books", []):
                for c in b.get("chapters", []):
                    if "content" in c:
                        self.assertNotEqual(c["osisID"].split(".")[1], "0", f"{f} {b['osisID']}")
                    else:
                        self.assertNotEqual(c.get("n"), 0, f"{f} {b['osisID']}")


class Build(unittest.TestCase):
    def write(self, folder, books):
        p = Path(folder) / "text.json"
        p.write_text(json.dumps({"format": "tagged-1", "books": books}), encoding="utf-8")
        return p

    def test_read_text_keeps_chapter_zero_apart_from_the_chapters(self):
        with tempfile.TemporaryDirectory() as t:
            p = self.write(t, [{"osisID": "Sir", "chapters": [
                {"n": 0, "verses": [{"n": 1, "t": "pro1"}, {"n": 2, "t": "pro2"}]}, {"n": 1, "verses": [{"n": 1, "t": "one"}]}]}])
            books = build.read_text(p)
        self.assertEqual(books["Sir"], [["one"]])
        self.assertEqual(books[Z + "Sir"], [["pro1", "pro2"]])

    def test_read_text_of_a_text_without_chapter_zero_is_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            p = self.write(t, [{"osisID": "Gen", "chapters": [{"n": 1, "verses": [{"n": 1, "t": "a"}]}]}])
            self.assertEqual(build.read_text(p), {"Gen": [["a"]]})

    def test_checks_see_chapter_zero_as_chapter_zero(self):
        books = {"Sir": [["one"]], Z + "Sir": [["p1", "p2"]]}
        self.assertEqual([(b, c, v) for b, c, v, _ in checks._verses(books)], [("Sir", 0, 1), ("Sir", 0, 2), ("Sir", 1, 1)])  # chapter 0 is read first

    def test_the_text_check_notices_a_lost_prologue_verse(self):
        source = {"Sir": [["one"]], Z + "Sir": [["p1", "p2"]]}
        self.assertEqual(checks.text("t", source, source, {}), [])
        site = {"Sir": [["one"]], Z + "Sir": [["p1", None]]}
        self.assertTrue(checks.text("t", source, site, {}))

    def test_read_shards_reads_c0(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "Sir.json").write_text(json.dumps({"b": "Sir", "c": [["one"]], "c0": ["p1"]}), encoding="utf-8")
            (Path(t) / "Wis.json").write_text(json.dumps({"b": "Wis", "c": [["w"]]}), encoding="utf-8")
            self.assertEqual(checks.read_shards(Path(t), ["Sir", "Wis"]), {"Sir": [["one"]], Z + "Sir": [["p1"]], "Wis": [["w"]]})

    def test_structure_records_chapter_zero_only_for_a_book_that_has_it(self):
        found = checks.structure({"Sir": [["a", "b"]], Z + "Sir": [["p1", "p2", "p3"]], "Wis": [["w"]]}, 0)
        self.assertEqual(found["zero"], {"Sir": 3})
        self.assertEqual(found["other"], {"Sir": [2], "Wis": [1]})  # chapter 0 is not counted among the chapters
        self.assertNotIn("zero", checks.structure({"Wis": [["w"]]}, 0))

    def test_baseline_rejects_a_chapter_zero_that_is_new_or_changed(self):
        old = {"books": "Sir", "cleaned": 0, "differs": {}, "other": {"Sir": [2]}, "zero": {"Sir": 8}}
        base = Path(tempfile.mkdtemp()) / "structure.json"
        base.write_text(json.dumps({"a": old, "b": {k: v for k, v in old.items() if k != "zero"}}), encoding="utf-8")
        saved, checks.BASELINE, checks.found = checks.BASELINE, base, dict(checks.found)
        try:
            checks.found.clear()
            checks.found.update({"a": dict(old), "b": {k: v for k, v in old.items() if k != "zero"}})
            self.assertEqual(checks.compare_baseline(False)[0], [])
            checks.found["a"] = {**old, "zero": {"Sir": 7}}
            checks.found["b"] = {**old, "zero": {"Sir": 8}}
            errors = checks.compare_baseline(False)[0]
            self.assertEqual(len(errors), 2, errors)
            checks.found["a"] = {k: v for k, v in old.items() if k != "zero"}
            checks.found["b"] = {k: v for k, v in old.items() if k != "zero"}
            self.assertEqual(len(checks.compare_baseline(False)[0]), 1)  # "a" lost its chapter 0
        finally:
            checks.BASELINE = saved
            checks.found.clear()



class Golden(unittest.TestCase):
    def test_a_golden_verse_of_chapter_0_is_read_from_chapter_0(self):
        start = next(s for t, r, s in json.loads(build.checks.GOLDEN.read_text(encoding="utf-8")) if (t, r) == ("grcbrent", "Sir.0.1"))
        ours = lambda errors: [e for e in errors if "Sir.0.1" in e]  # noqa: E731
        zero = build.checks.ZERO + "Sir"
        self.assertEqual(ours(build.checks.golden("grcbrent", {"Sir": [["one"], ["last"]], zero: [[start + " etc."]]})), [])
        self.assertTrue(ours(build.checks.golden("grcbrent", {"Sir": [["one"], [start]], zero: [["other"]]})))  # not the last chapter
        self.assertTrue(ours(build.checks.golden("grcbrent", {"Sir": [["one"], [start]]})))


if __name__ == "__main__":
    unittest.main()
