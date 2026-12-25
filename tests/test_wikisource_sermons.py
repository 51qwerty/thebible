import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import wikisource_sermons as w  # noqa: E402

PAGE = """<html><body><div class="mw-parser-output">
<div id="textdaten">Textdaten</div>
<h3>Am ersten Sonntage.</h3>
<p>Matth. 21, 1–9.</p>
<p>Ein Wort zu einer<div class="PageNumber"><a><span>[</span>4<span>]</span></a></div><span class="PageNumber">|</span> Gemeinde.<sup class="mw-ref reference"><a href="#cite_note-1">[1]</a></sup><sup class="mw-ref reference"><a href="#cite_note-2" data-mw-group="WS">[WS 1]</a></sup></p>
<div style="text-align:center; font-size:1%; line-height:7pt">.</div><span>Ein <i>zweiter</i> Absatz*.</span>
<table><tbody><tr><td><b><div>Joh. 1, 18.</div>Ich glaube.</b></td></tr></tbody></table>
<ol class="references"><li id="cite_note-1">Im Druck.</li></ol>
<h4>Anmerkungen (Wikisource)</h4>
<ol class="references"><li id="cite_note-2">Von heute.</li></ol>
</div></body></html>"""


class Pages(unittest.TestCase):
    def test_blocks(self):
        self.assertEqual(w.blocks_of(PAGE.encode("utf-8")), [
            ["h", 3, "Am ersten Sonntage."], ["p", "Matth. 21, 1–9."], ["p", "Ein Wort zu einer Gemeinde.[1]"],
            ["p", "[1] Im Druck."], ["p", "Ein *zweiter* Absatz\u2217."], ["p", "Joh. 1, 18."], ["p", "Ich glaube."]])

    def test_title_and_passage(self):
        s = w.convert_page({"page": "Postille/Advent 01"}, PAGE.encode("utf-8"))
        self.assertEqual((s["title"], s["ref"], s["osis"]), ("Am ersten Sonntage", "Matth. 21, 1–9", ["Matt.21.1-Matt.21.9"]))

    def test_start_and_stop(self):
        blocks = [["p", "Titel"], ["p", "I. N. J."], ["p", "Amen."], ["p", "Druck"]]
        self.assertEqual(w.cut(blocks, {"start": r"^I\. N\. J\.", "stop": "^Druck"}), blocks[1:3])

    def test_range_into_next_chapter(self):
        self.assertEqual(w.passage([["p", "1 Cor. 9, 24 – 10, 5."]])[1], ["1Cor.9.24"])


if __name__ == "__main__":
    unittest.main()
