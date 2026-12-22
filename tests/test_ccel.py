"""CCEL-01: the fetcher (rate, lock, robots, ThML check), the ThML parser, tiers and the credit. Offline: fixtures and fake clocks."""
import gzip
import hashlib
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ccel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

FIXTURE = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE ThML PUBLIC "-//CCEL/DTD Theological Markup Language//EN" "http://www.ccel.org/dtd/ThML10.dtd">
<!-- Copyright Christian Classics Ethereal Library -->
<ThML><ThML.head><generalInfo><description>CCEL Staff Writer text that is not kept.</description></generalInfo>
<printSourceInfo><published>1897</published></printSourceInfo>
<electronicEdInfo><DC><DC.Title>Tiny Dictionary</DC.Title><DC.Creator sub="Author" scheme="short-form">Doe, J.</DC.Creator>
<DC.Rights>Public Domain</DC.Rights></DC></electronicEdInfo></ThML.head>
<ThML.body>
<div1 title="Title Page" id="TP"><h1>Tiny</h1><glossary><term>Not an entry</term><def><p>Title page.</p></def></glossary></div1>
<div1 title="Tiny Dictionary" id="T"><div2 title="A" id="a"><glossary>
<term id="a1">Aaron</term>
<def><p>Brother of <i>Moses</i> (<scripRef passage="Ex. 6:20" osisRef="Bible:Exod.6.20">Ex. 6:20</scripRef>, <scripRef passage="Ex 4:27-30" osisRef="Bible:Exod.4.27-Exod.4.30">27-30</scripRef>;
<scripRef passage="Ex 99:1" osisRef="Bible:Exod.99.1">99:1</scripRef>).<note place="foot" n="1">A note.</note> A star * stays text.</p>
<p>Second <a href="?term=moses">MOSES</a> paragraph.<scripCom type="About" target="/x" id="s1" /></p></def>
<term id="a2">Kadesh</term><def><p>One.</p></def>
<term id="a3">Kadesh</term><def><p>Two.</p></def>
</glossary></div2></div1>
<div1 title="Indexes" id="I"><glossary><term>Index</term><def><p>Generated.</p></def></glossary></div1>
<div1 title="Acknowledgements" id="Z"><added date="2010-02-18"><p>Cover art is CC BY-SA.</p></added></div1>
</ThML.body></ThML>
"""
COUNTS = {("Exod", 6): 30, ("Exod", 4): 31}


class Clock:
    def __init__(self):
        self.now, self.slept = 1000.0, []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def fetcher(clock, bodies, tmp, delay=10.0):
    urls = []

    def opener(url):
        urls.append(url)
        return 200, bodies.get(url, b"<ThML></ThML>")
    f = ccel.Fetcher(delay=delay, lock=Path(tmp) / "lock", clock=clock, sleep=clock.sleep, opener=opener)
    f.urls = urls
    return f


class FetcherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.clock = Clock()

    def test_refuses_a_delay_shorter_than_ten_seconds(self):
        with self.assertRaises(ccel.CcelError):
            ccel.Fetcher(delay=9.9, lock=Path(self.tmp) / "lock")

    def test_requests_are_ten_seconds_apart(self):
        robots = b"User-agent: *\nCrawl-delay: 10\n"
        f = fetcher(self.clock, {ccel.HOST + "/robots.txt": robots, ccel.file_url("a/b"): FIXTURE}, self.tmp)
        with f:
            f.thml(ccel.file_url("a/b"))
            f.request(ccel.HOST + "/ccel/a/c.xml")
        self.assertEqual(len(f.urls), 3)
        self.assertEqual(self.clock.slept, [10.0, 10.0])  # the first request goes at once; each later one waits out the rest of 10 s
        self.assertEqual(f.urls[0], ccel.HOST + "/robots.txt")

    def test_the_wait_counts_from_the_last_request_of_any_process(self):
        f = fetcher(self.clock, {}, self.tmp)
        with f:
            f.request(ccel.HOST + "/ccel/a/b.xml")
        self.clock.now += 4
        g = fetcher(self.clock, {}, self.tmp)
        with g:
            g.request(ccel.HOST + "/ccel/a/b.xml")
        self.assertEqual(self.clock.slept, [6.0])

    def test_only_one_fetcher_at_a_time(self):
        f = fetcher(self.clock, {}, self.tmp)
        with f:
            with self.assertRaises(ccel.CcelError):
                with fetcher(self.clock, {}, self.tmp):
                    pass

    def test_needs_the_with_block(self):
        with self.assertRaises(ccel.CcelError):
            fetcher(self.clock, {}, self.tmp).request(ccel.HOST + "/ccel/a/b.xml")

    def test_other_hosts_are_refused(self):
        with fetcher(self.clock, {}, self.tmp) as f:
            with self.assertRaises(ccel.CcelError):
                f.request("https://example.org/ccel/a/b.xml")

    def test_an_html_page_at_an_xml_address_is_refused(self):
        page = b"<!DOCTYPE html><html><body>Not ThML</body></html>"
        f = fetcher(self.clock, {ccel.HOST + "/robots.txt": b"User-agent: *\nCrawl-delay: 10\n", ccel.file_url("swete/lxx1"): page}, self.tmp)
        with f:
            with self.assertRaisesRegex(ccel.CcelError, "not ThML"):
                f.thml(ccel.file_url("swete/lxx1"))

    def test_robots_disallow_or_a_longer_delay_stops_the_run(self):
        for robots in (b"User-agent: *\nDisallow: /ccel/\n", b"User-agent: *\nCrawl-delay: 20\n"):
            f = fetcher(self.clock, {ccel.HOST + "/robots.txt": robots}, self.tmp)
            with f:
                with self.assertRaises(ccel.CcelError):
                    f.robots()

    def test_other_agents_rules_do_not_count(self):
        robots = b"User-agent: meta-externalagent\nDisallow: /\n\nUser-agent: *\nCrawl-delay: 10\n"
        f = fetcher(self.clock, {ccel.HOST + "/robots.txt": robots}, self.tmp)
        with f:
            f.robots()

    def test_check_thml_accepts_the_real_header(self):
        ccel.check_thml(FIXTURE)


class Tiers(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(ccel.tier_of("Public Domain"), "A")
        self.assertEqual(ccel.tier_of("Public domain. May be copied and distributed freely."), "A")
        self.assertEqual(ccel.tier_of(""), "B")
        self.assertEqual(ccel.tier_of("Copyright 1942 Baker"), "X")
        self.assertEqual(ccel.rights_of(FIXTURE), "Public Domain")

    def test_empty_rights_is_refused_without_a_confirmation(self):
        blank = FIXTURE.replace(b"<DC.Rights>Public Domain</DC.Rights>", b"<DC.Rights></DC.Rights>")
        tmp = tempfile.mkdtemp()
        clock = Clock()
        body = {ccel.HOST + "/robots.txt": b"User-agent: *\nCrawl-delay: 10\n", ccel.file_url("x/y"): blank}
        with self.assertRaisesRegex(ccel.CcelError, "tier B"):
            ccel.fetch("x/y", accept=True, fetcher=fetcher(clock, body, tmp))
        self.assertFalse(ccel.raw_path("x/y").exists())


class Parser(unittest.TestCase):
    def entries(self):
        tally = {"linked": 0, "left as text": 0}
        ctx = ccel.Ctx(ccel.linker(COUNTS, tally))
        return ccel.glossary(ccel.parse(FIXTURE), ctx), ctx, tally

    def test_entries_skip_ccels_own_divisions(self):
        got, ctx, tally = self.entries()
        self.assertEqual([t for t, _ in got], ["Aaron", "Kadesh", "Kadesh"])

    def test_text_links_and_notes(self):
        got, ctx, tally = self.entries()
        first = got[0][1]
        self.assertEqual(first[0], "Brother of *Moses* ({Exod.6.20|Ex. 6:20}, {Exod.4.27-30|27-30}; 99:1). A star ∗ stays text.")
        self.assertEqual(first[1], "Second MOSES paragraph.")
        self.assertEqual((ctx.refs, tally["linked"], tally["left as text"], ctx.notes), (3, 2, 1, ["A note."]))

    def test_head_drops_the_description(self):
        h = ccel.head(ccel.parse(FIXTURE))
        self.assertEqual((h["title"], h["published"], h["rights"]), ("Tiny Dictionary", "1897", "Public Domain"))
        self.assertNotIn("Staff Writer", str(h))

    def test_headings(self):
        self.assertEqual([x[1] for x in ccel.headings(ccel.parse(FIXTURE))], ["Title Page", "Tiny Dictionary", "A", "Indexes", "Acknowledgements"])

    def test_a_list_of_references_links_the_first(self):
        link = ccel.linker({("Ps", 49): 20}, {"linked": 0, "left as text": 0})
        self.assertEqual(link("Bible:Ps.49 Bible:Ps.73", "Psalms 49, 73"), "{Ps.49|Psalms 49, 73}")


class Credit(unittest.TestCase):
    PIN = {"work": "easton/ebd2", "work_url": "https://ccel.org/ccel/easton/ebd2"}

    def test_credit_fields_carry_the_link_back(self):
        c = ccel.credit_fields(self.PIN, "M. G. Easton", "Easton's Bible Dictionary", 1897)
        self.assertEqual((c["via"], c["via_url"]), (ccel.VIA, "https://ccel.org/ccel/easton/ebd2"))
        self.assertIn("ccel.org/ccel/easton/ebd2", c["attribution"])
        self.assertTrue(c["license"].lower().startswith("public domain"))

    def test_notice_section_lists_each_pin(self):
        text = "\n".join(ccel.notice_lines())
        self.assertIn("Christian Classics Ethereal Library", text)
        self.assertIn("https://ccel.org/ccel/easton/ebd2", text)


class Easton(unittest.TestCase):
    """The whole downloaded work (kept gzipped in sources/ccel/) against counts made apart from the parser."""

    def test_pin_and_counts(self):
        data = ccel.raw("easton/ebd2")  # also checks the pinned SHA-256
        self.assertEqual(hashlib.sha256(data).hexdigest(), ccel.load_pin("easton/ebd2")["sha256"])
        text = data.decode("utf-8")
        body = text[text.index('<div1 title="Easton'):text.index('<div1 title="Indexes"')]
        ctx = ccel.Ctx()
        pairs = ccel.glossary(ccel.parse(data), ctx)
        self.assertEqual(len(pairs), len(re.findall(r"<term\b", body)), 3964)
        self.assertEqual(ctx.refs, len(re.findall(r"<scripRef\b", body)))
        self.assertEqual(ctx.refs, 23630)
        self.assertEqual(len(ctx.notes), len(re.findall(r"<note\b", body)))

    def test_import_matches_the_committed_content(self):
        import json
        entries, tally = ccel.convert("easton/ebd2", ccel.raw("easton/ebd2"))
        committed = json.loads((ROOT / "content" / "lexicon" / "easton" / "dictionary.json").read_text(encoding="utf-8"))
        self.assertEqual(entries, committed)
        self.assertEqual(tally["linked"] + tally["left as text"], tally["refs"])


SCHAFF = b"""<ThML><ThML.body>
<div1 title="PREFACE"><h1>PREFACE</h1><p>Not an entry.</p></div1>
<div1 title="A"><h1>A</h1>
<p><strong>AA'RON</strong> (<em>lofty</em>), brother. <scripRef osisRef="Bible.asv:Exod.6.20">Ex 6:20</scripRef>.</p>
<p>Second paragraph.<note n="1" place="foot"><p>A note.</p></note></p>
<ol><li><p>First item.</p></li><li><p>Last item.</p>
<p><strong>AB'BA</strong> (<em>father</em>), nested in the list.</p></li></ol>
<p><strong>II</strong> a Roman numeral is a section of the article, not a headword.</p>
<table><tr><td>Kings</td><td>Queen</td></tr></table>
<p><strong>AB'BA</strong> again.</p></div1>
<div1 title="APPENDIX"><h1>APPENDIX</h1><p><strong>NOT</strong> an entry.</p></div1>
</ThML.body></ThML>"""


class TestSchaff(unittest.TestCase):
    def test_entries(self):
        got = ccel.entries_schaff("schaff/x", SCHAFF, ccel.Ctx(ccel.linker({("Exod", 6): 30}, {"linked": 0, "left as text": 0})))
        self.assertEqual([e["word"] for e in got], ["Aa'ron", "Ab'ba", "Ab'ba"])
        self.assertIn("{Exod.6.20|Ex 6:20}", got[0]["definition"])  # "Bible.asv:" osisRef is read
        self.assertIn("Second paragraph.\n[1] A note.\n\u2022 First item.\n\u2022 Last item.", got[0]["definition"])
        self.assertTrue(got[1]["definition"].startswith("AB'BA (*father*), nested in the list."))
        self.assertIn("II a Roman numeral", got[1]["definition"])
        self.assertIn("Kings\u2003Queen", got[1]["definition"])
        self.assertNotIn("Not an entry", str(got))

    def test_stylesheet_before_the_root_is_thml(self):
        ccel.check_thml(b'<?xml version="1.0"?>\n<!DOCTYPE ThML PUBLIC "x" "y">\n<?xml-stylesheet type="text/xml"\n href="a" ?>\n <?xml-stylesheet href="b" ?>\n<!-- c -->\n<ThML>')
        with self.assertRaises(ccel.CcelError):
            ccel.check_thml(b'<?xml version="1.0"?><?xml-stylesheet href="b" ?><html>')


class TestNewWorks(unittest.TestCase):
    def test_committed_content(self):
        import json
        for work in ("hitchcock/bible_names", "schaff/dictionarybible"):
            entries, _ = ccel.convert(work, ccel.raw(work))
            spec = ccel.WORKS[work]
            committed = json.loads((ROOT / "content" / "lexicon" / spec["id"] / "dictionary.json").read_text(encoding="utf-8"))
            self.assertEqual(entries, committed)
            self.assertEqual(ccel.load_pin(work)["tier"], "A")


if __name__ == "__main__":
    unittest.main()
