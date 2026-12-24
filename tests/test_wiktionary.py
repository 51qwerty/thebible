import gzip
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import wiktionary  # noqa: E402


def entry(word, pos="verb", gloss="g", forms=(), form_of=None):
    sense = {"glosses": [gloss]}
    if form_of:
        sense["form_of"] = [{"word": form_of}]
    return {"word": word, "pos": pos, "senses": [sense], "forms": [{"form": f} for f in forms], "lang_code": "en"}


class Convert(unittest.TestCase):
    def test_forms_lead_to_their_headword_and_only_needed_lines_are_kept(self):
        rows = [entry("love", gloss="to hold dear", forms=["loveth"]), entry("begat", gloss="past of beget", form_of="beget"),
                entry("beget", gloss="to father"), entry("zebra", pos="noun")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wiktionary, "CACHE", Path(tmp)):
            with gzip.open(Path(tmp) / "en.jsonl.gz", "wt", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)
            kept = io.BytesIO()
            entries, links = wiktionary.convert("en", {"loveth", "begat"}, kept)
        self.assertEqual(sorted(entries), ["begat", "beget", "love"])
        self.assertEqual(links, {"loveth": ["love"], "begat": ["beget"]})
        self.assertEqual(entries["love"], [["love", "verb", ["to hold dear"]]])
        self.assertEqual([json.loads(x)["word"] for x in kept.getvalue().splitlines()], ["love", "begat", "beget"])


class AncientGreek(unittest.TestCase):
    def test_forms_with_accents_and_sigmas_lead_to_the_lemma(self):
        rows = [entry("λόγος", pos="noun", gloss="word", forms=["λόγου", "λόγους"]), entry("ἀλλά", pos="conj", gloss="but"),
                entry("λόγου", pos="noun", gloss="genitive of λόγος", form_of="λόγος")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wiktionary, "CACHE", Path(tmp)):
            with gzip.open(Path(tmp) / "grc.jsonl.gz", "wt", encoding="utf-8") as f:
                f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            entries, links = wiktionary.convert("grc", {"λογουσ", "αλλ", "λογοσ"}, io.BytesIO())
        self.assertIn("λογοσ", entries)
        self.assertEqual(links["λογουσ"], ["λογοσ"])  # λόγους, with its final sigma
        self.assertNotIn("αλλα", links)



class Fold(unittest.TestCase):
    def test_indian_scripts_keep_their_vowels(self):  # site/js/core/fold.js does the same (tests/wordlookup.test.mjs)
        import lang_rules
        self.assertEqual(lang_rules.fold("दिन", "hi"), "दिन")
        self.assertEqual(lang_rules.fold("ரோம", "ta"), "ரோம")
        self.assertEqual(lang_rules.fold("été", "fr"), "ete")

    def test_accents_that_make_another_letter_are_kept(self):
        import lang_rules
        for word, lang, key in (("Ää", "fi", "ää"), ("ȁć", "hr", "ać"), ("Ọ́rọ̀", "yo", "ọ́rọ̀"), ("ė́", "lt", "ė"),
                                ("\u0645\u06cc\u200c\u0634", "fa", "\u0645\u06cc\u0634")):
            self.assertEqual(lang_rules.fold(word, lang), lang_rules.unicodedata.normalize("NFC", key))


class AddedLanguages(unittest.TestCase):
    def test_vowel_signs_stay_inside_their_word(self):
        self.assertEqual(wiktionary.MARKED_WORD.findall("किताब। ঈশ্বর"), ["किताब", "ঈশ্বর"])

    def test_chinese_headwords_are_found_inside_a_clause(self):
        occurs = wiktionary.matcher("zh", {"起初神创造天地"})
        self.assertTrue(occurs("创造"))
        self.assertFalse(occurs("光明"))


if __name__ == "__main__":
    unittest.main()
