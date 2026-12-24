"""Strong's numbers that came with a translation's source file (not with a Hebrew or Greek text). Standard library only.

They were made by automatic alignment upstream and much of it is wrong: in the Berean Standard Bible "In", "God" and
"earth" of Genesis 1:1 all carry the number for "heaven", and where Hebrew and English number verses differently
(many psalms) some files carry the numbers of a neighbouring verse. The converter copies them faithfully, so
build.py drops the ones that can be shown to be unreliable, using the Hebrew and Greek of the same verse:

  * a whole verse, when under 70% of its numbers occur in the original verse, or when they fit the verse that has
    the same number in Hebrew counting better than the right one;
  * a number that does not occur in the original verse (or there is no original verse);
  * any number on an article, pronoun, preposition, conjunction or auxiliary verb: these were right far too seldom;
  * a number contradicted by the word itself: the word is normally tagged otherwise in this text, or (English) is a
    King James rendering of another word of the verse and not of this one, and that other word is there.

What remains is still not checked word by word, and the site says so. The check at the end of filter_tags() stops
the build when a text's tags still disagree with a few words whose Hebrew or Greek is known.
"""
import collections
import re

FUNCTION_WORDS = {
    "en": set("a an the and or nor but if so than then as that this these those of to in on at by for from with unto upon into "
              "is am are was were be been being have has had hath do does did doth will would shall should may might can could let "
              "not no i me my mine we us our you your thou thee thy thine ye he him his she her hers it its they them their "
              "who whom whose which what when where there here".split()),
    "es": set("el la los las lo un una unos unas de del al a en y e o u ni pero si que como cuando donde porque pues por para "
              "con sin sobre entre hasta desde ante no se me te nos os le les mi mis tu tus su sus yo tú él ella ellos ellas "
              "nosotros vosotros este esta estos estas ese esa esos esas eso esto aquel aquella es son era eran fue fueron "
              "ser sea ha han he has había habían".split()),
}
# Texts whose source numbers are too wrong to repair, so none are shown. French Segond (eBible fraLSG): in the source file
# "terre" never carries H776, the Hebrew for earth, and in Genesis 1:1 it carries the number for heaven.
UNRELIABLE = {"lsg1910"}
# Words whose original is not in doubt, to measure what is left. {language: {word: Strong's numbers}}
ANCHORS = {
    "en": {"god": "H430 G2316", "earth": "H776 G1093", "heaven": "H8064 G3772", "heavens": "H8064 G3772", "king": "H4428 G935",
           "son": "H1121 G5207", "father": "H1 G3962", "house": "H1004 G3624 G3614", "water": "H4325 G5204", "city": "H5892 G4172"},
    "es": {"dios": "H430 G2316", "tierra": "H776 G1093", "cielos": "H8064 G3772", "rey": "H4428 G935", "hijo": "H1121 G5207",
           "padre": "H1 G3962", "casa": "H1004 G3624 G3614", "aguas": "H4325 G5204", "ciudad": "H5892 G4172"},
}
VERSE_FIT = 0.7  # least share of a verse's numbers that its original must have
FLOOR = 0.85  # least share of anchor words that must carry their own word's number


def bare(word):
    return re.sub(r"^\W+|\W+$", "", word).lower()


def stem(word):
    """As stem() in site/js/core/data.js."""
    x = re.sub(r"[^a-z]", "", word.lower())
    for pattern, repl in ((r"ies$", "y"), (r"(ing|ed|eth|est|es|s|ly)$", ""), (r"e$", ""), (r"(.)\1$", r"\1")):
        y = re.sub(pattern, repl, x)
        if len(y) >= 3:
            x = y
    return x


def verse_ids(books):
    """{(book, chapter, verse): {Strong's numbers}} of a tagged text."""
    out = {}
    for b, chapters in books.items():
        for c, chapter in enumerate(chapters, 1):
            for v, verse in enumerate(chapter, 1):
                if isinstance(verse, list):
                    out[(b, c, v)] = {s for t in verse if len(t) > 2 for s in t[2].split()}
    return out


def _tagged(books):
    """((book, chapter, verse), tokens) of every verse that has at least one number."""
    for b, chapters in books.items():
        for c, chapter in enumerate(chapters, 1):
            for v, verse in enumerate(chapter, 1):
                if isinstance(verse, list) and any(len(t) > 2 and t[2] for t in verse):
                    yield (b, c, v), verse


def _habits(books, original):
    """{word: number} for words that this text nearly always tags the same way."""
    seen = collections.defaultdict(collections.Counter)
    for ref, verse in _tagged(books):
        for t in verse:
            for sid in (t[2].split() if len(t) > 2 else []):
                if sid in original.get(ref, ()):
                    seen[(bare(t[0]), sid[0])][sid] += 1
    out = {}
    for key, counts in seen.items():
        sid, n = counts.most_common(1)[0]
        if n >= 20 and n >= 0.6 * sum(counts.values()):
            out[key] = sid
    return out


def remove_tags(books):
    """Take every number off `books` in place. The words and what follows them stay as they are."""
    for _, verse in list(_tagged(books)):
        for t in verse:
            if len(t) > 2:
                t[2] = ""
            while len(t) > 1 and not t[-1]:
                t.pop()


def filter_tags(books, lang, original, hebrew_numbered, renderings):
    """Remove unreliable numbers from `books` in place. `original` and `hebrew_numbered` are verse_ids() of the Hebrew
    and Greek under English and under their own verse numbers; `renderings` maps a number to the stems of its King
    James renderings. Returns (numbers before, numbers kept, anchor words, anchor words right)."""
    habits = _habits(books, original)
    function = FUNCTION_WORDS.get(lang, set())
    anchors = {w: set(ids.split()) for w, ids in ANCHORS.get(lang, {}).items()}
    before = kept = seen = right = 0
    for ref, verse in list(_tagged(books)):
        have = original.get(ref, set())
        ids = [s for t in verse if len(t) > 2 for s in t[2].split()]
        before += len(ids)
        fit = sum(s in have for s in ids) / len(ids)
        shifted = sum(s in hebrew_numbered.get(ref, ()) for s in ids) / len(ids) > fit
        for t in verse:
            if len(t) < 3 or not t[2]:
                continue
            word = bare(t[0])
            mine = [] if fit < VERSE_FIT or shifted or word in function else [s for s in t[2].split() if s in have]
            if mine:
                st = stem(word) if lang == "en" else ""
                if not any(st in renderings.get(s, ()) for s in mine):
                    usual = [habits.get((word, L)) for L in "HG"]
                    if any(u and u in have and u not in mine for u in usual) or any(st in renderings.get(s, ()) for s in have):
                        mine = []
            t[2] = " ".join(mine)
            kept += len(mine)
            expected = anchors.get(word, set()) & have
            if mine and expected:
                seen += 1
                right += bool(expected & set(mine))
            while len(t) > 1 and not t[-1]:
                t.pop()
    return before, kept, seen, right
