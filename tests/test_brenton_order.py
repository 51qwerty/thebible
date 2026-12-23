"""scripts/import_brenton.py on the real sources: no verse holds two passages, and a chapter keeps the source's order."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import import_brenton as ib  # noqa: E402
import lxx_greek  # noqa: E402

GREEK = Path(__file__).resolve().parent.parent / "sources" / "ebible-grcbrent" / "grcbrent_usfx.zip"
# two verses of the Greek that are one verse in the English Bible
ONE_VERSE = {("1Chr", 12, 4), ("1Kgs", 22, 43), ("1Sam", 20, 42)}


class Order(unittest.TestCase):
    def check(self, parsed):
        moves, at = ib.versify.table("lxx"), {}
        for usfm, verses in parsed:
            book = ib.USFM_TO_OSIS.get(usfm)
            if usfm == "INT" or not book:
                continue
            pro = ib.prologue(usfm, [(c, lab) for c, lab, _ in verses])
            for c, lab, _ in verses:
                target = ib.place(moves, usfm, book, c, int(re.match(r"\d+", lab)[0]), pro.get((c, lab)))
                at.setdefault(target, []).append((usfm, c, int(re.match(r"\d+", lab)[0]), len(at)))
        joined = {t for t, refs in at.items() if len({r[:3] for r in refs}) > 1}
        # a Psalm title that the English Bible counts in verse 1 is the one other kind of joined verse
        self.assertEqual({t for t in joined if not (t[0] == "Ps" and t[2] == 1)} - ONE_VERSE, set())
        chapters = {}
        for target in sorted(at, key=lambda t: (t[0], t[1], t[2])):
            chapters.setdefault(target[:2], []).append(at[target][0])
        # within a chapter, the verses of one source chapter rise, and each source chapter stays in one piece
        for key, refs in chapters.items():
            seen = []
            for usfm, c, v, _ in refs:
                if seen and seen[-1][:2] == (usfm, c):
                    self.assertGreaterEqual(v, seen[-1][2], (key, c, v))
                else:
                    self.assertNotIn((usfm, c), [s[:2] for s in seen], (key, c, v))
                seen.append((usfm, c, v))

    def test_english(self):
        self.check([ib.parse(f) for f in sorted(ib.RAW.glob("*.usfm"))])

    def test_jeremiah_49_keeps_the_greek_order(self):
        moves = ib.versify.table("lxx")
        at = lambda c, v: ib.place(moves, "JER", "Jer", c, v)  # noqa: E731
        self.assertEqual([at(25, 14), at(25, 20), at(30, 1), at(30, 33)],
                         [("Jer", 49, 1), ("Jer", 49, 7), ("Jer", 49, 8), ("Jer", 49, 40)])

    def test_greek(self):
        self.check(lxx_greek.usfx_verses(GREEK)[0])


if __name__ == "__main__":
    unittest.main()
