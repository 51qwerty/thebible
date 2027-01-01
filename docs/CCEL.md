# CCEL resources: catalogue and plan

Researched 2026-12-22. This page is research and a plan. Nothing was imported and no code changed.

On 2026-12-22 the owner reported that the Christian Classics Ethereal Library (CCEL, [ccel.org](https://ccel.org)) approved republishing its **public-domain** resources on this site, on one condition: every CCEL resource is cited and links back to CCEL. CCEL works that it licenses otherwise stay excluded. This page lists what CCEL offers, which works fit the site, and how to add them. The approval was given to the owner; there is no written copy in the repository. Keep one in `docs/` before the first import.

**Written permission:** the owner holds CCEL's written permission (confirmed 2026-12-22). The owner keeps the document. It is not stored in this repository, and the site doesn't display it; it only shows the credit and link back to CCEL. Whether it covers the tier B works (rights field empty in the file) is the owner's to confirm from its wording.

## Summary

- CCEL publishes each work as ThML (an XML format) at a fixed address. There is no API, bulk download, or SWORD module. The site-wide catalogue is one page.
- 261 candidate files were requested (the first 20 KB of each; 14 works were downloaded whole). 43 are page pictures only (no text), and 8 have no ThML at the expected address. Of the 203 works in the tables below, 125 are new to the site and tier A (rights stated), 59 are new and tier B (rights not stated), and 14 duplicate works the site already has.
- CCEL's copyright page gives **no wording for credit**. This page proposes wording; ask CCEL to confirm it.
- Many files leave the rights field empty. Treat those as "not stated" and get CCEL's confirmation first (tier B below).
- The recommended core adds an estimated 465 files and 100 MB to a built site (3% of the file limit); the optional commentaries add about 100 files and 25 MB.

## How CCEL publishes

| Question | Finding |
|---|---|
| Catalogue | One page lists every ThML work: [ccel.org/index/format/ThML](https://ccel.org/index/format/ThML) (1,311 entries). Browse pages by genre exist: `/index/genre/gen-COM` (commentary), `gen-REF` (reference), `gen-EAR` (early church), `gen-CAT` (creeds), `gen-BIB`, and others. Author pages (`/ccel/<author>`) list every work of one author, including series |
| Work page | `https://ccel.org/ccel/<author>/<work>`. It shows the summary and the download formats. It shows **no rights statement** |
| Files | `https://ccel.org/ccel/<author>/<work>.xml` is the ThML. Also `/ccel/<a>/<w>/cache/<w>.txt`, `.pdf`, and `.doc` (as linked on the Nave page). The ThML is the right source: it keeps headings, notes, and Scripture references (`scripRef` with an `osisRef`) |
| Works with no ThML | Works kept as static HTML (for example `swete/lxx1`, `brenton/lxx2`, `darby/synopsis`, `josephus/works`) answer the `.xml` address with an HTML page and status 200. Check that the body starts with `<ThML` |
| Page pictures | 43 works are scans only: each page is an `<img>` with no text. Examples: Barnes' Old Testament volumes, *Treasury of David* (6 volumes), Hastings' dictionaries |
| Bulk, API, SWORD | None found. The home page links no API and `sitemap.xml` returns 404. CrossWire's SWORD modules of CCEL works (JFB, Wesley, Henry, Calvin, Easton, Hitchcock) say `TextSource` is CCEL; CCEL itself does not publish SWORD modules |
| robots.txt | `User-agent: *` has `Crawl-delay: 10` and no `Disallow`. `meta-externalagent` is disallowed; `Applebot` has a delay of 20 |
| Terms | `https://ccel.org/about/copyright.html` is the only policy page (below). `/about/terms.html` is 404 |
| Rate | No rate limit was met. All requests here were 10 seconds apart (CCEL's crawl delay), with the user agent `bible-study-catalogue-script` and no personal data. About 330 requests in total |
| Range requests | The server accepts `Range` but returns the whole file anyway. Sizes in this page come from the `ETag`, which equals the byte size (checked on 12 files) |

The importer must fetch no faster than one request every 10 seconds. The recommended core (about 110 files, 400 MB) then takes about 20 minutes of waiting plus the download time. Pin each file by SHA-256, as `config/sword.json` does, because CCEL replaces files in place.

## Rights and credit

### What CCEL says

The full text of the [CCEL Copyright Policy](https://ccel.org/about/copyright.html), as fetched on 2026-12-22:

> CCEL Web site: CCEL.org website and special contents copyright 1993-2020 Harry Plantinga. Most of the editions at the Christian Classics Ethereal library are based on books that are public domain in the United States. However, they may have copyrighted introductions, cover art, and other special contents. A few books are under another publisher's copyright and are used by permission; these are noted on the book information page. These books may be used for personal, educational, or non-profit purposes. Contact us for permission to republish CCEL works or to use them commercially. Copyright laws in other countries vary; it may be that some books that are in the public domain in the United States are still under copyright in other countries. Check your local copyright law before copying.

The page says **nothing about how to give credit**, and no other page was found that does. Every ThML file carries the comment `<!-- Copyright Christian Classics Ethereal Library -->`, and the Easton file says its cover art is CC BY-SA 3.0. The importer must drop CCEL's descriptions ("CCEL Staff Writer"), cover art, and acknowledgements pages.

### Proposed credit wording

Not provided by CCEL; ask CCEL to confirm it before launch.

- **Item credit** (`attribution`): `<Author>, <Title> (<year>). Text from the Christian Classics Ethereal Library, ccel.org/ccel/<author>/<work>. Public domain.`
- **Link text**: "Christian Classics Ethereal Library", pointing to the work page `https://ccel.org/ccel/<author>/<work>`.
- **Plain sentence for `NOTICE.md`**: "These works come from the Christian Classics Ethereal Library (https://ccel.org), which approved their republication. Each is public domain; CCEL's own introductions, cover art and descriptions are not included."

### Where the credit shows

| Place | How |
|---|---|
| `meta.json` | `attribution` (sentence above), `license` ("Public domain, as stated by CCEL" for tier A), `source` ("Christian Classics Ethereal Library"), `source_url` (work page) |
| Sources pane | `sources.js` already prints `attribution`, `license`, and a `source_url` link for every item. No change is needed. Add the CCEL class to the filter text |
| In the reader | `commentary.js` prints `source_url` as "source". `lexicon.js`, `reader.js`, `background.js`, and `wordstudy.js` print the credit line without the link. Add one shared helper that adds the CCEL link to all of them. A work pane must never show CCEL text without the link |
| `NOTICE.md` | Add a CCEL section to `scripts/sources.py notices`, fed by a new `config/ccel.json` (work id, work URL, file URL, SHA-256, rights text from the file, date fetched) |
| Handout and print | `handout.js` already joins `attribution` and `source_url`. Check it carries the CCEL link |
| Library tooltip | `license` already shows; no change |

### Rights tiers used below

| Tier | Meaning | Action |
|---|---|---|
| A | The file's `DC.Rights` says "Public Domain" and the work is old enough to be public domain in the US on its own | Import |
| B | `DC.Rights` is empty or missing; the work is old (all before 1920) | Import after CCEL confirms in writing that its approval covers these. Do not guess |
| X | Excluded (a reason is given) | Don't import |

Reprints (Baker, Eerdmans, Hendrickson) of old works are tier A where CCEL says public domain; only the reprint publisher's new introductions could be protected, and the importer takes the work's text only. Outside the US, term lengths differ; the site's other imports apply the same rule.

## Catalogue

The ThML address of a work is `https://ccel.org/ccel/<id>.xml` and its page is `https://ccel.org/ccel/<id>`. Sizes are the ThML file; built figures are estimates (see [Budget](#budget)). "File says" is the file's `DC.Rights`, verified from the header of each file.

### Commentaries (verse-keyed)

| Work | id | Author | Year | File says | MB | On the site? | Tier | Notes from the sample |
|---|---|---|---|---|---|---|---|---|
| Commentary Critical and Explanatory on the Whole Bible | `jamieson/jfb` | Jamieson, Fausset, Brown | 1871 | Public Domain | 35.3 | No (blocked on CCEL until now) | A | Whole downloaded. Text 11.8 MB, 1,236 chapter divisions, a `scripCom` anchor for each verse, 64,008 `scripRef` links, no Greek or Hebrew script |
| Wesley's Notes on the Bible | `wesley/notes` | John Wesley | 1754-65 | Public Domain | 7.6 | No | A | Whole downloaded. 1,233 chapter divisions, only a chapter anchor (`scripCom Matt. i`); verses are numbered in the text ("1. The book of ..."), so verses must be cut by the numbers. File notes that relative references are not marked |
| Barnes' New Testament Notes | `barnes/ntnotes` | Albert Barnes | 1832-51 (header: Baker 1949) | Public Domain | 32.3 | No | A | New Testament only as text. The 19 separate volumes (`barnes/matthew` ... `psalms3`) are page pictures: excluded. CrossWire's Barnes is also New Testament only |
| People's New Testament | `johnson_bw/pnt` | B. W. Johnson | 1891 | Public Domain | 5.8 | No | A | Whole downloaded. 307 sections, 12,679 `osisRef`, 5 notes |
| Calvin's Commentaries (Calvin Translation Society), 45 volumes | `calvin/calcom01` to `calcom45` | John Calvin | 1843-55 (header: Baker 1996) | Public Domain | 74.2 (0.98 to 2.27 each) | Partly: TCP early translations (12 books) | A | `calcom16` downloaded: Isaiah 49-66, which the CrossWire module lacks. 270 notes; Hebrew and Greek script present. `calvin/commentaries` is an index page, not text |
| Catena Aurea: Matthew, Mark | `aquinas/catena1`, `catena2` | Thomas Aquinas, tr. Pusey and others | 1842 | not stated | 3.0 + 1.0 | No | B | `catena1` downloaded. 33 sections, 896 `scripRef`. The `comments` field says "(tr. William Whiston)", which is wrong for this translation; take the translator from the title page. Luke and John are not on CCEL |
| Matthew Henry, Commentary on the Whole Bible, 6 volumes | `henry/mhc1` to `mhc6` | Matthew Henry | 1706-21 | Public domain. May be copied and distributed freely. | 58.4 | **Yes** (complete, from `lyteword/mhenry-complete`) | A | Duplicate. Don't import. The file names its own source (Logos), which the site's copy does not; useful to check against |
| Matthew Henry, Concise Commentary | `henry/mhcc` | Matthew Henry | 1706-21 | Public Domain | 8.0 | No | A | Whole downloaded. 1,189 sections, 8,417 `scripRef`. Low value next to the full work; optional |
| Christian Workers' Commentary | `gray_jm/cwc` | James M. Gray | 1915 | Public Domain | 2.7 | No | A | Short, whole Bible. Not sampled beyond the header |
| From the Talmud and Hebraica | `lightfoot/talmud` | John Lightfoot | 17th c. (header: Hendrickson) | Public Domain | 3.1 | No | A | Header names Hendrickson, a reprint publisher. Check that no new editorial matter is in the text |
| Commentary on Acts; The Four-Fold Gospel | `mcgarvey/acts`, `mcgarvey/gospels` | J. W. McGarvey | 1863, 1914 | Public Domain | 1.4 + 2.3 | No | A | Not sampled beyond the header |
| Expository Thoughts on Matthew | `ryle/matthew` | J. C. Ryle | 1856 | Public Domain | 0.8 | No | A | Matthew only (the other Ryle gospels are not on CCEL) |
| Commentary on Revelation | `bullinger/apocalypse` | E. W. Bullinger | 1909 | Public Domain | 1.8 | No | A | One school's view of the book; label it |
| Expositions of Holy Scripture, 14 volumes | `maclaren/deut` ... `2kings_eccl` | Alexander MacLaren | 1900s | empty | 20.9 | No | B | Sermon-like, by passage. Check for verse anchors in one volume before choosing a viewer |
| The Expositor's Bible, 46 of 48 volumes probed | `<author>/expositor*` | various | 1887-1905 | 11 say Public Domain; 35 empty | 42.5 | No | A for 11, B for 35 | One volume per book, essays rather than notes. Not sampled beyond the header. The two unprobed are `adeney/expositoreznehes` and one other |
| Commentary on Ephesians | `hodge/ephesians` | Charles Hodge | 1856 | empty | 1.1 | No | B | |
| Epistles to the Seven Churches | `trench/7churches` | R. C. Trench | 1861 | empty | 0.9 | No | B | |

### Dictionaries, names, topics

| Work | id | Author | Year | File says | MB | On the site? | Tier | Notes from the sample |
|---|---|---|---|---|---|---|---|---|
| Easton's Bible Dictionary | `easton/ebd2` | M. G. Easton | 1897 | Public Domain | 7.5 | No (the TODO's long-standing item) | A | Whole downloaded. 3,964 entries (`term` then `def`), 23,630 `scripRef` with `osisRef`. Source field "Online Bible". One `added` tag dated 2010. Acknowledgements page (CCEL cover art, CC BY-SA 3.0) must be dropped |
| Hitchcock's Bible Names Dictionary | `hitchcock/bible_names` | R. D. Hitchcock | 1869 | Public Domain | 0.22 | No | A | Whole downloaded. 2,623 entries, each a name and its meaning; no Scripture references |
| A Dictionary of the Bible | `schaff/dictionarybible` | Philip Schaff | not in header (Sunday-School Union) | Public Domain | 9.7 | No | A | Header only; entry structure not sampled. Check the edition date |
| Smith's Bible Dictionary | `smith_w/bibledict` | William Smith | 1884 | Public Domain | 6.8 | **Yes** (CrossWire module, with errata) | A | Whole downloaded. 4,561 entries, 17,392 `scripRef`. Duplicate; use only to cross-check the site's copy |
| Nave's Topical Bible | `nave/bible` | O. J. Nave | 1896 | **empty** | 11.4 | No | B | Whole downloaded. 5,322 `term` marks, 77,934 `scripRef`, all with `osisRef`. Entries are indented outlines (`index2`, `index3`) with CCEL cross links. The CCEL description text must be dropped |
| Torrey's New Topical Textbook | `torrey/ttt` | R. A. Torrey | 1897 | **empty** | 9.1 | **Yes** (CrossWire, from Bible Foundation) | B | Whole downloaded. 623 `term` marks, 38,572 `scripRef`. Duplicate. Compare with the site's copy; don't replace it |

**No lexicons.** CCEL's Greek lexicon (Grimm's Wilke's Clavis, `grimm/greekeng`) and Wigram's concordance are page pictures with no text. The site's Greek and Hebrew lexicons (Abbott-Smith, BDB, Dodson, Strong's) stay as they are.

### Early church, Josephus, Septuagint

| Work | id | Year | File says | MB | On the site? | Tier | Notes from the sample |
|---|---|---|---|---|---|---|---|
| Ante-Nicene Fathers, volumes 1 to 9 (Schaff) | `schaff/anf01` to `anf09` | 1885-96 | Public Domain | 47.7 | No | A | `anf01` downloaded: 864 treatise divisions, 4,917 footnotes, 3,005 Scripture references, 5,763 Greek and 115 Hebrew letters. File comment: Greek and Hebrew checked against page scans of a Hendrickson reprint. `anf10` (index) is page pictures |
| Nicene and Post-Nicene Fathers, series 1, volumes 1 to 14 | `schaff/npnf101` to `npnf114` | 1886-90 | Public Domain | 61.0 | No | A | Augustine, and Chrysostom's homilies on Matthew, John, Acts, Romans, and Paul's letters (volumes 10 to 14), which are the closest to commentary |
| NPNF, series 2, volumes 1 to 14 | `schaff/npnf201` to `npnf214` | 1890-1900 | Public Domain | 55.1 | No | A | Eusebius, Athanasius, Jerome, the Councils. Volume 14 is the Seven Ecumenical Councils |
| Demonstration of the Apostolic Preaching | `irenaeus/demonstr` | 1920 | Public Domain | 0.45 | No | A | Header has no publication date; check the translation's date |
| Josephus: The Complete Works | `josephus/complete` | 1737 | Public Domain | 5.0 | **Yes** (Perseus, CC BY-SA 4.0, with Greek) | A | Whole downloaded. Whiston's translation; 683 `scripRef`, 871 notes. Duplicate |
| The Apostolic Fathers (Lake) | `lake/fathers2` | 1912-13 | Public Domain | 0.83 | **Yes** (Perseus, CC BY-SA 4.0) | A | Duplicate |
| Works of Philo Judaeus | `philo/works` | 1854-55 | not probed | not probed | No | ? | In the catalogue index only. Probe before planning |
| Early Christian Fathers (Richardson) | `richardson/fathers` | 1953 | Public Domain | 1.3 | No | X | New translation of 1953 "without a copyright notice"; the Library of Christian Classics. Not clearly public domain |

### Creeds and catechisms

| Work | id | Year | File says | MB | On the site? | Tier |
|---|---|---|---|---|---|---|
| Creeds of Christendom, volumes 1 to 3 (Schaff) | `schaff/creeds1` to `creeds3` | 1877-89 | Public Domain | 14.8 | No | A, but the header of volumes 1 and 2 says "Sixth Edition" (a 1931 revision exists). Confirm which text this is before import |
| Heidelberg Catechism | `anonymous/heidelberg` | 1563 | Public Domain | 0.66 | No | A (translator not named in the header) |
| Westminster Larger Catechism | `anonymous/westminster2` | 1647 | Public Domain | 0.11 | No | A |
| Canons of Dort | `anonymous/canonsofdort` | 1619 | Public Domain | 0.10 | No | A |
| Luther's Small Catechism | `luther/smallcat` | 1529 | Public Domain | 0.04 | No | A (translator not named) |
| Puritan Catechism | `spurgeon/catechism` | 1855 | Public Domain | 0.08 | No | A |
| Westminster Shorter Catechism; Westminster Confession; 1689 Baptist Confession | `anonymous/westminster1`, `westminster3`, `bcf` | 1647, 1689 | PD; empty; empty | 0.03, 0.11, 0.65 | **Yes** (all three, in `creeds`) | Duplicate |
| Two Short Catechisms (Owen); What is Catechism? (Ursinus) | `owen/catechisms`, `ursinus/catechism` | 17th, 16th c. | empty | 0.3, 0.03 | No | B; low value |
| Historic Creeds and Confessions | `brannan/hstcrcon` | modern compilation | Public Domain | 0.56 | No | X: compiled by a living editor; rights unclear |

### Bible study and background

| Work | id | Year | File says | MB | On the site? | Tier | Notes |
|---|---|---|---|---|---|---|---|
| Life and Times of Jesus the Messiah | `edersheim/lifetimes` | 1883 | Public Domain | 6.7 | No (OCR only in BOOKS.md) | A | Header names Eerdmans 1953 (a reprint). Clean text; this fixes the OCR gap in [Books](BOOKS.md) |
| Sketches of Jewish Social Life | `edersheim/sketches` | 1876 | Public Domain | 0.72 | No (OCR only) | A | |
| The Temple: Its Ministry and Services | `edersheim/temple` | 1874 | empty | 0.87 | No (OCR only) | B | |
| Helps to the Study of the Bible | `oxford/helps` | edition not in header | Public Domain | 13.5 | No | A, but the edition date is missing; Oxford revised it into the 1930s. Confirm before import |
| Synthetic Bible Studies | `gray_jm/synthetic` | 1906 | Public Domain | 1.0 | No | A |
| Origin of the New Testament | `harnack/origin_nt` | 1925 | Public Domain | 0.55 | No | A (translation date not in header) |
| Introduction to the New Testament | `berkhof/newtestament` | not in header | Public Domain | 0.89 | No | A, but the date is missing; Berkhof's text may be later than 1930. Confirm |
| Burgon: Causes of Corruption; Last Twelve Verses of Mark; Inspiration and Interpretation | `burgon/corruption`, `mark`, `inspiration` | 1861-96 | Public Domain | 1.2, 1.6, 1.5 | No | A. One side of a textual dispute; label it |
| Tischendorf: When Were Our Gospels Written?; Origin of the Four Gospels | `tischendorf/gospels`, `origins` | 1865-67 | empty | 0.17, 0.43 | No | B |
| Pseudepigrapha (Deane) | `deane/pseudepig` | 1891 | Public Domain | 0.87 | No | A |
| Scrivener, Plain Introduction (2 volumes) | `scrivener/ntcrit1`, `ntcrit2` | 1894 | Public Domain | 0.08 each | No | X: page pictures |

### Counts

| Group | Works in the tables | Tier A, new | Tier B, new | Duplicates of the site | Excluded |
|---|---|---|---|---|---|
| Commentaries | 126 | 66 | 53 | 7 (Henry: 6 volumes and the concise) | 0 (the 31 page-picture and 3 copyright commentaries are not in these tables) |
| Dictionaries, names, topics | 6 | 3 | 1 (Nave) | 2 (Smith, Torrey) | 0 |
| Early church, Josephus | 42 | 38 | 0 | 2 (Josephus, Lake) | 1 (Richardson); Philo not probed |
| Creeds and catechisms | 14 | 8 | 2 | 3 | 1 (Brannan) |
| Bible study and background | 15 | 10 | 3 | 0 | 2 (Scrivener, pictures) |
| **Total** | **203** | **125** | **59** | **14** | **4** |

The Henry concise commentary is not a copy of the site's work but adds little; it is optional. Tier B in commentaries: MacLaren (14), the Expositor's Bible (35), Catena Aurea (2), Hodge, Trench. Counts come from file headers, not from reading every file.

## Excluded

| Category | Why |
|---|---|
| Page-picture works (43): Barnes Old Testament and the 12 separate New Testament volumes (19), *Treasury of David* (6), Cook's *Bible Commentary* (3), Pusey's *Minor Prophets* (2), Cyril on Luke, Hastings' dictionaries (6), Grimm, Wigram, Scrivener (2), Charles' *Apocrypha and Pseudepigrapha*, ANF 10 | The file holds only page images. Importing needs OCR, which the site doesn't use |
| Copyrighted or doubtful: Leupold, *Genesis* (the file prints "Copyright, 1942"), Newell, *Romans* (1938), Moffat's James, Peter and Jude (1928), Richardson (1953), Outler's *Confessions* (1955), Brannan | Not clearly public domain |
| Possibly not yet public domain: Robertson, *Word Pictures* (1930 to 1933; the 1931 to 1933 parts reach the US public domain only in 2027 to 2029 unless unrenewed) | Hold until the owner decides. Dates per volume were not checked |
| Bible texts (41, `ccel/bible/*`) | The site has Bibles from other sources; CCEL's other-language texts have mixed licenses |
| Hymnals and hymn studies (about 117) | Not Bible text. Revisit only if the owner wants a hymn section |
| Devotional, sermons by others, Spurgeon's *Morning and Evening*, *Daily Light* | The site already has Daily Light and Spurgeon's sermons; devotion is out of scope |
| Systematic theology, church history, Summa, Schaff-Herzog and the Catholic Encyclopedia, Christian biography (Wace), Greek grammars, Doré gallery, fiction, other classics | General theology and general reference are outside this site's focus |
| CCEL's own content: descriptions, "Study Bible", Daily Meditations, the *Eclectic Ethereal Encyclopedia*, cover art | CCEL authored or licenses them separately |

## Library plan

The Library groups come from `site/js/ui/library.js`. Dictionaries and lexicons go in Word Study by language, each on its own; topical works go in Topical Study.

| Work | Library group | Language | Viewer | Importer |
|---|---|---|---|---|
| Easton, Hitchcock, Schaff's Dictionary | **Word Study**, English, three separate entries (type `lexicon`) | en | `lexicon.js` | Same shards as `scripts/dictionaries.py`; `term`/`def` give headword and text |
| Nave | **Topical Study** (add `nave` to the `TOPICAL` set in `library.js`) | en | `lexicon.js` with the references listed per topic | As above, plus an `_index.json` of verse references |
| JFB, Wesley, Barnes, PNT, Calvin (CTS), Catena Aurea, Lightfoot, McGarvey, Ryle, Gray | **Commentary** (each work its own entry) | en | `commentary.js` (verse-keyed chapters) | New ThML commentary importer |
| Calvin CTS | **Commentary**, one entry, "Calvin (Calvin Translation Society)", beside the TCP entry | en | `commentary.js` | As above |
| Expositor's Bible, MacLaren | **Commentary**, one entry per series (not 62 entries) | en | `commentary.js` if verse anchors exist; otherwise **Books** | Decide after sampling one volume |
| ANF, NPNF 1, NPNF 2 | **Background** (three entries; volumes are works, treatises are books) | en | `background.js` | Extend `import_background.py` to read ThML |
| Schaff's *Creeds of Christendom*, catechisms | **Creeds and Reading** (type `guide`) | en | `reader.js` | ThML to blocks, as `books.py` does |
| Edersheim, Helps, Gray, Harnack, Berkhof, Burgon, Tischendorf, Deane | **Books** (`guide`, `book: true`) | en | `reader.js` | ThML to blocks, as `books.py` does |

**Overlaps and the edition to prefer**

| Work | On the site | Prefer |
|---|---|---|
| Calvin | TCP early English (12 books, CC0) | Add the CCEL edition as a second entry. It covers all 45 volumes, including Isaiah 49-66 that CrossWire lacks. Keep both; they are different translations |
| Henry | Complete, from `lyteword` | Keep the site's. Don't import CCEL's |
| Josephus, Apostolic Fathers | Perseus (CC BY-SA 4.0, Greek and English) | Keep the site's: Greek is included. CCEL's Whiston text has no share-alike condition; consider it only if that license becomes a problem |
| Smith, Torrey | CrossWire | Keep the site's. Compare CCEL's as a check on errors |
| Spurgeon's *Treasury* and sermons | Complete | Don't import (the CCEL *Treasury* is page pictures) |
| Catena Aurea | None | CCEL for Matthew and Mark. `lemtom/catena` (CC0) has all four Gospels but is partly derived from CCEL; the owner's approval removes the doubt, so Luke and John could come from there |
| Easton, Hitchcock, Nave, JFB, Wesley, Barnes, ANF, NPNF | None | CCEL |

## Budget

Estimates only; no build was run. They use the ratios in [Storage](STORAGE.md): packed commentary is about 45% of the text size, and bundles are about 256 KB. The built site has about 1,600 of 20,000 files. The 25 MiB limit is not a risk: the largest built file is one bundle (under 1 MB), and a single dictionary search index would stay far below 25 MiB.

| Item | Text MB | Built MB (packed) | Built files |
|---|---|---|---|
| JFB | 11.8 | 6 | 25 |
| Wesley | 5.7 | 3 | 12 |
| Barnes NT | about 13 | 6 | 25 |
| PNT | 2.5 | 1.2 | 6 |
| Calvin CTS (45 volumes) | about 53 | 24 | 95 |
| Catena Aurea (2) | 3 | 1.5 | 7 |
| Easton | 2.7 | 1.5 | 15 |
| Hitchcock | 0.1 | 0.1 | 3 |
| Schaff's Dictionary | about 4 | 2 | 15 |
| Nave | 1.5 | 1 | 10 |
| ANF, NPNF 1, NPNF 2 (37 volumes) | about 100 | 45 | 190 |
| Creeds and catechisms | about 9 | 4 | 20 |
| Study books (12) | about 15 | 7 | 40 |
| **Total of the recommended core** | about 225 | about 100 | **about 465** |
| Expositor's Bible, MacLaren, minor commentaries (optional) | about 55 | 25 | 100 |

Without bundling, JFB alone would be about 1,240 files (one per chapter), so bundling must be in place first. The hosting to-do list says bundling is done but not checked in a browser, and Phase C is on hold. The core plan adds about 465 files (3% of the limit).

## Import order

Effort is for one person, in days, after the first step. Each import needs the checks the site already runs: a pinned SHA-256, and a verify script that compares the output with the raw file.

| # | Step | Tier | Effort | Why this order |
|---|---|---|---|---|
| 0 | Written permission: held by the owner (2026-12-22), kept outside the repo. Remaining: confirm the credit wording and whether tier B is covered | Owner | 0.5 | Tier A work can start; tier B waits for the owner's answer |
| 1 | `scripts/ccel.py`: fetch (10 s apart, pinned), ThML parser, `config/ccel.json`, credit helper in the readers, `NOTICE.md` section | | 3 | Shared by all later steps |
| 2 | Easton and Hitchcock into Word Study; Schaff's Dictionary after checking its date | A | 1.5 | Smallest, clearest rights, and a long-standing gap |
| 3 | JFB and Wesley | A | 2.5 | Both blocked until now; verse anchors in JFB make it easy; Wesley needs verse splitting |
| 4 | Calvin CTS (45 volumes) | A | 2 | Fills Isaiah 49-66 and 30 other books |
| 5 | Barnes NT and People's New Testament | A | 1.5 | Same importer as JFB |
| 6 | Creeds of Christendom, Heidelberg, Larger Catechism, Dort | A | 1.5 | Short; reuses the book reader |
| 7 | ANF and NPNF into Background | A | 5 | Largest; needs treatise boundaries and footnotes |
| 8 | Edersheim and the other study books | A | 2 | After the owner confirms editions |
| 9 | Nave into Topical Study | B | 1.5 | When CCEL confirms blank-rights works; add the id to `library.js` |
| 10 | Catena Aurea (Matthew, Mark) | B | 1 | Same |
| 11 | Expositor's Bible, MacLaren, minor commentaries | A or B | 3 | Optional; last |

Total for steps 1 to 10: about 22 days.

## After the import

Update these pages, which now say otherwise: [Books](BOOKS.md) ("CCEL copies are not used"), [Commentaries](COMMENTARIES.md) (JFB and Wesley "blocked"), [Topical](TOPICAL.md), [Content plan](CONTENT_PLAN.md), and [To-do](TODO.md).

## What was not verified

- The written approval was not seen by the agent that wrote this page; the owner confirmed on 2026-12-22 that they hold it.
- **Rights come from each file's `DC.Rights` field**. The work pages show none. The wording of 35 Expositor's volumes, Nave, Torrey, Catena Aurea, and others is empty, so their status rests on the publication date.
- Only the first 20 KB of about 250 files was read; 14 works were downloaded whole. Text quality (typing errors, missing verses) was not checked beyond structure counts. Reference counts show that the markup is present, not that it is right.
- The 1930 to 1933 dates for *Word Pictures*, the edition of *Helps to the Study of the Bible*, Berkhof, and the sixth edition of *Creeds of Christendom* were not checked against a library catalogue.
- Philo, Lightfoot's *Apostolic Fathers* of CCEL, and the Expositor's Bible volumes not in the probe were not fetched.
- Copyright outside the US was not checked.
- Built sizes and file counts are estimates from ratios; no build was run.

## What was imported (CCEL-03 to CCEL-07)

Only tier A works (the file says "Public Domain"). Raw files are in `sources/ccel/`, pinned in `config/ccel/`. `python3 scripts/ccel.py import <id>` converts them and `python3 scripts/verify/ccel.py` compares every paragraph and footnote with the raw file (the build itself re-checks only the dictionaries and catechisms; run the script after re-importing anything larger); on the day of the import nothing was missing and nothing was added.

| Id | Where on the site | Contents | Raw paragraphs / footnotes checked |
|---|---|---|---|
| `jfb` | Commentary | 66 books, 1,189 chapters | 45,339 / 0 |
| `wesley` | Commentary | 66 books, 1,188 chapters. CCEL's file has no notes on 2 Samuel 24 | 22,255 / 0 |
| `barnes` | Commentary | New Testament | 54,806 / 0 |
| `pnt` | Commentary | New Testament | 7,195 / 5 |
| `calvin-cts` | Commentary | 45 volumes, 48 books | 89,079 / 17,278 |
| `ccel-heidelberg`, `ccel-larger`, `ccel-dort` | Creeds and Reading | Heidelberg Catechism, Larger Catechism, Canons of Dort | 865 / 0 |
| `ccel-anf`, `ccel-npnf1`, `ccel-npnf2` | Background | 37 volumes | 133,045 / 128,621 |

**Left out, on purpose:** CCEL's own title pages, acknowledgements, "About the Electronic Edition" page (JFB) and generated indexes; printed page numbers; the file headers that the Fathers' volumes keep inside their text. A volume's own indexes are kept.

**Changed in form, not in words:** a footnote follows the paragraph that holds it, as `[n] text`; a table row in a commentary is one paragraph; scripture references are links where the site's verse table has the verse; italics inside italics are one level; a literal asterisk is written `∗`; runs of white space are one space.

**Placing comments on verses** (`scripts/ccel_commentary.py`):

- Wesley marks chapters only, so comments are cut at paragraphs that open with a verse number. Proverbs 11 to 30 and a few other chapters have no mark at all and are found by their Roman numeral.
- Barnes leaves some verse 1 comments under the chapter.
- Calvin's harmonies mark each comment with one book. Each section is also shown at its parallel passages in the other books.
- Calvin's volume 34 and a few others write Hebrew or Greek in an old symbol font (`whwkyx lgwyM`); the letters are as in the file.

**Held back:**

- **Schaff, *Creeds of Christendom*:** CCEL's text mentions events of 1928 and 1929, so it is the 1931 revision, which entered the US public domain on 2027-01-01. Added that day, all three volumes, with *Word Pictures* volume 4.
- **Edersheim and the other study books (CCEL-08):** waiting for the owner to confirm editions.
- **Nave, Catena Aurea, Expositor's Bible, MacLaren (CCEL-09 to CCEL-11):** tier B, waiting for CCEL's written confirmation.
- The credit wording is still the proposal above (CCEL-00).

**Also fixed:** the importer lost the space at the edge of an italic word. It had joined two words in one Easton entry.

## Sermon collections (2026-12-24)

Four works, all marked Public Domain in the file, imported by `scripts/ccel_sermons.py` at the owner's request: `wesley/sermons` (141 sermons), `whitefield/sermons` (59), `whyte/pray` (23) and `spurgeon/till_he_come` (22, the last a hymn). Title pages, prefaces, contents and indexes are not included. Check: `python3 scripts/verify/ccel_sermons.py` compares every sermon's text and footnotes with the file.

Faults in the files, shown as they are:

- Till He Come: CCEL ran each text verse into the heading above it; the site puts them on two lines. One empty footnote is skipped. The hymn has no passage.
- Wesley: sermon 52 has no title heading, so it is listed as "Sermon 52".
- Whitefield: ten sermons name no text at their opening and are not indexed by passage. The printed references of sermons 5 (Psalm 14:10-11, really 45:10-11) and 6 (Psalm 55:45, really 105:45) are wrong; the text is unchanged and the sermons are indexed under the right verses.
- Whyte: CCEL's sermon mark for number 3 says Psalm 42:8; the printed text says lxii. 8, which the site uses.
- Stars between stanzas are shown as ∗, as in the other CCEL imports.

## Church history (CCEL-12)

Chosen by the owner on 2026-12-24. All nine files say "Public Domain" (tier A). They are background texts in the library section "Church Fathers and History (not Scripture)", converted by `scripts/ccel_background.py`.

| Id | Contents | Raw paragraphs / footnotes checked |
|---|---|---|
| `ccel-demonstration` | Irenaeus, *Demonstration of the Apostolic Preaching*, tr. J. A. Robinson (1920) | 505 / 302 |
| `ccel-schaff-history` | Schaff, *History of the Christian Church*, volumes 1 and 2 | 7,328 / 2,862 |
| `ccel-robertson` | Robertson, *Sketches of Church History* (1904) | 713 / 0 |
| `ccel-bede` | Bede, *Ecclesiastical History*, Sellar's revised translation (1907). CCEL's file has none of Sellar's footnotes | 824 / 0 |
| `ccel-miller` | Miller, *Short Papers on Church History* (1874) | 1,770 / 116 |
| `ccel-bacon` | Bacon, *A History of American Christianity* (1897) | 1,297 / 261 |
| `ccel-baird` | Baird, *History of the Rise of the Huguenots* (1880) | 3,947 / 1,254 |
| `ccel-wace` | Wace and Piercy, *A Dictionary of Christian Biography* (1911). Each headword is a heading that can be jumped to | 6,692 / 118 |

`scripts/verify/ccel.py` found nothing missing and nothing added. The findings of `scripts/audit.py` for these works are in `config/audit-baseline.tsv`; they were sampled, not all traced. The samples were CCEL's own indexes and descriptions, which are left out, and line breaks or headings that the audit reads differently from the site.

**Not added:** Schaff's volumes 3 to 8 (the rights field is empty, tier B); Foxe's *Book of Martyrs* (no ThML at CCEL); Knox's *History of the Reformation* (the file is a 1949 edition).

## Added 2026-12-24 at the owner's request

- `edersheim/lifetimes` (marked Public Domain; CCEL names an Eerdmans 1953 printing of the 1883 work, which the owner approved): Background, `ccel-edersheim`. `ccel.py verify ccel-edersheim`: 7,343 paragraphs and 6,492 footnotes, none missing.
- `spurgeon/morneve` (marked Public Domain): Creeds and Reading, `spurgeon-morning-evening`, opened at today's page (`scripts/ccel_daily.py`). 732 readings on 366 days; `scripts/verify/ccel_daily.py` finds no differences. This replaces the earlier note that devotionals were out of scope.


## Added 2026-12-25

The owner reported on 2026-12-25 that CCEL has given permission and asks for references back to its site. That replaces the wait for written confirmation on tier B works (rights field empty); each such pin records it in `tier_b_confirmation`. Every work still has to be public domain itself. Every work shown links to its own CCEL page; works in several volumes also record each volume's page in `meta.json` (`volumes`).

| Kind | Ids | Check |
|---|---|---|
| Church history | `ccel-schaff-history`, now volumes 1 to 8 | `scripts/verify/ccel.py` |
| Topics | `nave` | `scripts/verify/ccel.py` |
| Commentaries | `catena-aurea`, `matthew-henry-concise`, `mcgarvey-acts`, `mcgarvey-gospels`, `ryle-matthew`, `lightfoot-talmud`, `hodge-ephesians`, `trench-seven-churches`, `bullinger-revelation`, `jowett-peter`, `meyer-hebrews`, `maclaren`, `expositors-bible` | `scripts/verify/ccel.py` |
| Creeds and reading | `ccel-luther-small`, `ccel-luther-large`, `ccel-spurgeon-catechism` | `scripts/verify/ccel.py` |
| Books | the `BOOKS` of `scripts/ccel_books.py` | `scripts/verify/ccel_library.py` |
| Sermons | `edwards-sermons`, `latimer-sermons`, `luther-sermons`, `torrey-revival`, `south-sermons` | `scripts/verify/ccel_library.py` |

Kept as the files have them:

- The Expositor's Bible, one index line is cut in two at "145 / sq.". Most of its volumes mark only chapters, so a comment opens with its whole chapter.
- Edwards: the file names a modern contributor's outline in one sermon.
- Luther: the files are from the Baker reprint of the 1906-1909 translation; one says some pages are omitted on line.
- Jowett, *The Silver Lining*: CCEL's page images cut off the ends of some lines on page 160.

Two importer faults were fixed on the way: words before a first block inside an element were dropped, and a footnote inside a footnote swapped numbers. Re-importing the earlier works changed none of their text.

Not added:

- Schaff, *Creeds of Christendom*: in US copyright until 2027-01-01 (added that day).
- Jowett, *The School of Calvary*: the file is a 1969 revision.
- Harnack, *The Origin of the New Testament*: public domain, held for the owner because of the author's views.
- Not looked at yet: other CCEL preachers and writers (for example Manton, Charnock, Tillotson, Manning).

## Theology textbooks (2026-12-25)

Chosen by the owner. Library section Books, category Theology (`BOOKS` in `scripts/ccel_books.py`; check: `scripts/verify/ccel_library.py`).

| Id | Work | Notes |
|---|---|---|
| `ccel-aquinas-summa` | Aquinas, *Summa Theologica*, English Dominican translation, Benziger 1947 | Rights field: Public Domain |
| `ccel-schmid-theology` | Schmid, *Doctrinal Theology of the Evangelical Lutheran Church*, 3rd ed. | The 1961 preface to the reprint is left out. The index is Project Wittenberg's file's own |
| `ccel-hodge-theology-1` to `-3` | Charles Hodge, *Systematic Theology* | Rights field empty (tier B) |
| `ccel-butler-analogy` | Butler, *The Analogy of Religion*, with Halifax's account (Carter printing) | Rights field empty (tier B). Used instead of Project Gutenberg 53346, whose editor (Malcom) changed Butler's wording |

CCEL's Hodge has a few scanning errors ("arid" for "and", "must he" for "must be"); they are shown as in the file.

## Study aids (2027-01-01)

Chosen by the owner. Library section Books; check: `scripts/verify/ccel_library.py`.

| Id | Work | Notes |
|---|---|---|
| `ccel-bruce-training-twelve` | A. B. Bruce, *The Training of the Twelve*, second edition | Rights field empty (tier B). The modern foreword by Olan Hendrix and CCEL's indexes are left out. 1,153 paragraphs and 685 footnotes, none missing |
| `ccel-swete-greek-ot` | H. B. Swete, *An Introduction to the Old Testament in Greek*, revised by R. R. Ottley (Cambridge, 1914; CCEL's file is the Hendrickson reprint) | Rights field: Public Domain. The reprint's title page (with the dedication) and CCEL's indexes are left out; the book's own indices stay. 11,190 paragraphs and 1,027 footnotes, none missing |

Swete's file holds symbols, manuscript sigla and uncial lettering as small pictures. They are kept in `sources/ccel/swete--greekot-pictures/` (pinned by `SHA256SUMS`) and put into the page where the file has them, and raised and lowered letters are kept: 762 pictures, 794 raised and 22 lowered, as in the file outside the parts left out. The marks are `{img|…}`, `{^|…}` and `{_|…}`, which `bookText()` in `site/js/viewers/markup.js` draws; the site needs that viewer change. A Scripture reference that holds a raised letter is not linked.

Kept as the files have them: some of CCEL's own page titles for Bruce are misspelled or cut short ("Matthew the Publica", "Docrine", "Sadduces"); the headings in the text are right.
