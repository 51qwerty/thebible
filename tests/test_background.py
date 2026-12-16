import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "verify"))
import import_background as imp  # noqa: E402

import background as audit  # noqa: E402

XML = ('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb/><div type="translation">'
       '<div type="textpart" subtype="chapter" n="1"><p>He said, <q>one<note type="footnote">a <q>b</q></note></q></p>'
       '<p><q rend="merge">two <del>three</del></q> <placeName>Rome</placeName><pb/></p></div></div></body></text></TEI>')


def convert(xml):
    body = ET.fromstring(xml).find(f"{imp.TEI}text/{imp.TEI}body")
    div = body.find(f"{imp.TEI}div")
    return imp.convert_kids(div, imp.quote_marks(body))


class Background(unittest.TestCase):
    def test_nodes_keep_every_word_and_continue_quotations(self):
        section = convert(XML)[0]
        first, second = section[3]
        self.assertEqual(first[1][1][:3], ["q", 1, 0])  # carries on into the next paragraph: no closing mark yet
        self.assertEqual(second[1][0][:3], ["q", 0, 1])
        self.assertEqual(second[1][0][3], ["two ", ["del", ["three"]]])
        self.assertEqual(second[1][1:], [" Rome"])

    def test_unknown_element_stops(self):
        with self.assertRaises(ValueError):
            convert(XML.replace("placeName", "surprise"))

    def test_audit_passes_on_the_real_files_and_notices_a_changed_word(self):
        import json
        folder = ROOT / "content" / "background" / "apostolic-fathers"
        data = json.loads((folder / "didache.en.json").read_text(encoding="utf-8"))
        raw = ROOT / "sources" / "background" / data["source_url"].split("github.com/")[1].split("/")[1] / data["source_url"].split("/blob/")[1].split("/", 1)[1]
        self.assertEqual(audit.check(raw, data), [])
        node = data["books"][0]["nodes"]
        while not isinstance(node[0], str):
            node = node[0][-1]
        node[0] = "X" + node[0]
        self.assertTrue(audit.check(raw, data))


if __name__ == "__main__":
    unittest.main()
