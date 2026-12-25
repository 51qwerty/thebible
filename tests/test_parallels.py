"""python3 -m unittest discover -s tests -p 'test_*.py'"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import parallels  # noqa: E402
import versify  # noqa: E402

SOURCE = ROOT / "sources" / "ubs-open-license" / "parallel passages" / "ParallelPassages.xml"
CONTENT = ROOT / "content" / "parallels" / "ubs-parallels" / "parallels.generated.json"


class Numbering(unittest.TestCase):
    def one(self, *ref):
        return versify.org_to_english(*ref)

    def test_hebrew_numbers_become_english(self):
        self.assertEqual(self.one("Joel", 3, 1), [("Joel", 2, 28)])
        self.assertEqual(self.one("Ps", 8, 5), [("Ps", 8, 4)])
        self.assertEqual(self.one("Gen", 1, 27), [("Gen", 1, 27)])
        self.assertEqual(self.one("1Kgs", 22, 44), [("1Kgs", 22, 43)])

    def test_title_and_split_verses(self):
        self.assertEqual(self.one("Ps", 18, 1), [("Ps", 18, 1)])
        self.assertEqual(self.one("1Kgs", 22, 21), [("1Kgs", 22, 21), ("1Kgs", 22, 22)])

    def test_a_verse_the_kjv_lacks_does_not_map(self):
        self.assertEqual(self.one("Gen", 1, 99), [])

    def test_lists_and_ranges(self):
        self.assertEqual(parallels.source_verses("LUK 6:27-28,35"), [("Luke", 6, 27), ("Luke", 6, 28), ("Luke", 6, 35)])
        self.assertEqual(parallels.source_verses("LUK 6"), [])
        self.assertEqual(parallels.join([("Luke", 6, 27), ("Luke", 6, 28), ("Luke", 6, 35)]), ["Luke.6.27-Luke.6.28", "Luke.6.35"])


class Data(unittest.TestCase):
    def test_content_is_the_whole_source_converted(self):
        data = parallels.convert(SOURCE)
        self.assertEqual(data, json.loads(CONTENT.read_text(encoding="utf-8")))
        self.assertEqual(data["unmapped"], [])
        self.assertEqual(len(data["groups"]), 2193)
        self.assertEqual(sum(len(g) for g in data["groups"]), 5266)
        self.assertTrue(all(m["r"] for g in data["groups"] for m in g))

    def test_known_quotation_group(self):
        groups = json.loads(CONTENT.read_text(encoding="utf-8"))["groups"]
        self.assertTrue(any({"Joel.2.32", "Rom.10.13"} <= {r for m in g for r in m["r"]} for g in groups))


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Lookup(unittest.TestCase):
    def test_groups_for_a_verse(self):
        script = """
import { parallelsFor } from './site/js/core/parallels.js';
const groups = [[{ r: ['Gen.1.27'] }, { r: ['Matt.19.4'] }], [{ r: ['Gen.5.2'] }, { r: ['Mark.10.7-Mark.10.8'] }]];
console.log(JSON.stringify([parallelsFor(groups, { b: 'Mark', c: 10, v: 8 }), parallelsFor(groups, { b: 'Gen', c: 1, v: 26 })]));
"""
        out = subprocess.run(["node", "--input-type=module"], input=script, cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout), [[{"here": ["Mark.10.7-Mark.10.8"], "others": ["Gen.5.2"]}], []])


if __name__ == "__main__":
    unittest.main()
