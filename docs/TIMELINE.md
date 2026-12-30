# The timeline

`content/timeline/history/` holds the events of the timeline: the Bible, the great empires, world history, church history, and when manuscripts and translations were made. `scripts/timeline.py` makes it from published works; `config/timeline.json` pins them.

## Where each date comes from

| Track | Source | Entries |
|---|---|---|
| Bible | Theographic Bible Metadata (CC BY-SA 4.0), at the commit the maps use: title, start, length and verses. Only events whose year can be counted from verses | 273 |
| Jones (Theographic) | The rest of Theographic's events. The Old Testament years follow Floyd Nolen Jones, *The Chronology of the Old Testament* | 228 |
| Ussher | James Ussher, *The Annals of the World*, the 1658 printing (EEBO-TCP A64619, CC0): every paragraph with a year in its margin | 1,044 |
| Hales | The table in Easton's Bible Dictionary, article "Chronology" | 5 |
| Other creation dates | Easton's list in the same article (dates "from Creation to 1894"), and the longest and shortest reckoning named in the *Encyclopaedia Britannica* of 1911 | 15 |
| Empires | Jesse L. Hurlbut, *Bible Atlas* (in the Library): the pages "The Great Oriental Empires" and "The Roman Empire", and the Chart of Bible History | 7 |
| World | John Rudd, *Chronology of Universal History*, at the end of each volume of *The Great Events by Famous Historians* (1905), volumes 1 to 10: 5867 BC to AD 1608. Every entry, word for word | 2,674 |
| Church | The headings with a date in Schaff's *History of the Christian Church* and Robertson's *Sketches of Church History* (in the Library) | 162 |
| Manuscripts | Tyndale Open Bible Dictionary, International Standard Bible Encyclopedia (ISBE), New Schaff-Herzog Encyclopedia volume 2 (1908, CCEL), and the catalogues of the libraries that hold them | 178 |
| Translations | The same three works, and the notices of the Bibles on the site | 204 |
| Printed Hebrew and Greek texts | The same three works | 14 |

Volumes 1, 3, 4, 7, 9 and 10 come from GITenberg. No GITenberg copy of volumes 2, 5, 6 and 8 was found, so those four files are Project Gutenberg's own (one request each).

## What is ours

`config/timeline.json` says which entries are shown first when there is little room (`first`), and which pages of the Library a world event leads to (`links`). No wording is ours. Each line names its entry by year and words, and each link names words its page must hold; the import stops if they no longer match.

A world event that names an article of the Great Events ("See \"DAWN OF CIVILIZATION,\" i, 1.") opens that article in the Library (the book `great-events`, [BOOKS.md](BOOKS.md)), when the named title starts exactly one article's heading in that volume. Run `scripts/books.py import` before `scripts/timeline.py import`.

## Manuscripts, translations and printed texts

`scripts/timeline_texts.py` makes these three lines; `config/timeline-texts.json` names the entries, and where in which source the words stand. An entry holds:

- **Datings.** Each is a quotation with its source. The years are worked out from its words: "third century" is 201 to 300, "late second century" is 151 to 200, "c. 311-83" is 311 to 383. The first dating is the one drawn; the others stand beside it, so that sources that disagree are all shown.
- **What it was made from,** again as a quotation. Where no source read here says, the page says that it is not known. The buttons to other entries are only made where the quotation names them.
- **Links** to the manuscripts and Bibles the site has.

Things to know:

- Manuscripts the config does not name come from lists: the papyri of ISBE, the codices of Schaff-Herzog, and the OPenn and Walters catalogue files (TEI) of the manuscripts on the site. OPenn gives many dates only as two numbers (`notBefore`, `notAfter`); they are shown as "1100-1299".
- For modern Bibles the date is often only the notice of copyright. The line then runs from its first year to its last, which is not when the translators worked.
- 20 Bibles of the site and one Penn manuscript have no date in any source read here. They are listed under `undated` and `undated_manuscripts` and are not on the line. A new Bible without a date stops the import until it is given one or listed there.
- Codex Sassoon, the Damascus Pentateuch, Freer Minor Prophets, Freer Psalms and the Sinai Syriac manuscript are on the site without a published date that could be quoted, so they are not on the line. The site's own descriptions are not a source.
- ISBE (1915) and Schaff-Herzog (1908) are older than many finds; later scholars date some manuscripts otherwise.

## Which years count as the Bible's

The owner's rule (2026-12-29): years that can be worked out from the Bible's own numbers, from the birth of Jesus forward or backward, stand on the line "Bible". Every history or chronology has its own line, which the reader can show or hide.

`config/timeline-counted.json` lists each such event with the event it is counted from, the number, the verse and the verse's words. The import checks the words in the KJV and that the two years lie that far apart (at most one year off, as "the fourth year" is three years on). A few things to know:

- **One year comes from outside the Bible:** Cyrus's decree, 536 BC. From the birth of Jesus the Bible's numbers lead back to Nehemiah (Daniel 9:25, 483 years to AD 30) and to Ezra, but no verse gives the years between Cyrus and Artaxerxes. Everything from Abraham to the exile is counted back from Cyrus.
- **The birth of Jesus, 4 BC,** is Theographic's year and the starting point.
- **Before Abraham** the Hebrew and the Greek text differ by more than a thousand years (Genesis 5 and 11), so those events, creation and the flood among them, stand with the chronologies.
- **From Abraham on** two numbers are read in more than one way. The 430 years are counted from Abraham's call (Galatians 3:17); others count them from Jacob's going to Egypt (Exodus 12:40), which makes Abraham 215 years earlier. 1 Kings 6:1 has 480 years in Hebrew and 440 in Greek.
- **The judges** are with Jones: their years add up to more than the 480, and he shortened some. So are the prophets without a year, Esther, the temple under Darius, and Acts after Pentecost.
- **The ministry of Jesus** (AD 26 to 30) is placed between "about thirty years of age" (Luke 3:23) and the Passovers John names. The order of the events within it is Theographic's.

## Ussher

A copy with modern wording is common on the web; it is in copyright and is not used. Long paragraphs are cut after a sentence and end with "[…]". 18 years are misprinted in the margin and are corrected from the year of the world printed beside them; the page says so. 21 paragraphs whose only year is a misprint, or whose two years cannot be decided, are left out (`misprints` in `config/timeline.json`). A mark such as "•" is a letter the transcribers could not read.

## Check

`python3 scripts/verify/timeline.py` reads the raw files again with a separate reader (2026-12-28): 2,674 world entries, 213,251 letters and digits in the printed order with nothing left out between them; 501 Bible events with 18,659 verse references; 162 church headings; 1,044 paragraphs of Ussher with the year in their margin; 273 counted years, each leading back to a start; 0 differences. On 2026-12-30: 557 quotations on manuscripts, translations and printed texts (35,196 letters and digits), each found in its raw source with its years; 0 differences. The articles of the Tyndale dictionary and ISBE were compared with the copies on the site (`content/lexicon`), not with the publishers' files. The dates themselves are the sources' and were not checked against other works.

## Where the sources disagree

They are shown as they are, each with its own date:

- The Exodus is 1491 BC in Theographic, 1200 BC in Rudd. Solomon's accession is 1015 BC in Theographic, "1017 (998)" in Rudd.
- Rudd's first entries (Menes, 5867 BC) are earlier than Theographic's creation (4004 BC). Rudd calls all his dates before 776 BC approximate.
- Hurlbut leaves 626 to 606 BC, between the Assyrian and the Babylonian empires, without a ruling empire.
- Theographic's issue list says its dates for Acts are one to five years from Jones (DQ-0052) and that some events are missing (DQ-0055 to DQ-0059).
