"""python3 -m unittest discover -s tests -p 'test_*.py'

QA-01: the per-text verse placements of config/verify/versify_overrides.json land where their evidence says, and they raise
the overlap with the KJV (the content files are in the repository; no network)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import versify  # noqa: E402
import versify_overlap  # noqa: E402
from build import read_text  # noqa: E402

CONFIG = ROOT / "config" / "verify" / "versify_overrides.json"
TEXTS = [k for k in json.loads(CONFIG.read_text(encoding="utf-8")) if k != "unresolved" and not k.startswith("_")]


def converted(tid):
    meta, books = versify_overlap.load(tid)
    return books, versify.to_english(books, meta["versification"], versify.overrides_for(tid, books))[0]


def head(verse, n=3):
    return " ".join(versify_overlap._text(verse).split()[:n])


class Overrides(unittest.TestCase):
    def test_every_rule_names_existing_verses_and_has_evidence(self):
        for tid, rules in json.loads(CONFIG.read_text(encoding="utf-8")).items():
            if tid not in TEXTS:
                continue
            _, books = versify_overlap.load(tid)
            moved = versify.overrides_for(tid, books)
            for r in rules:
                self.assertIn(r["as"], ("seq", "same"))
                self.assertTrue(r["evidence"].strip(), (tid, r["book"], r["own"]))
                (c1, v1), (c2, v2) = (tuple(int(x) for x in p.split(":")) for p in r["own"].split("-"))
                self.assertIn((r["book"], c1), moved, (tid, r["own"]))
                self.assertLessEqual(v2, len(books[r["book"]][c2 - 1]), (tid, r["own"]))

    def test_placements_the_evidence_names(self):
        # (text, own ref, KJV ref): the first words of the own verse must be those of the KJV place
        cases = [("danish1871", "Gen.43.1", "Gen.43.2"), ("danish1871", "Num.30.1", "Num.29.40"), ("danish1871", "Zech.2.1", "Zech.1.18"),
                 ("danish", "Job.40.1", "Job.40.6"), ("bkr", "Job.36.34", "Job.37.1"), ("karoli", "Isa.3.1", "Isa.2.22"),
                 ("karoli", "Eccl.9.21", "Eccl.10.1"), ("karoli", "Hos.1.12", "Hos.2.1"), ("swedish", "Job.41.1", "Job.41.10")]
        for tid, own, kjv in cases:
            books, conv = converted(tid)
            ob, oc, ov = own.rsplit(".", 2)
            kb, kc, kv = kjv.rsplit(".", 2)
            self.assertEqual(head(conv[kb][int(kc) - 1][int(kv) - 1]), head(books[ob][int(oc) - 1][int(ov) - 1]), (tid, own, kjv))

    def test_overlap_with_the_kjv_does_not_fall(self):
        for tid in TEXTS:
            for b, c, was, now in versify_overlap.scores(tid):
                self.assertGreaterEqual(now, was - 0.05, (tid, b, c))

    def test_chapters_that_still_differ(self):
        """The list in docs/DATA_VERIFICATION.md 15.3: only chapter-end merges (and Acts 19) are left."""
        from versify_check import check
        left = {tid: sorted(f"{b} {c}" for b, c, _, _ in check(tid, ["org+vul"])["org+vul"]) for tid in ("danish", "bkr", "swedish", "karoli")}
        self.assertEqual(left, {"danish": ["Prov 30"], "bkr": ["Acts 19"], "swedish": ["Acts 19"], "karoli": ["Acts 19"]})


if __name__ == "__main__":
    unittest.main()
