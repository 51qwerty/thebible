# Manuscript images: research

Two rounds by a research agent, 2026-12-14. Licences quoted below were read by the agent unless marked otherwise, and have not been checked again. This is not legal advice. Re-read each item's terms before building.

## What the site shows (built 2026-12-14)

`python3 scripts/manuscripts.py fetch` keeps the holders' indexes in `sources/manuscripts/`; `import` writes `content/manuscript/`. Images stay on the holders' servers.

| Item | Images | Licence | Matched to verses by |
|---|---|---|---|
| Kennicott Bible (1476): all 39 Old Testament books, Hebrew | 858 | CC BY-NC 4.0 | Estimated: see below |
| Codex Sinaiticus, 1911 facsimile: all 27 New Testament books | 267 | Public domain | NTVMR page index |
| Chester Beatty biblical papyri | 568 | CC BY 4.0; only records marked "Out of Copyright" | Record titles. Greek psalm numbers are converted by chapter |
| Codex Bezae, Greek pages | 418 | CC BY-NC 4.0 | NTVMR page index |
| Nash papyrus | 2 | CC BY-NC 4.0 | Hand |
| Washington Gospels, 1912 facsimile | 264 | Public domain | Printed captions read by text recognition. Unreadable or out-of-order pages are left out (John 15 and 17 have no page listed, and other chapters may be missing some pages) |
| Cairo Genizah Bible fragments, Penn (44) | 124 | Public domain; 7 pictures CC BY 4.0 or BY-SA 2.0, said in the caption | Passage in the catalogue title (OPenn TEI) |
| British Library Hebrew Bibles and Targums (16) | 165 | Public domain (OPenn) | Folio where the catalogue says a book or passage begins; first chapter only |
| Codex Tischendorfianus III (Luke, John) and Codex Laudianus (Acts), Bodleian | 755 | CC BY-NC 4.0 | NTVMR page index, by folio |
| Buchanan Bible, Syriac, Cambridge | 62 | CC BY-NC 4.0 | Start of each book, from the manifest |
| Latin: Kk.1.24 (Luke, John), Codex Oxoniensis (Gospels), Selden Supra 30 (Acts) | 7 | CC BY-NC 4.0 | Start of each book, from manifest or catalogue |
| Mark in Coptic and in Arabic (18th to 19th century), Penn | 2 | Public domain | Catalogue summary; first page only |
| Walters Art Museum Gospel books and New Testaments, 14 manuscripts (Greek, Latin, Armenian, Arabic, Ethiopic) | 267 | CC0 (museum's current terms); 2011 TEI files say CC BY-NC-SA 3.0 | Passage in the catalogue's page description (OPenn TEI), `scripts/walters.py` |
| Transcriptions of 130 early Greek New Testament manuscripts (text, not images) | none | CC BY-SA 4.0 | CNTR's verse references, `scripts/cntr.py` |
| Codex Sinaiticus, Old Testament and Apocrypha, transcribed (text, not images) | none; linked to codexsinaiticus.org | CC BY-NC-SA 3.0 | The file's verse numbers, converted from Greek numbering, `scripts/sinaiticus.py` |
| Transcriptions of 300 Greek manuscripts of Galatians, Ephesians and 2 Thessalonians (text, not images) | none; linked to the files on edata.bham.ac.uk | CC BY 4.0 | The files' verse references, `scripts/igntp.py` |
| Codex Bezae, 1899 facsimile (Greek and Latin): Gospels and Acts | 829 | Public domain | Printed captions, read by eye, `scripts/facsimiles.py` |
| Freer Minor Prophets and Genesis papyrus, 1927 facsimile | 126 | Public domain | Printed captions |
| Alexandrinus, Genesis to Ruth, reduced facsimile | 317 | Public domain | Printed captions |
| Alexandrinus New Testament, 1909 facsimile | link to the volume | Public domain | Not matched |
| Codex Sassoon 1053 (about 900), Hebrew Bible | 792 | Public domain | Estimated from reference pages: see "Added 2026-12-28" |
| Damascus Pentateuch (10th century), Hebrew Torah | 458 | Public domain | Estimated from reference pages |
| Petersburg Codex of the Prophets (916), 1876 facsimile | 446 | Public domain | Printed page headings |
| Ambrosian Peshitta (6th to 7th century), Syriac Old Testament, 1876-83 facsimile | 627 | Public domain | Printed and pencilled page headings; chapters only |
| Codex Boernerianus (9th century), Greek and Latin Pauline letters, 1909 facsimile | 198 | Public domain | Pencilled notes; chapters only |
| Freer Psalms, 1917 photographs | 218 | Public domain | Sanders's study of the pages; chapters only |

The CC BY-NC items (Kennicott, Bezae, Nash, the Sinaiticus transcription, the Bodleian and Cambridge ones) must come out if the project ever becomes commercial.

**Kennicott matching.** `config/kennicott-anchors.json` records what was read at the top of the first column of 177 pages, including every page of Psalms. The pages between are placed by the length of the Hebrew text; their captions say "about" and give chapters only. Decorative and blank pages are skipped. On pages not used as anchors the error was at most 0.13 of a page in 24 prose-and-mixed pages plus 5 poetry pages, with one exception (a Psalm 12 page, 0.58), which is why every Psalms page is now read. Neighbouring pages are offered where a chapter could spill onto them. The readings were made once, by Claude from the images, and matched to the text by script; no Hebrew reader has checked them.

**Not covered:** the Apocrypha.

**Links only:** Leningrad, Aleppo, Great Isaiah Scroll, Dead Sea Scrolls, Cairo Geniza, Sinaiticus colour photographs, Vaticanus, P52, P66, P75. The Israel Museum, Sinaiticus and Geniza links did not answer from the build machine, so click them once.

**Added 2026-12-16.** OPenn's read-me and its British Library page, the NTVMR licence page, the Digital Bodleian terms and each Bodleian and Cambridge manifest were read. Bodleian images are linked through IIIF; the terms page does not mention hotlinking. A Cambridge item is used only if its manifest offers CC BY-NC and does not say "All rights reserved". Nothing was matched by looking at a picture. A book-start picture is listed under chapter 1 (or the first chapter of the range the catalogue gives) and nowhere else.

**Links only, added:** P9, P10, P20, P24, P49, P50 (holder pages taken from their Wikimedia Commons file records), the NTVMR, the Bodleian Genesis uncial, five British Library fragments without verse data, a Coptic New Testament selection and Arabic Gospels on OPenn.

**Rejected:**
- Wikimedia Commons papyrus files: sources are mixed (holder pages, CSNTM, books, blogs) and the holders' own terms could not be read from the build machine.
- NTVMR images: no use outside the NTVMR without the holder's permission.
- Cambridge Genizah fragments looked at (T-S 12.182, A1.1, NS 3.21): "All rights reserved" or written permission to put on the web.
- Manchester P52: unchanged (zoomable image all rights reserved).
- Genizah commentaries, midrash and liturgy at Penn; British Library books whose catalogue entry says they are in pieces and gives no verses.

**Not reachable from the build machine** (no terms read, nothing imported): Yale (Beinecke, collections), Harvard, Princeton, Duke, papyri.info, the Met, Cleveland, Art Institute of Chicago, Library of Congress, World Digital Library, e-codices, SLUB Dresden, Heidelberg, Bavarian State Library, Trinity College Dublin, Austrian National Library, Berlin papyri, Trismegistos, Fragmentarium, Princeton Geniza, the Walters site, Morgan, Getty, Wellcome, Europeana, HMML, Smithsonian (Freer). Refused (403): University of Michigan, Gallica, asia.si.edu, Cambridge help pages. These are worth another try elsewhere, above all for Coptic and Syriac fragments.

**P52:** its zoomable image is "All rights reserved"; only the copy from the holder's Download button is CC BY-NC. To show it, download both sides in a browser and add them.

## Terms behind the links

- **Leningrad Codex:** `www.sefaria.org/api/manuscripts/{ref}` returns image and verse range, but no licence. The photographers (West Semitic Research) say [permission must be obtained in writing](https://dornsife.usc.edu/wsrp/for-scholars/) to publish, while Commons labels the same files public domain. **Owner's decision; link until then.**
- **Aleppo Codex:** link. A Commons "public domain" file also credits the Ben Zvi Institute with copyright.
- **Great Isaiah Scroll:** Commons says public domain; the museum's terms are unread. Owner's decision.
- **Vaticanus and P75:** [the Vatican Library](https://digi.vatlib.it/) requires authorisation for any reproduction.
- **Dead Sea Scrolls:** [written permission needed](https://www.deadseascrolls.org.il/terms) beyond single private copies.
- **Sinaiticus:** terms still unverified (site unreachable).

## Private reference copy

`python3 scripts/manuscript_images.py` copies the imported images into `manuscript-images/` (gitignored; `--dest`, `--only`, `--limit`, `--dry-run`). Not for hosting or publishing. Tests: `python3 -m unittest tests/test_manuscript_images.py`.

- One request at a time per host, one a second; Chester Beatty one in 10 seconds, as its robots.txt asks. HTTP 403 or 429 stops that host.
- Terms looked at on 2026-12-16: Bodleian (personal study allowed; nothing found on automated download), Chester Beatty (CC BY 4.0; same), Internet Archive (public domain items; its current terms page could not be read as text, older copies say "scholarship and research purposes only").
- **Held back: Cambridge (Bezae, Nash).** The site terms page answered HTTP 403, and the CC BY-NC grant names images "made available for download", not those on the zoom server. After reading <https://cudl.lib.cam.ac.uk/terms/>: `--accept-terms codex-bezae,nash-papyrus`.
- A new host or a licence other than public domain, CC0 or CC BY is skipped until reviewed.

## Added 2026-12-24

- **Walters.** Rejected on 2026-12-16 for conflicting labels; the owner chose to include it, taking the more open one (CC0: <https://www.thewalters.org/rights-reproductions.aspx>, <https://manuscripts.thewalters.org/?page=help>; CC BY-NC-SA 3.0 in the TEI files). Pages are listed only where the catalogue gives chapter and verse, or says a Gospel opens there. 36 descriptions were read; 14 manuscripts have such pages. No image was compared with its description.
- **CNTR.** `python3 scripts/cntr.py fetch` and `import`; check with `python3 scripts/verify/cntr.py` (41,956 readings, all Greek letters and damaged-letter marks match the source). Only CNTR's "class 1" (continuous Greek New Testament manuscripts) is imported, not its quotations from early writers or its modern editions. Signs follow section 1.2.1 of <https://greekcntr.org/resources/technical.pdf>.
- **NTVMR.** Its robots.txt (read 2026-12-24) disallows `/community/vmr/api/`, which `scripts/manuscripts.py fetch` uses for page indexes. The indexes are already kept in `sources/`; ask INTF before fetching again.
- **Facsimiles.** `python3 scripts/facsimiles.py fetch` reads the caption strip of each page (needs Tesseract) into `sources/facsimiles/`; `import` uses those and `config/facsimiles.json`, which holds every caption that was read from the page image instead: all of Bezae's, and those recognition missed or misread in the other two. A check that each page starts where the one before ends found the misreadings; the breaks left over are printed that way or are gaps in the manuscript. Captions that recognition read without breaking the order were not all looked at.
  - Printed slips corrected: Bezae volume 1, scan page 154 (prints XII.38 for XXII.38); volume 2, scan page 121 (prints IX.19 for XI.19). Bezae's 3 John leaf prints no verses and is not listed.
  - Alexandrinus pages touching Exodus 36 to 39 are captioned in the Greek order, so they are listed under all four chapters and marked "Greek numbering".
  - Not done: the Sinaiticus Old Testament and Freer Deuteronomy to Joshua facsimiles print no verse captions, so their pages would have to be matched by reading the Greek.

## Added 2026-12-28

Six facsimiles and photograph sets from the Internet Archive, all marked public domain there, imported by `scripts/facsimiles.py`. Every page heading and reference page was read once, by Claude from the images; no Hebrew or Syriac reader has checked them.

- **Sassoon and Damascus.** `config/sassoon-anchors.json` (112 pages) and `config/damascus-anchors.json` (61 pages) record the first words of the right-hand column, matched by script to the Westminster Leningrad text. Pages between them are placed by the length of the Hebrew text; their captions say "about", give chapters only and offer neighbouring chapters. Leaving out one reference page at a time and estimating it from the two around it (twice the usual spacing), nine in ten fell within 0.4 of a page; the worst was 1.3. Each book's estimated first page is within one page of the one the uploader lists. 14 pages that were not used as reference pages were read afterwards, and each began inside its captioned chapters.
  - Sassoon: leaves are lost in Genesis 27 to 41 and at the start of Job; pages that are only a strip, or that a gap follows, are listed in "short" in `config/facsimiles.json`.
  - Damascus: begins at Genesis 9:26; the blank pictures that stand for the lost leaf with Exodus 18:1-23 are skipped.
  - Terms: both uploads quote the National Library of Israel as allowing any use, with the credit shown on the site. The library's own pages could not be reached from the build machine, so its terms have not been read there.
- **Petersburg Prophets.** Headings are in Hebrew numbering and are converted to English. One printed slip is corrected: page 285 prints "20,31 - 20,4" and is listed as 20:31-40.
- **Ambrosian Peshitta.** A page is listed from its own chapter to the chapter the next page starts with. Left out: pages with no usable heading, 2 Baruch, and Josephus. 4 Maccabees has two pictures that appear out of order and are kept as headed.
- **Boernerianus.** The notes are pencilled on right-hand pages; the left-hand page takes the chapter of the right-hand page before it. The note for 1 Timothy 6 is faint.
- **Freer Psalms.** Each photograph carries Sanders's page number; where each psalm starts was taken from his transcription. A page is listed under the psalm running on to it as well, so a caption can include one psalm too many. Greek numbers are converted to English.

## Added 2026-12-29: printed editions

Five printed editions from the Internet Archive, imported by `scripts/facsimiles.py`. They are **not photographs of the manuscripts**, and each name and description on the site says so. All are public domain in the United States by date of publication (1845 to 1910).

| Item | Pages listed | Matched by | Scan |
|---|---|---|---|
| Sinai Syriac Gospels, A. S. Lewis, 1910 | 267 | Printed page headings (verses) | `oldsyriacgospels00lewirich` |
| Curetonian Gospels, F. C. Burkitt, 1904, volume 1: Syriac and facing English | 534 | Running heads (chapters only) | `evangeliondameph0001fcra` |
| Codex Ephraemi, Old Testament leaves, Tischendorf, 1845 | 127 | Printed captions | `codexephraemisyr00tisc` |
| Codex Claromontanus, Tischendorf, 1852 | 531 | Printed captions | `bub_gb_OrrpVnbAOfIC` |
| Codex Amiatinus, New Testament, Tischendorf, 1854 | 344 | Printed captions; end pages of books by their text | `codexamiatinusno00tsch` |

- The captions were read once, by Claude from the page images; no Greek, Latin or Syriac reader has checked them. In the captioned books a script compared each page's first verse with the previous page's last. The breaks left are verses or leaves the edition does not have (and, in Amiatinus and Claromontanus, places where the chapter's last verse is numbered differently or out of order).
- **Amiatinus.** The last page of each book prints no caption (and two other pages print none); those were read from the text at the top and bottom of the page. Page 279 prints XXV for Acts XXVI. Capitula (chapter lists), prefaces and the introduction are not listed.
- **Claromontanus.** Some captions are on skewed pages and were read from enlarged crops. 1 Corinthians 14 follows the manuscript's order (verses 34-35 after 37-39).
- **Ephraemi.** Job, Proverbs, Ecclesiastes, Song of Songs, Wisdom and Sirach, with gaps. Numbering is the edition's Greek numbering; where Proverbs runs out of order the caption says so, and Sirach 30 to 33 pages are marked "Greek numbering". Page 159 of the scan prints XVII for XLVII. **The New Testament volume (1843) was not found on the Internet Archive as page images** (one upload is a .chm file) and is not included.
- **Curetonian.** The volume the research list linked (`evangeliondameph0000unse`) is volume 2, the introduction and notes; volume 1 has the text. Burkitt prints the Sinai text where the Curetonian is lost (preface: "When C fails us, as in the whole of S. Mark, S is placed in the text"), so Mark pages before 16:17 are captioned as Sinai text. In other books only the margin letters C and S show which manuscript a passage is from.


## Added 2026-12-30: the Sinaiticus transcription

`python3 scripts/sinaiticus.py fetch` and `import`; check with `python3 scripts/verify/sinaiticus.py`, which reads the raw file a second way (13,589 verse readings: letters, uncertain letters, supplied stretches, gaps, corrections and words all match).

- Old Testament and Apocrypha only; the New Testament is already there from CNTR. Left out: Barnabas, Hermas, the editors' English description of the loose fragments, and everything in the margins.
- Placement was compared with Brenton's Greek text on the site: about 96% of verses share their wording at the number given. The rest were looked at by sample: a different recension (Tobit), places where Brenton keeps another order (Jeremiah 49, Sirach 30 to 36), books it lacks text for (Proverbs 30), and verse divisions that differ by one (parts of 4 Maccabees, Wisdom 17).
- The per-book links to codexsinaiticus.org have not been opened from the build machine: click some once.

## Added 2026-12-30: Birmingham's transcriptions of Paul

`python3 scripts/igntp.py fetch` and `import`; check with `python3 scripts/verify/igntp.py`, which reads the raw files a second way (51,862 verse readings: Greek letters, uncertain letters, supplied stretches, gaps and corrections all match). Manuscripts that read a verse exactly alike share one line.

- Galatians, Ephesians and 2 Thessalonians. **Romans (record 1111, 144 more manuscripts) is not imported:** even grouped, its file is about 4 MB, over the 2.5 MB budget of `scripts/build.py`. It needs the reader to load readings a chapter at a time (an app change).
- Left out: manuscripts already shown from CNTR for the same book; files whose own header says non-commercial use only, although the record is marked CC BY 4.0 (36 in Galatians, 6 in Ephesians; 9 more in Romans; ask before adding); the base texts.
- Verse numbers are the files' own (Nestle-Aland).
- Also on edata, not imported: Sahidic Coptic John, Codex Zacynthius (Luke), the Protevangelium of James. iohannes.com (John in Greek) reset connections from the build machine.
