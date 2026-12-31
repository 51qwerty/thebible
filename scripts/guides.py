"""Reading guides: Bible topics, creeds and confessions, and Daily Light. See extras.py.

content/guide/<id>/guide.json: {"notice", "pages": [{"id", "title", "group", "words", "part", "blocks"}]}.
A block is ["h", heading], ["p", text], ["q", text], ["refs", [passages]] (shown with their verses) or
["cite", [passages]] (shown as links only). *words* are emphasis and {Gen.1.1|label} is a reference.
"""
import calendar
import collections
import datetime
import html
import json
import re

import extras
import sword
from lexica import clean
from versify import kjv_counts

CONFIG = extras.ROOT / "config"


def exists(ref, counts):
    ends = [re.fullmatch(r"(\w+)\.(\d+)\.(\d+)", x) for x in ref.split("-")]
    return len(ends) <= 2 and all(m and 0 < int(m[3]) <= counts.get((m[1], int(m[2])), 0) for m in ends)


def checked(refs, where, counts):
    bad = [r for r in refs if not exists(r, counts)]
    if bad:
        raise SystemExit(f"{where}: no such passage: {', '.join(bad)}")
    return refs


def whole(ref, counts):
    """'Gen.1' or 'Job.38-Job.41' -> the same passage with its verses named."""
    m = re.fullmatch(r"(\w+)\.(\d+)(?:-(\w+)\.(\d+))?", ref)
    if not m:
        return ref
    b, c, b2, c2 = m[1], m[2], m[3] or m[1], m[4] or m[2]
    return f"{b}.{c}.1-{b2}.{c2}.{counts.get((b2, int(c2)), 0)}"


def page(pid, title, group, part, blocks, words=None):
    return {"id": pid, "title": title, "group": group, "part": part, **({"words": words} if words else {}), "blocks": blocks}


# ---- Bible topics -----------------------------------------------------------------------------------------------------
def find_help():
    counts = kjv_counts()
    d = json.loads((CONFIG / "help-topics.json").read_text(encoding="utf-8"))
    pages = []
    for t in d["topics"]:
        blocks = [["p", t["note"]]] if t.get("note") else []
        blocks.append(["refs", checked(t["refs"], f"config/help-topics.json: {t['id']}", counts)])
        pages.append(page(t["id"], t["title"], t["group"], "topics", blocks, t["words"]))
    return {"notice": d["notice"], "pages": pages}


# ---- creeds and confessions ----------------------------------------------------------------------------------------
# The Apostles' Creed is read from the Scottish Episcopal Book of Common Prayer (1912), Project Gutenberg 29622.
def apostles():
    text = extras.read("creeds/scottish-prayer-book-1912.txt.gz").decode("utf-8-sig").replace("\r", "")
    start = text.index("I believe in God the Father Almighty")
    end = text.index("Amen.", start) + len("Amen.")
    return [" ".join(x.split()) for x in text[start:end].split("\n\n") if x.strip()]


# Who holds each creed, shown at the top of its page.
USED_BY = {
    "apostles": "Roman Catholic, Anglican, Lutheran, Presbyterian, Methodist, Baptist and other Western churches. The "
                "Eastern Orthodox churches do not use it in worship.",
    "nicene": "Roman Catholic, Eastern Orthodox and Protestant churches. This is the Western wording: the Orthodox do not "
              "accept the words “and the Son”.",
    "athanasian": "Western churches: Roman Catholic, Anglican, Lutheran and Reformed.",
}


# The lines the site writes itself on a creed's page open with this, so that none is read as part of the creed.
SITE_NOTE = "*Note from this site, not part of the creed:*"


def used_by(pid):
    return ["p", f"{SITE_NOTE} Used by: {USED_BY[pid]}"]


def creed(name):
    return json.loads(extras.read(f"creeds/{name}.json.gz"))["Data"]


def paragraphs(text):
    return [["p", " ".join(clean(x).split())] for x in re.split(r"\n\s*\n", text) if x.strip()]


def creeds():
    counts = kjv_counts()
    pages = [page("apostles", "Apostles’ Creed", "Creeds", "creeds",
                  [used_by("apostles")] + [["p", p] for p in apostles()]
                  + [["p", f"{SITE_NOTE} “Catholic” here means the whole Christian church. “Quick” means living."],
                     ["p", f"{SITE_NOTE} Wording from the Book of Common Prayer of the Scottish Episcopal Church (1912)."]])]
    pages.append(page("nicene", "Nicene Creed (381)", "Creeds", "creeds", [used_by("nicene")] + paragraphs(creed("nicene_creed")["Content"])))
    pages.append(page("athanasian", "Athanasian Creed", "Creeds", "creeds", [used_by("athanasian")] + paragraphs(creed("athanasian_creed")["Content"])))
    dropped = 0
    for name, short, group in (("westminster_confession_of_faith", "wcf", "Westminster Confession of Faith (1647) · Presbyterian (Reformed)"),
                               ("london_baptist_1689", "lbc", "Baptist Confession of Faith (1689) · Reformed (Particular) Baptist")):
        for c in creed(name):
            blocks = []
            for s in c["Sections"]:
                blocks.append(["p", f"{s['Section']}. " + " ".join(clean(s["Content"]).split())])
                refs = list(dict.fromkeys(whole(r, counts) for proof in s.get("Proofs") or [] for r in proof.get("References", [])))
                good = [r for r in refs if exists(r, counts)]
                dropped += len(refs) - len(good)
                if good:
                    blocks.append(["cite", good])
            title = c["Title"]
            # the source puts a neighbouring chapter's title on two of them, and misspells a third
            if short == "lbc":
                title = {"20": "Of the Gospel, and of the Extent of the Grace Thereof",
                         "21": "Of Christian Liberty and Liberty of Conscience", "25": "Of Marriage"}.get(c["Chapter"], title)
            pages.append(page(f"{short}-{c['Chapter']}", f"{c['Chapter']}. {title}", group, short, blocks))
    blocks = []
    for q in creed("westminster_shorter_catechism"):
        blocks += [["h", f"{q['Number']}. {clean(q['Question'])}"], ["p", clean(q["Answer"])]]
    pages.append(page("wsc", "Questions 1 to 107", "Westminster Shorter Catechism (1647) · Presbyterian (Reformed)", "wsc", blocks))
    return {"notice": "These are historic statements of what churches have believed and taught, to be tested by Scripture. The "
                      "three creeds are shared widely, though the Eastern Orthodox churches do not accept the words “and the "
                      "Son” in the Nicene Creed. The confessions and the catechism are Reformed (Presbyterian and Baptist): "
                      "Christians disagree with them on several points, for example baptism, church government and "
                      "predestination, and they use the sharp language of their century about other churches.",
            "pages": pages}, dropped


# ---- Daily Light ---------------------------------------------------------------------------------------------------
# Abbreviations this module uses besides the usual ones.
DAILY_FIXES = {"Co 1:11": "Col 1:11"}  # 13 May: "Strengthened with all might" is Colossians
DAILY_BOOKS = {"psa": "Ps", "he": "Heb", "ca": "Song", "1joh": "1John", "mi": "Mic", "is": "Isa", "je": "Jer"}
def references(passage, counts, tally):
    """'Php 3:13,14 Joh 17:24 7:21' -> OSIS passages; a book carries on until another is named."""
    out, book = [], None
    for wrong, right in DAILY_FIXES.items():
        passage = passage.replace(wrong, right)
    passage = re.sub(r"(\d)\.(\d)", r"\1:\2", passage)  # "Ps 142.3"
    for token in re.sub(r"\s*([,:\-])\s*", r"\1", passage).split():
        token = token.strip(".;,")
        if re.fullmatch(r"(?:[1-3])?[A-Za-z]+\.?", token):
            book = sword.BOOKS.get(sword._key(token)) or DAILY_BOOKS.get(sword._key(token))
            if not book:
                tally["unknown book"] += 1
            continue
        chapter, colon, verses = token.partition(":")
        if not colon:  # a book of one chapter is cited by verse
            chapter, verses = "1", chapter
        if not (book and chapter.isdigit()):
            tally["left out"] += 1
            continue
        for part in filter(None, verses.split(",")):
            a, _, z = part.partition("-")
            ref = f"{book}.{chapter}.{a}" + (f"-{book}.{chapter}.{z}" if z and z != a else "")
            if not exists(ref, counts):
                tally["left out"] += 1
                continue
            last = out[-1].split("-")[-1].split(".") if out else None
            if last and last[:2] == [book, chapter] and a.isdigit() and int(last[2]) + 1 == int(a):  # "13,14" is one passage
                out[-1] = f"{out[-1].split('-')[0]}-{book}.{chapter}.{z or a}"
            else:
                out.append(ref)
    return out


def reading(markup, counts, tally):
    """One morning or evening: its paragraphs, then the passages they are taken from."""
    refs = []

    def take(m):
        refs.extend(references(m[1], counts, tally))
        return ""

    markup = re.sub(r"<scripRef passage=\"([^\"]*)\"\s*>.*?</scripRef>", take, markup, flags=re.S)
    blocks = []
    for para in re.split(r"<br\s*/?>\s*<br\s*/?>", markup):
        text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", para)).split())
        if not text:
            continue
        text = re.sub(r"\s*--\s*", " — ", clean(text))
        text = re.sub(r"\[([^\[\]]+)\]", r"*\1*", text)  # words the King James translators supplied
        blocks.append(["p", text])
    return blocks + ([["cite", refs]] if refs else [])


def daily_light():
    counts, tally, pages = kjv_counts(), collections.Counter(), []
    for key, markup in sword.Module("Daily").dictionary():
        if not re.fullmatch(r"\d\d\.\d\d", key):
            continue
        month, day = map(int, key.split("."))
        datetime.date(2024, month, day)  # a real date, 29 February included
        parts = re.split(r"<i>\s*(Morning|Evening)\s*</i>\s*:?", markup)
        blocks = []
        for name, body in zip(parts[1::2], parts[2::2]):
            blocks += [["h", name]] + reading(body, counts, tally)
        if not blocks:
            raise SystemExit(f"Daily Light: nothing read for {key}")
        pages.append(page(key, f"{calendar.month_name[month]} {day}", calendar.month_name[month], key[:2], blocks))
    pages.sort(key=lambda p: p["id"])
    return {"notice": "Daily Light on the Daily Path: a morning and an evening reading made only of verses of Scripture, "
                      "gathered by the family of Samuel Bagster. The wording follows the King James Version with a few older "
                      "words modernised in this digital copy.", "pages": pages}, tally


def build():
    creed_guide, dropped = creeds()
    daily, tally = daily_light()
    help_guide = find_help()
    common = {"type": "guide", "lang": "en", "file": "guide.json"}
    for item_id, guide, meta in (
        ("find-help", help_guide, {
            "name": "Bible Topics: passages on common subjects", "short": "Topics", "order": 1, "help": True,
            "license": "Lists made for this site; topic votes CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "description": "Passages for worry, grief, guilt, fear and other needs. Awaiting the owner’s pastoral review.",
            "attribution": "Passages chosen for this site, starting from topic votes at OpenBible.info (CC BY 4.0).",
            "source_url": "https://www.openbible.info/topics/", "caveat": "Needs the owner’s pastoral review."}),
        ("creeds", creed_guide, {
            "name": "Creeds and Confessions", "short": "Creeds", "order": 2, "license": "Public domain",
            "description": "The Apostles’, Nicene and Athanasian creeds, the Westminster Confession and Shorter Catechism, "
                           "and the Baptist Confession of 1689.",
            "attribution": "Historic texts. Digital copy: NonlinearFruit/Creeds.json Apostles’ Creed: Scottish Book of Common Prayer (1912), Project Gutenberg.",
            "source_url": "https://github.com/NonlinearFruit/Creeds.json", "commit": extras.CREEDS[1]}),
        ("daily-light", daily, {
            "name": "Daily Light on the Daily Path", "short": "Daily Light", "order": 3, "daily": True, "license": "Public domain",
            "description": "A morning and evening reading for every day, made of verses of Scripture.",
            "attribution": "Samuel Bagster and family. Digital text: bf.org, by way of CrossWire's Daily module.",
            "source": "CrossWire SWORD module Daily", "source_url": f"{sword.BASE}/Daily.zip"}),
    ):
        extras.write("guide", item_id, {"meta.json": {"id": item_id, **common, **meta}, "guide.json": guide})
        print(f"  {item_id}: {len(guide['pages'])} pages")
    print(f"  creeds: {dropped} proof references left out; Daily Light: {dict(tally)}")
