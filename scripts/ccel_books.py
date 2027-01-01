"""CCEL books and sermon collections added 2026-12-25, ThML -> content/guide/ (Books) and content/sermon/.

    python3 scripts/ccel.py import ccel-edersheim-temple ccel-edwards-sermons
    python3 scripts/verify/ccel_library.py

The text is the file's own, paragraph for paragraph, with its headings, tables and footnotes (`[n] text` after the
paragraph that holds them). Lines of verse stay on their own lines. CCEL's title pages and generated indexes are left
out, and whatever else `skip` names. A book's words are shown plain, except that a
Scripture reference CCEL marks becomes {Book.ch.v|the words printed} (ccel.quoting_linker), which the reader opens.
A sermon collection is cut into sermons at the divisions `split` names; the rest of the front matter is left out.
"""
import base64
import collections
import hashlib
import json
import re
import xml.etree.ElementTree as ET

import ccel
import ccel_guides
import oldwords
import sword
from ccel_commentary import CCEL_OWN, DIV

OWN = re.compile(CCEL_OWN.pattern + r"|^(cover page|contents|content page|colophon|advertisement|supplemental information)$", re.I)


def book(work, order, name, short, author, title, year, description, **more):
    return {"work": work, "order": order, "name": name, "short": short, "author": author, "title": title, "year": year,
            "description": description, **more}


BOOKS = {
    "ccel-edersheim-temple": book("edersheim/temple", 40, "Edersheim: The Temple", "The Temple", "Alfred Edersheim",
                                  "The Temple: Its Ministry and Services", "1874", "Alfred Edersheim on the temple and its services in the time of Jesus."),
    "ccel-edersheim-sketches": book("edersheim/sketches", 41, "Edersheim: Sketches of Jewish Social Life", "Sketches", "Alfred Edersheim",
                                    "Sketches of Jewish Social Life", "1876", "Alfred Edersheim on daily life among the Jews in the time of Jesus."),
    "ccel-oxford-helps": book("oxford/helps", 42, "Helps to the Study of the Bible (Oxford)", "Oxford Helps", "Oxford University Press",
                              "Helps to the Study of the Bible", "before 1913", "Oxford's summaries, tables and word lists for Bible study."),
    "ccel-gray-cwc": book("gray_jm/cwc", 43, "Gray: Christian Workers' Commentary", "Gray", "James M. Gray",
                          "Christian Workers' Commentary on the Old and New Testaments", 1915,
                          "James M. Gray's short commentary on the whole Bible, with questions (1915)."),
    "ccel-gray-synthetic": book("gray_jm/synthetic", 44, "Gray: Synthetic Bible Studies", "Synthetic Studies", "James M. Gray",
                                "Synthetic Bible Studies", "early 1900s", "James M. Gray's studies of each book of the Bible as a whole."),
    "ccel-berkhof-nt": book("berkhof/newtestament", 45, "Berkhof: Introduction to the New Testament", "Berkhof", "Louis Berkhof",
                            "Introduction to the New Testament", 1915, "Louis Berkhof's introduction to the books of the New Testament."),
    "ccel-deane-pseudepig": book("deane/pseudepig", 46, "Deane: Pseudepigrapha", "Deane", "William J. Deane", "Pseudepigrapha", 1891,
                                 "William Deane's account of Jewish and early Christian writings that are not part of the Bible."),
    "ccel-burgon-mark": book("burgon/mark", 47, "Burgon: The Last Twelve Verses of Mark", "Burgon: Mark", "John W. Burgon",
                             "The Last Twelve Verses of the Gospel According to S. Mark", 1871,
                             "John Burgon's defence of Mark 16:9-20, one side of a debate about the text."),
    "ccel-burgon-corruption": book("burgon/corruption", 48, "Burgon: Causes of the Corruption of the Traditional Text", "Burgon: Corruption",
                                   "John W. Burgon", "The Causes of the Corruption of the Traditional Text of the Holy Gospels", 1896,
                                   "John Burgon on how he held the Gospel text was corrupted, one side of a debate about the text."),
    "ccel-burgon-inspiration": book("burgon/inspiration", 49, "Burgon: Inspiration and Interpretation", "Burgon: Inspiration", "John W. Burgon",
                                    "Inspiration and Interpretation", 1861, "John Burgon's sermons and remarks on the inspiration of Scripture."),
    "ccel-tischendorf-gospels": book("tischendorf/gospels", 50, "Tischendorf: When Were Our Gospels Written?", "Tischendorf",
                                     "Constantin von Tischendorf", "When Were Our Gospels Written?", "1866",
                                     "Tischendorf on the dates of the Gospels and his discovery of Codex Sinaiticus."),
    "ccel-tischendorf-origins": book("tischendorf/origins", 51, "Tischendorf: Origin of the Four Gospels", "Tischendorf: Origin",
                                     "Constantin von Tischendorf", "Origin of the Four Gospels", "1867", "Tischendorf on where the four Gospels came from."),
    "ccel-maclaren-david": book("maclaren/david", 52, "Maclaren: The Life of David", "Life of David", "Alexander Maclaren", "The Life of David",
                                1903, "Alexander Maclaren's life of David as his Psalms reflect it."),
    "ccel-meyer-homily": book("meyer/homily2", 53, "Meyer: Our Daily Homily (1 Samuel to Job)", "Daily Homily", "F. B. Meyer",
                              "Our Daily Homily, 1 Samuel to Job", "1890s", "F. B. Meyer's short daily readings from 1 Samuel to Job."),
    "ccel-torrey-pray": book("torrey/pray", 54, "Torrey: How to Pray", "How to Pray", "R. A. Torrey", "How to Pray", 1900, "R. A. Torrey on prayer."),
    "ccel-torrey-holy-spirit": book("torrey/work_holy_spirit", 55, "Torrey: The Person and Work of the Holy Spirit", "Holy Spirit",
                                    "R. A. Torrey", "The Person and Work of the Holy Spirit", 1910, "R. A. Torrey on the Holy Spirit."),
    "ccel-jowett-brooks": book("jowett/brooks", 56, "Jowett: Brooks by the Traveller's Way", "Brooks", "John Henry Jowett",
                               "Brooks by the Traveller's Way", 1902, "Devotional studies by J. H. Jowett."),
    "ccel-jowett-passion": book("jowett/passion", 57, "Jowett: The Passion for Souls", "Passion for Souls", "John Henry Jowett",
                                "The Passion for Souls", 1905, "J. H. Jowett on the Christian's care for others."),
    "ccel-jowett-silver": book("jowett/silverlining", 58, "Jowett: The Silver Lining", "Silver Lining", "John Henry Jowett", "The Silver Lining", 1907,
                               "J. H. Jowett's messages of hope. CCEL's page images cut off the ends of some lines on page 160."),
    "ccel-jowett-matter": book("jowett/mattermost", 59, "Jowett: Things that Matter Most", "Things that Matter", "John Henry Jowett",
                               "Things That Matter Most", 1913, "Devotional papers by J. H. Jowett."),
    "ccel-jowett-friend": book("jowett/friendonroad", 60, "Jowett: The Friend on the Road", "Friend on the Road", "John Henry Jowett",
                               "The Friend on the Road and Other Studies in the Gospels", 1922, "J. H. Jowett's studies in the Gospels."),
    "ccel-spurgeon-commenting": book("spurgeon/comment", 61, "Spurgeon: Commenting and Commentaries", "Commenting", "C. H. Spurgeon",
                                     "Commenting and Commentaries", 1876, "C. H. Spurgeon's two lectures on using commentaries. CCEL's copy does not include the catalogue of commentaries.",
                                     category="Preaching"),
    # theology textbooks, chosen by the owner 2026-12-25
    "ccel-aquinas-summa": book("aquinas/summa", 70, "Aquinas: Summa Theologica", "Summa Theologica", "Thomas Aquinas",
        "Summa Theologica", "1265-1274",
        "Thomas Aquinas, Catholic. The translation by the Fathers of the English Dominican Province (Benziger edition of 1947).", category="Theology", depth=3),
    "ccel-schmid-theology": book("schmid/theology", 71, "Schmid: Doctrinal Theology", "Schmid", "Heinrich Schmid",
        "The Doctrinal Theology of the Evangelical Lutheran Church", "1899",
        "Lutheran. Heinrich Schmid, translated by Charles A. Hay and Henry E. Jacobs, third edition.", category="Theology", depth=3, skip=r"^preface to reprint edition$"),
    "ccel-hodge-theology-1": book("hodge/theology1", 72, "Hodge: Systematic Theology, volume 1", "Hodge 1", "Charles Hodge",
        "Systematic Theology, volume 1", "1871-1873",
        "Charles Hodge, Presbyterian. Volume 1 of 3.", category="Theology", depth=3, skip=r"^title$"),
    "ccel-hodge-theology-2": book("hodge/theology2", 73, "Hodge: Systematic Theology, volume 2", "Hodge 2", "Charles Hodge",
        "Systematic Theology, volume 2", "1871-1873",
        "Charles Hodge, Presbyterian. Volume 2 of 3.", category="Theology", depth=3, skip=r"^title$"),
    "ccel-hodge-theology-3": book("hodge/theology3", 74, "Hodge: Systematic Theology, volume 3", "Hodge 3", "Charles Hodge",
        "Systematic Theology, volume 3", "1871-1873",
        "Charles Hodge, Presbyterian. Volume 3 of 3.", category="Theology", depth=3, skip=r"^title$"),
    "ccel-butler-analogy": book("butler/analogy", 75, "Butler: The Analogy of Religion", "Analogy of Religion", "Joseph Butler",
        "The Analogy of Religion", "1736",
        "Joseph Butler, Anglican. A defence of natural and revealed religion, with an account of the author by Samuel Halifax.", category="Theology", depth=3),
    # chosen by the owner 2026-12-29 from the list of further public-domain works
    "ccel-watson-divinity": book("watson/divinity", 80, "Watson: A Body of Divinity", "Body of Divinity", "Thomas Watson",
        "A Body of Divinity", "1692", "Thomas Watson, Puritan. Sermons on the Westminster Catechism, with a memoir compiled by C. H. Spurgeon. The edition's style was modernised by its later editor.",
        category="Theology", skip=r"^a body of divinity$"),
    "ccel-watson-commandments": book("watson/commandments", 81, "Watson: The Ten Commandments", "Ten Commandments", "Thomas Watson",
        "The Ten Commandments", "1692", "Thomas Watson, Puritan, on the Ten Commandments, the law and sin, and the way of salvation.", category="Christian living"),
    "ccel-watson-beatitudes": book("watson/beatitudes", 82, "Watson: The Beatitudes", "Beatitudes", "Thomas Watson",
        "The Beatitudes: An Exposition of Matthew 5:1-12", "1660", "Thomas Watson, Puritan, on Matthew 5:1-12.", category="Bible history and study"),
    "ccel-ryle-holiness": book("ryle/holiness", 83, "Ryle: Holiness", "Holiness", "J. C. Ryle",
        "Holiness: Its Nature, Hindrances, Difficulties, and Roots", "1879", "J. C. Ryle, Anglican, on holiness (the James Clarke printing of 1952).", category="Christian living"),
    "ccel-ryle-upper-room": book("ryle/upper_room", 84, "Ryle: The Upper Room", "Upper Room", "J. C. Ryle",
        "The Upper Room: Being a Few Truths for the Times", "1888", "Papers and addresses by J. C. Ryle, Anglican.", category="Christian living"),
    "ccel-spurgeon-all-of-grace": book("spurgeon/grace", 85, "Spurgeon: All of Grace", "All of Grace", "C. H. Spurgeon",
        "All of Grace", "1886", "C. H. Spurgeon on salvation by grace, for those seeking it.", category="Christian living"),
    "ccel-spurgeon-checkbook": book("spurgeon/checkbook", 86, "Spurgeon: Faith's Checkbook", "Faith's Checkbook", "C. H. Spurgeon",
        "Faith's Checkbook", "1888", "C. H. Spurgeon's daily promises with short comments, a page for each month.", category="Prayer and devotion", depth=1),
    "ccel-murray-school-of-prayer": book("murray/prayer", 87, "Murray: With Christ in the School of Prayer", "School of Prayer", "Andrew Murray",
        "With Christ in the School of Prayer", "1885", "Andrew Murray's lessons on prayer.", category="Prayer and devotion"),
    "ccel-bonar-way-of-peace": book("bonar/peace", 88, "Bonar: God's Way of Peace", "Way of Peace", "Horatius Bonar",
        "God's Way of Peace", "1862", "Horatius Bonar, Church of Scotland tradition, for those anxious about their salvation.", category="Christian living"),
    "ccel-boston-crook": book("boston/crook", 89, "Boston: The Crook in the Lot", "Crook in the Lot", "Thomas Boston",
        "The Crook in the Lot", "1737", "Thomas Boston, Church of Scotland, on affliction and God's providence.", category="Christian living"),
    "ccel-flavel-method-of-grace": book("flavel/grace", 90, "Flavel: The Method of Grace", "Method of Grace", "John Flavel",
        "The Method of Grace in the Gospel Redemption", "1681", "John Flavel, Puritan. Sermons on how redemption is applied to the soul.", category="Theology"),
    "ccel-baxter-unconverted": book("baxter/unconverted", 91, "Baxter: A Call to the Unconverted", "Call to the Unconverted", "Richard Baxter",
        "A Call to the Unconverted to Turn and Live", "1658", "Richard Baxter's appeal to turn to God (the York printing of 1795).", category="Christian classics"),
    "ccel-gordon-talks-jesus": book("gordon/talksjesus", 92, "Gordon: Quiet Talks About Jesus", "Quiet Talks: Jesus", "S. D. Gordon",
        "Quiet Talks About Jesus", "1906", "S. D. Gordon's talks on the purpose, person and life of Jesus.", category="Life of Jesus"),
    "ccel-gordon-talks-power": book("gordon/talkspower", 93, "Gordon: Quiet Talks on Power", "Quiet Talks: Power", "S. D. Gordon",
        "Quiet Talks on Power", "1903", "S. D. Gordon's talks on spiritual power.", category="Christian living"),
    "ccel-westcott-hebrews": book("westcott/epistlehebrews", 94, "Westcott: The Epistle to the Hebrews", "Westcott: Hebrews", "B. F. Westcott",
        "The Epistle to the Hebrews", "1892", "B. F. Westcott's commentary on the Greek text of Hebrews. CCEL's text is a machine reading of page scans with errors, most in the Greek and the textual notes; check the printed book before quoting.",
        category="Bible history and study"),
    "ccel-denney-death-of-christ": book("denney/christ_death", 95, "Denney: The Death of Christ", "Death of Christ", "James Denney",
        "The Death of Christ", "1911", "James Denney, Presbyterian, on the death of Christ in the New Testament. A modern reprint's foreword is left out.",
        category="Theology", skip=r"^forward$"),
    "ccel-bavinck-revelation": book("bavinck/revelation", 96, "Bavinck: The Philosophy of Revelation", "Philosophy of Revelation", "Herman Bavinck",
        "The Philosophy of Revelation", "1909", "Herman Bavinck, Reformed. The Stone Lectures for 1908-1909.", category="Theology"),
    "ccel-anselm-basic-works": book("anselm/basic_works", 97, "Anselm: Proslogium, Monologium and Cur Deus Homo", "Anselm", "Anselm of Canterbury",
        "Proslogium; Monologium; An Appendix in Behalf of the Fool; and Cur Deus Homo", "1903",
        "Anselm of Canterbury (1033-1109). Cur Deus Homo asks why God became man. The Open Court edition: Sidney Norton Deane's translation of the first works, James Gardiner Vose's of Cur Deus Homo.",
        category="Theology"),
    "ccel-ramsay-paul": book("ramsay/paul_roman", 98, "Ramsay: St. Paul the Traveller and the Roman Citizen", "Paul the Traveller", "W. M. Ramsay",
        "St. Paul the Traveller and the Roman Citizen", "1895", "W. M. Ramsay on the journeys of Paul in Acts (tenth edition, 1907).",
        category="Bible history and study"),
    "ccel-ramsay-bethlehem": book("ramsay/bethlehem", 99, "Ramsay: Was Christ Born in Bethlehem?", "Born in Bethlehem?", "W. M. Ramsay",
        "Was Christ Born in Bethlehem? A Study on the Credibility of St. Luke", "1898", "W. M. Ramsay on Luke's account of the birth of Jesus.",
        category="Bible history and study"),
    # Bible study aids chosen by the owner 2027-01-01
    "ccel-bruce-training-twelve": book("bruce/twelve", 100, "Bruce: The Training of the Twelve", "Training of the Twelve", "A. B. Bruce",
        "The Training of the Twelve", "1871; second edition", "A. B. Bruce, Scottish Free Church, on how Jesus taught his disciples. The text of the second edition; a modern reprint's foreword is left out.",
        category="Life of Jesus", skip=r"^forward by olan hendrix$"),
    "ccel-swete-greek-ot": book("swete/greekot", 101, "Swete: Introduction to the Old Testament in Greek", "Swete", "H. B. Swete",
        "An Introduction to the Old Testament in Greek", "1900; revised 1914",
        "H. B. Swete on the Septuagint: its history, manuscripts, books and use. Revised by R. R. Ottley, with the Letter of Aristeas edited by H. St J. Thackeray (Cambridge, 1914).",
        category="Text and translations", depth=2, pictures=True),
}


# Schaff's Creeds of Christendom, in David Schaff's revision of 1931 (public domain in the United States from 2027-01-01).
# Not "books": they are listed with the creeds and catechisms. The descriptions name the creeds so the Library finds them.
def creeds(volume, order, short, description, **more):
    return book(f"schaff/creeds{volume}", order, f"Schaff: Creeds of Christendom, {short}", f"Creeds {volume}", "Philip Schaff",
                f"The Creeds of Christendom, volume {volume}", "1931", description, book=False, **more)


SHARP_NOTE = ("These are historic statements, to be tested by Scripture. Christians disagree with them on several points, "
              "and they use the sharp language of their century about other churches.")

BOOKS.update({
    "ccel-schaff-creeds-history": creeds(1, 10, "volume 1: history",
        "Philip Schaff's history of the creeds and confessions of the churches, volume 1 of Creeds of Christendom."),
    "ccel-schaff-creeds-greek-latin": creeds(2, 11, "volume 2: Greek and Latin creeds",
        "Apostles' Creed, Nicene Creed, Chalcedon Definition (Chalcedonian Creed), Athanasian Creed, Canons and Decrees of the "
        "Council of Trent, and the Orthodox (Philaret) Longer Catechism, with translations. Facsimile pictures are left out.",
        depth=3, notice=SHARP_NOTE),
    "ccel-schaff-creeds-protestant": creeds(3, 12, "volume 3: Protestant creeds",
        "Augsburg Confession, Formula of Concord, Second Helvetic Confession, Belgic Confession, Thirty-Nine Articles, "
        "Arminian Articles, Methodist Articles of Religion, Westminster Confession, Baptist confessions and others, with "
        "translations. Facsimile pictures are left out.", notice=SHARP_NOTE),
})


def sermons(work, order, name, short, category, author, title, year, description, split=(), skip=None, levels=()):
    return {"works": [work] if isinstance(work, str) else work, "order": order, "name": name, "short": short, "category": category, "author": author, "title": title, "year": year,
            "description": description, "split": split, "skip": skip}


SERMONS = {
    "edwards-sermons": sermons("edwards/sermons", 6, "Jonathan Edwards: Select Sermons", "Edwards", "Congregationalist", "Jonathan Edwards",
                               "Select Sermons", "1700s", "Sermons of Jonathan Edwards."),
    # a division named in `split` is not one sermon: each of its own divisions is
    "latimer-sermons": sermons("latimer/sermons", 7, "Hugh Latimer: Sermons", "Latimer", "Anglican (English Reformation)", "Hugh Latimer",
                               "Sermons", "1529-1550", "Sermons of the English reformer Hugh Latimer.",
                               split=("Sermons on the Card", "Sermons Preached Before King Edward the Sixth."), skip=r"^prefatory material\.?$"),
    "luther-sermons": sermons("luther/sermons", 8, "Martin Luther: Sermons", "Luther", "Lutheran", "Martin Luther", "Assorted Sermons",
                              "1500s", "A few of Martin Luther's sermons, in the English edition of 1906-1909."),
    "torrey-revival": sermons("torrey/revival", 9, "R. A. Torrey: Revival Addresses", "Torrey", "Evangelical", "R. A. Torrey", "Revival Addresses",
                              1903, "Addresses R. A. Torrey gave in evangelistic meetings.", split=("REVIVAL ADDRESSES",), skip=r"^(note|introduction)$"),
    # CCEL has no volume 5
    "south-sermons": sermons([f"south_robert/sermons0{n}" for n in (1, 2, 3, 4, 6, 7)], 10, "Robert South: Sermons", "South", "Anglican",
                             "Robert South", "Sermons Preached Upon Several Occasions", "1600s",
                             "Robert South's sermons, volumes 1 to 4, 6 and 7 of the Oxford edition of 1823.", split=("Sermons", "Appendix"),
                             skip=r"^(prefatory material|alterations|index to .*)$"),
}


class Plain(ccel_guides.Pages):
    """The guide walker, with lines of verse kept apart and CCEL's divisions (and the work's `skip`) left out."""

    def __init__(self, skip=None):
        super().__init__({}, collections.Counter())
        self.tally = collections.Counter()
        ref = ccel.quoting_linker(sword.kjv_counts(), self.tally)

        def link(osis, label):
            to = ref(osis, label)
            return "{%s|%s}" % (to, label.replace("|", "/")) if to else None
        self.ctx = ccel.Ctx(link)  # a book prints its words as they are; a reference in them can be opened
        self.skip = re.compile(skip, re.I) if skip else None

    def walk(self, e):
        if DIV.fullmatch(e.tag):
            title = " ".join(e.attrib.get("title", "").split()).rstrip(".")
            if OWN.match(title) or (self.skip and self.skip.match(title)):
                self.dropped.append(title)
                return
        if e.tag == "verse":
            before = len(self.ctx.notes)
            lines = [ccel.inline(x, self.ctx) for x in e.iter("l")]
            if lines:
                self.add(["p", "\n".join(x for x in lines if x)])
                for n, note in zip([x.get("n", "") for x in e.iter("note")], self.ctx.notes[before:]):
                    self.add(["p", f"[{n}] {note}"])
                return
        super().walk(e)


MARK = re.compile(r"\{([\^_])\|([^{}]*)\}")
PICTURES = ccel.RAW  # a work's are in <author>--<work>-pictures/


def pictures(work):
    """{address in the ThML: data: URI} of the work's pictures, each file checked against its recorded SHA-256."""
    folder = PICTURES / (ccel.slug(work) + "-pictures")
    out = {}
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        want, name = line.split("  ")
        data = (folder / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != want:
            raise ccel.CcelError(f"{folder / name} differs from SHA256SUMS")
        uri = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        out[f"/ccel/{work}/files/{name}"] = out[f"files/{name}"] = uri  # the ThML writes one address the short way
    return out


def unlinked(text):
    return re.sub(r"\{[^{}|]+\|([^{}]*)\}", r"\1", text)


def plain(text):
    """A book's text as printed: no italic marks of ours, and the asterisk the parser set aside put back."""
    return text.replace("*", "").replace("\u2217", "*")


def note_paragraphs(body):
    """Put a blank line between the paragraphs of a footnote, which the parser would otherwise run into one."""
    for note in body.iter("note"):
        paras = [c for c in note.iter() if c.tag in ("p", "li", "td")]  # a table in a footnote: each cell apart
        for p in paras[:-1]:
            p.append(ET.Element("br"))
            p.append(ET.Element("br"))


def convert_book(spec_id, data):
    w = Plain(BOOKS[spec_id].get("skip"))
    if BOOKS[spec_id].get("pictures"):
        w.ctx.pictures = pictures(BOOKS[spec_id]["work"])
    w.depth = BOOKS[spec_id].get("depth", w.depth)
    body = ccel.parse(data).find("ThML.body")
    if BOOKS[spec_id]["order"] >= 80 or BOOKS[spec_id].get("book") is False:  # a footnote of several paragraphs keeps them (books added from 2026-12-29 on)
        note_paragraphs(body)
    w.walk(body)
    pages = [p for p in w.pages if p["blocks"]]
    part, size, seen, out = 0, 0, collections.Counter(), []
    for n, p in enumerate(pages):
        blocks = [["table", [[plain(c) for c in row] for row in v]] if k == "table" else [k, plain(v)] for k, v in p["blocks"]]
        length = len(json.dumps(blocks, ensure_ascii=False))
        if size and size + length > ccel_guides.PART_SIZE:
            part, size = part + 1, 0
        size += length
        seen[p["title"]] += 1
        title = p["title"] + (f" ({seen[p['title']]})" if seen[p["title"]] > 1 else "")
        if spec_id == oldwords.GUIDE and p["title"] == oldwords.TITLE:  # a table the word look-up reads: left as plain words
            blocks = [[k, [[unlinked(c) for c in row] for row in v] if k == "table" else unlinked(v)] for k, v in blocks]
        out.append({"id": f"{n:03d}", "title": title, "group": p["group"], "part": f"p{part:02d}", "blocks": blocks})
    notice = BOOKS[spec_id].get("notice")
    return {**({"notice": notice} if notice else {}), "pages": out}, w.dropped


def units(root, spec):
    """The divisions that hold one sermon each, in order."""
    body = root.find("ThML.body")
    skip = re.compile(spec["skip"], re.I) if spec["skip"] else None
    out = []
    for d1 in body.findall("div1"):
        title = " ".join(d1.get("title", "").split()).rstrip(".")
        if OWN.match(title.rstrip(".")) or (skip and skip.match(title.rstrip("."))):
            continue
        if title in [s.rstrip(".") for s in spec["split"]]:
            if any("".join(c.itertext()).strip() for c in d1 if c.tag in ("p", "blockquote", "verse")):
                out.append(("opening", d1))
            for d2 in d1.findall("div2"):
                name = " ".join(d2.get("title", "").split()).rstrip(".")
                if not (OWN.match(name) or (skip and skip.match(name))):
                    out.append((title, d2))
        else:
            out.append(("", d1))
    return out


def per_line(text):
    """The sermon viewer reads *emphasis* inside one line only."""
    return re.sub(r"\*([^*]+)\*", lambda m: "\n".join(f"*{x}*" if x else x for x in m[1].split("\n")), text)


def printed_at_head(div):
    """An element like a scripRef for "...\u201d\u2014Psalm xiv. 1" after the text quoted at the head (Torrey marks no passage), or None."""
    import canon
    names = {**{v.lower(): k for k, v in canon.NAMES.items()}, "psalm": "Ps"}
    for m in [re.search(r"\u2014\s*((?:[1-3] )?[A-Z][a-z]+(?: of Solomon)?)\.? ([ivxlc]+)\. (\d+)", " ".join("".join(div.itertext()).split())[:700])]:
        if m and m[1].lower() in names:
            n, last = 0, 0
            for ch in reversed(m[2]):
                v = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[ch]
                n, last = (n - v, last) if v < last else (n + v, v)
            return ET.Element("scripRef", osisRef=f"{names[m[1].lower()]}.{n}.{m[3]}", passage=m[0].lstrip("\u2014"))
    return None


def reference(div, counts):
    """(printed reference, [osis]) of the first passage the file marks for the sermon, else of a reference at its head."""
    found = next(iter(div.iter("scripCom")), None)
    if found is None:
        head = [e for e in div if e.tag in ("p", "blockquote", "h3", "h4")][:3]
        found = next((r for e in head for r in e.iter("scripRef")), None)
    if found is None:
        found = printed_at_head(div)
    if found is None:
        return "", []
    osis = re.sub(r"Bible(?:\.\w+)?:", "", found.get("osisRef", "")).split()[:1]
    for o in osis:
        for part in o.split("-"):
            a = part.split(".")
            if len(a) < 2 or not all(x.isdigit() for x in a[1:]) or (a[0], int(a[1])) not in counts \
                    or (len(a) > 2 and not 0 < int(a[2]) <= counts[(a[0], int(a[1]))]):
                return "", []
    printed = found.get("passage", "") or " ".join("".join(found.itertext()).split())
    return (printed, osis) if osis else ("", [])


def convert_sermons(spec_id, data, first=1, vol=0):
    """The sermons of one file, numbered from `first`."""
    import ccel_sermons
    import sword
    spec, counts, out = SERMONS[spec_id], sword.kjv_counts(), []
    for series, div in units(ccel.parse(data), spec):
        w = Plain()
        if series == "opening":  # text that stands before the first sermon of a series: kept, as its own entry
            lead = ET.Element("div1", div.attrib)
            lead.extend(c for c in div if not DIV.fullmatch(c.tag))
            div = lead
        w.walk(div)
        blocks = []
        for p in w.pages:
            for kind, value in p["blocks"]:
                if kind == "table":
                    blocks += [["p", "\u2003".join(c for c in row if c)] for row in value]
                elif kind == "h":
                    blocks.append(["h", 2, value])
                else:
                    blocks.append(["p", per_line(value)])
        if not blocks:
            continue
        blocks = [[*b[:-1], unlinked(b[-1])] for b in blocks]  # the sermon page prints a mark as it stands
        ref, osis = reference(div, counts)
        title = " ".join(div.get("title", "").split()).rstrip(".")
        if title == title.upper():
            roman = re.match(r"([IVXL]+\.)\s+(.*)", title)  # "II. THE ..." keeps its numeral
            title = f"{roman[1]} {ccel_sermons.titled(roman[2])}" if roman else ccel_sermons.titled(title)
        n = str(len(out) + first)
        out.append({"id": n, "n": n, "title": title, "vol": vol, "ref": ref, "osis": osis, "quote": None, "blocks": blocks})
    return out


def _pin(work):
    pin = ccel.load_pin(work)
    if pin["tier"] != "A" and not pin.get("tier_b_confirmation"):
        raise ccel.CcelError(f"{work}: tier {pin['tier']} without a recorded confirmation from CCEL")
    return pin


def import_book(spec_id):
    spec = BOOKS[spec_id]
    pin = _pin(spec["work"])
    guide, dropped = convert_book(spec_id, ccel.raw(spec["work"]))
    d = ccel.CONTENT / "guide" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": spec_id, "type": "guide", "lang": "en", **({"book": True} if spec.get("book", True) else {}), **{k: spec[k] for k in ("name", "short", "order", "description", "category") if k in spec}}
    meta.update(ccel.credit_fields(pin, spec["author"], spec["title"], spec["year"]))
    meta.update(managed="ccel", file="guide.json")
    dump = lambda name, obj: (d / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # noqa: E731
    dump("meta.json", meta)
    dump("guide.json", guide)
    print(f"  {spec_id}: {len(guide['pages'])} pages, {sum(len(p['blocks']) for p in guide['pages'])} blocks; left out {dropped}")


def import_sermons(spec_id):
    spec = SERMONS[spec_id]
    pins = [_pin(work) for work in spec["works"]]
    volumes, total = {}, 0
    for n, work in enumerate(spec["works"]):
        printed = re.search(r"sermons0(\d)$", work)
        number = int(printed[1]) if len(spec["works"]) > 1 and printed else 0
        found = convert_sermons(spec_id, ccel.raw(work), total + 1, number)
        total += len(found)
        volumes[number] = found
    d = ccel.CONTENT / "sermon" / spec_id
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": spec_id, "type": "sermon", "lang": "en", **{k: spec[k] for k in ("name", "short", "order", "description", "category")},
            **ccel.credit_fields(pins[0], spec["author"], spec["title"], spec["year"]), "managed": "ccel"}
    if len(pins) > 1:  # several volumes: credit the author's page
        url = f"{ccel.HOST}/ccel/{spec['works'][0].split('/')[0]}"
        meta.update(via_url=url, source_url=url, attribution=f"{spec['author']}, {spec['title']} ({spec['year']}). Text from the {ccel.VIA}, "
                    f"{url.removeprefix('https://')}. Public domain.")
        meta["volumes"] = [{"title": f"{spec['short']}, volume {v}", "url": ccel.work_url(w), "vol": v} for v, w in zip(volumes, spec["works"])]
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for old in d.glob("vol-*.json"):
        old.unlink()
    for v, found in volumes.items():
        body = {"vol": v, "series": spec["title"], "year": None, "sermons": found}
        (d / f"vol-{v:02d}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    everything = [s for found in volumes.values() for s in found]
    print(f"  {spec_id}: {len(everything)} sermons, {sum(1 for s in everything if s['osis'])} indexed by passage")
