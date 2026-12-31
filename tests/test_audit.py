import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import audit  # noqa: E402

XML = b"<doc><head>skip me</head><p>In the beginning<note>a footnote</note> God created.</p><p>The <term>earth</term> was void.</p></doc>"


def run(*shown, paragraph_check=True, segments=None, allowed=()):
    stream = audit.Stream(segments or audit.read_xml(XML))
    units = [(str(i), s) for i, s in enumerate(shown)]
    return audit.audit(units, stream, allowed, paragraph_check)[0]


class AuditTest(unittest.TestCase):
    def test_same_text_with_a_note_left_out(self):
        n = run("In the beginning God created.", "The *earth* was void.")
        self.assertEqual((n["same words"], n["DIFFERENT"], n["spacing"], n["paragraphs joined"], n["paragraph split"]), (2, 0, 0, 0, 0))

    def test_a_marked_reference_reads_as_its_own_words(self):
        nodes = [["p", ["See ", ["r", "Luke.24.16", ["xxiv. ", ["i", ["16"]]]], "."]]]
        self.assertEqual("".join(s for k, s in audit.pieces(nodes) if k == "text"), "See xxiv. 16.")

    def test_a_changed_word_is_reported(self):
        self.assertEqual(run("In the beginning God made.")["DIFFERENT"], 1)

    def test_spacing_paragraphs_joined_and_split(self):
        self.assertEqual(run("In thebeginning God created.")["spacing"], 1)
        self.assertEqual(run("In the beginning God created. The earth was void.")["paragraphs joined"], 1)
        self.assertEqual(run("In the beginning", "God created.")["paragraph split"], 2)
        self.assertEqual(run("In the beginning", "God created.", paragraph_check=False)["paragraph split"], 0)

    def test_text_not_shown_is_counted(self):
        self.assertGreater(run("The earth was void.")["source characters not shown"], 0)

    def test_words_the_site_adds_need_a_pattern(self):
        self.assertEqual(run("Variant readings")["DIFFERENT"], 1)
        self.assertEqual(run("Variant readings", allowed=["^Variant readings$"])["added by the site"], 1)

    def test_quick_absence_test_never_denies_a_present_string(self):
        stream = audit.Stream(["abcdefghij" * 3 + "klmnopqrstuvwxyz0123456789ABCDEFGHIJ"])
        for a in range(len(stream.text) - 30):
            self.assertTrue(stream.maybe(stream.text[a:a + 30]))

    def test_numbers_held_in_attributes(self):
        segments = audit.read_xml(b'<e><sense n="1">father</sense></e>', {"sense": ["n", "{}."]})
        self.assertEqual(run("1. father", segments=segments)["DIFFERENT"], 0)

    def test_csv_with_tabs_and_quotes(self):
        segments = audit.read_table(b'"a"\t"b"\n"the ""word"""\t"x"\n', "csv")
        self.assertEqual(run('the "word"', segments=segments)["DIFFERENT"], 0)

    def test_beta_code(self):
        self.assertEqual(audit.greek("lo/gos *a)ba/s"), "λόγος Ἀβάς")

    def test_large_source_is_searched_by_its_word_starts(self):
        old, audit.LARGE = audit.LARGE, 10
        try:
            stream = audit.Stream(["alpha beta gamma. delta epsilon (zeta) eta"])
            stream.scans = 1
            self.assertEqual(stream.find("deltaepsilon", 10_000_000), stream.text.index("delta"))
            self.assertEqual(stream.find("zeta)", 10_000_000), stream.text.index("zeta"))  # starts mid-word
            self.assertEqual(stream.longest_prefix("gammaXX")[0], 5)
        finally:
            audit.LARGE = old

    def test_verses_out_of_order(self):
        a, b = "a" * 40, "b" * 40
        stream = audit.Stream([f"{a} {b}"])
        n = audit.audit([("Gen.1.1", b), ("Gen.1.2", a)], stream, paragraph_check=False, order_check=True)[0]
        self.assertEqual(n["out of order"], 1)

    def test_psalm_titles_are_counted_over_the_book(self):
        titles = ["A Psalm of David.", "A Psalm of David."]
        self.assertEqual(audit.missing_titles(titles, "A Psalm of David. The Lord"), [("APsalmofDavid.", 2, 1)])
        self.assertEqual(audit.missing_titles(titles, "A Psalm of David. x A Psalm of David."), [])

    def test_a_title_that_is_not_counted_does_not_run_into_the_next(self):
        usfx = ('<usfx><book id="PSA"><c id="119"/><d>ALEPH.</d><c id="120"/><d>A Song.</d></book></usfx>')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.xml"
            path.write_text(usfx)
            self.assertEqual(audit.psalm_titles([path], "usfx"), ["A Song."])
            self.assertEqual(audit.psalm_titles([path], "usfx-lxx"), ["ALEPH.", "A Song."])

    def test_a_title_the_site_braces_is_formatting(self):
        stream = audit.Stream(["Blessed are they. A Psalm of David.", "Lord, how many are my foes."])
        n = audit.audit([("Ps.3.1", "{A Psalm of David.} Lord, how many are my foes.")], stream, order_check=True)[0]
        self.assertEqual((n["formatting only"], n["DIFFERENT"]), (1, 0))

    def test_a_listed_correction_must_still_match(self):
        row = {"work": "text/x", "place": "Ps.1.1", "source": "Blessed is man", "published": "Blessed is the man"}
        units = [("Ps.1.1", "Blessed is the man")]
        stream = audit.Stream(["Blessed is man"])
        left, used, stale = audit.apply_listed(units, [row], stream, {"Ps.1.1": "Blessed is man"})
        self.assertEqual((left, used, stale), ([], [row], []))
        # the source was put right: the row is out of date, and says so
        stale = audit.apply_listed(units, [row], stream, {"Ps.1.1": "Blessed is the man"})[2]
        self.assertEqual([s[0] for s in stale], ["listed correction does not match"])
        # the site no longer shows the listed words
        stale = audit.apply_listed([("Ps.1.1", "Blessed is man")], [row], stream, {"Ps.1.1": "Blessed is man"})[2]
        self.assertEqual(len(stale), 1)

    def test_a_corrected_note_is_taken_out_only_where_it_is_listed(self):
        row = {"work": "dict/x", "place": "En-gedi, Jer", "source": "26:24", "published": "26:24 [corrected: 25:24]"}
        stream = audit.Stream(["see Jeremiah 26:24."])
        units = [("engedi ¶1", "see Jeremiah 26:24 [corrected: 25:24]."), ("lydia ¶1", "26:24 [corrected: 25:24]")]
        left, used, stale = audit.apply_listed(units, [row], stream)
        self.assertEqual(left[0][1], "see Jeremiah 26:24.")
        self.assertEqual(left[1][1], "26:24 [corrected: 25:24]")
        self.assertEqual((len(used), stale), (1, []))

    def test_known_findings_are_held_exactly(self):
        n = {"source characters not shown": 3}
        one = audit.fingerprint(n, [("different", "a", "x", "")])
        self.assertNotEqual(one["different"], audit.fingerprint(n, [("different", "a", "y", "")])["different"])
        self.assertEqual(one["source not shown"], (3, "-"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.tsv"
            audit.write_baseline(path, {"dict/x": one})
            self.assertEqual(audit.read_baseline(path), {"dict/x": one})

    def test_the_errata_list_is_well_formed(self):
        rows = audit.corrections.rows()
        self.assertTrue(audit.corrections.references())
        self.assertIn("Neh.7.73", audit.corrections.verses("text/arb-vd"))
        self.assertTrue(all(r["source"] != r["published"] for r in rows))

    def test_formatting_is_told_apart_from_words(self):
        stream = audit.Stream(["He said `go' to them"])
        n = audit.audit([("1", "He said \u2018go\u2019 to them"), ("2", "He said run to them")], stream)[0]
        self.assertEqual((n["formatting only"], n["DIFFERENT"]), (1, 1))

    def test_titles_drawn_above_a_psalm_count_as_shown(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "text" / "x"
            folder.mkdir(parents=True)
            (folder / "Ps.extra.json").write_text(json.dumps({"t": {"3": "A Psalm of David."}, "h": {"119.9": ["BETH"]}}))
            self.assertEqual(list(audit.shown_titles(Path(tmp), "x")), ["A Psalm of David.", "BETH"])

    def test_sword_entries_are_not_read_as_notes(self):
        import io, struct, zipfile
        data = b"KEY\r\n<p>alpha<note>aside</note> beta</p>"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("mods.d/x.conf", "ModDrv=RawLD\n")
            z.writestr("m/x.dat", data)
            z.writestr("m/x.idx", struct.pack("<IH", 0, len(data)))
        with zipfile.ZipFile(buf) as z:
            segments = audit.read_sword(z)
        self.assertEqual(run("alpha beta", segments=segments)["DIFFERENT"], 0)


if __name__ == "__main__":
    unittest.main()
