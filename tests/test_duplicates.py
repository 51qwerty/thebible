import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "verify"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import duplicates as d  # noqa: E402

BASE = {
    ("Gen", 1, 1): "In the beginning God created the heaven and the earth.",
    ("Gen", 1, 2): "And the earth was without form, and void; and darkness was upon the face of the deep.",
    ("Gen", 1, 3): "And God said, Let there be light: and there was light.",
    ("Gen", 1, 4): "And God saw the light, that it was good: and God divided the light from the darkness.",
}
OTHER = {
    ("Gen", 1, 1): "At the first God made the heaven and the earth.",
    ("Gen", 1, 2): "And the earth was waste and without form; and it was dark on the face of the deep.",
    ("Gen", 1, 3): "And God said, Let there be light: and there was light.",
    ("Gen", 1, 4): "And God, looking on the light, saw that it was good.",
}


def tagged_file(tmp, verses):
    books = {}
    for (b, c, v), t in verses.items():
        books.setdefault(b, {}).setdefault(c, []).append({"n": v, "t": t})
    data = {"format": "tagged-1", "books": [{"osisID": b, "chapters": [{"n": c, "verses": vs} for c, vs in chs.items()]}
                                            for b, chs in books.items()]}
    p = Path(tmp) / "text.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


class Fold(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(d.fold("“In the  Beginning,” God—created…"), d.fold("in the beginning god created"))
        self.assertEqual(d.fold("Ὁ  λόγος"), d.fold("ὁ λόγος;"))
        self.assertNotEqual(d.fold("God"), d.fold("Gods"))


class Compare(unittest.TestCase):
    def library(self):
        exact = {k: v.upper().replace(",", " ;") + " " for k, v in BASE.items()}  # case, punctuation, spacing only
        near = dict(BASE)
        near[("Gen", 1, 1)] = "In the beginning God created the heaven and the earth!"
        near[("Gen", 1, 2)] = "And the earth was without form and void and darkness was upon the face of the deeps."
        near[("Gen", 1, 3)] = "And God said Let there be light and there was lights."
        near[("Gen", 1, 4)] = "And God saw the light that it was goods and God divided the light from the darkness."
        return {"exact": exact, "near": near, "other": OTHER, "partial": dict(list(BASE.items())[:2])}

    def test_verdicts(self):
        rows = {r["id"]: r for r in d.check(BASE, self.library())}
        self.assertEqual((rows["exact"]["share"], rows["exact"]["verdict"]), (1.0, "DUPLICATE"))
        self.assertEqual(rows["near"]["verdict"], "NEAR")
        self.assertEqual(rows["near"]["equal"], 1)  # only the verse that differs in punctuation
        self.assertEqual(rows["other"]["verdict"], "distinct")
        self.assertEqual(rows["other"]["equal"], 1)
        self.assertEqual(rows["partial"]["cover"], 0.5)
        self.assertEqual(rows["partial"]["overlap_share"], 1.0)
        self.assertEqual(d.check(BASE, self.library())[0]["id"], "exact")

    def test_subset(self):
        big = {("Gen", 1, v): f"verse number {v} of the long text" + "x" * v for v in range(1, 201)}
        r = d.compare(d.folded(big), d.folded(dict(list(big.items())[:150])))
        self.assertEqual(r["verdict"], "SUBSET")

    def test_threshold(self):
        v = {("Gen", 1, i): f"word{'abcdefghij'[i % 10]} text {i}" * 3 for i in range(1, 101)}
        w = dict(v)
        w[("Gen", 1, 1)] = "something else entirely"
        w[("Gen", 1, 2)] = "other words altogether here"
        self.assertEqual(d.compare(d.folded(v), d.folded(w), near=False)["verdict"], "DUPLICATE")  # 98 of 100
        w[("Gen", 1, 3)] = "a third change that is long enough"
        self.assertNotEqual(d.compare(d.folded(v), d.folded(w), near=False)["verdict"], "DUPLICATE")  # 97 of 100


class Files(unittest.TestCase):
    def test_content_file_and_table(self):
        with tempfile.TemporaryDirectory() as t:
            cand = d.english(d.read_candidate(tagged_file(t, BASE)), None)
        self.assertEqual(cand, BASE)
        out = d.table(d.check(cand, {"x": BASE, "y": OTHER}))
        self.assertIn("DUPLICATE", out)

    def test_usfx_candidate(self):
        usfx = ('<?xml version="1.0"?><usfx><book id="GEN"><p><v id="1" />In the beginning God created the heaven and the earth.<ve />'
                '<v id="2" />And the earth was without form, and void.<ve /></p></book></usfx>')
        # book markup must open a chapter
        usfx = usfx.replace('<p><v id="1"', '<c id="1" /><p><v id="1"')
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.xml"
            p.write_text(usfx, encoding="utf-8")
            cand = d.english(d.read_candidate(p), None)
        self.assertEqual(cand[("Gen", 1, 1)], BASE[("Gen", 1, 1)])
        self.assertEqual(len(cand), 2)

    def test_scrollmapper_candidate(self):
        data = {"books": [{"name": "Genesis", "chapters": [{"chapter": 1, "verses": [
            {"verse": 1, "text": BASE[("Gen", 1, 1)]}, {"verse": 2, "text": ""}]}]}]}
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            cand = d.english(d.read_candidate(p), None)
        self.assertEqual(list(cand), [("Gen", 1, 1)])

    def test_loaded_texts_found(self):
        lib = d.loaded(["asv", "asv-fr"])
        r = d.compare(d.folded(lib["asv"]), d.folded(lib["asv-fr"]), near=False)
        self.assertEqual(r["verdict"], "DUPLICATE")


if __name__ == "__main__":
    unittest.main()
