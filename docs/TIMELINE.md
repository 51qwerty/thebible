# The timeline

`content/timeline/history/` holds the events of the timeline: the Bible, the great empires, world history and church history. `scripts/timeline.py` makes it from published works; `config/timeline.json` pins them.

## Where each date comes from

| Track | Source | Entries |
|---|---|---|
| Bible | Theographic Bible Metadata (CC BY-SA 4.0), at the commit the maps use: title, start, length and verses. Its Old Testament years follow Floyd Nolen Jones, *The Chronology of the Old Testament* | 501 |
| Empires | Jesse L. Hurlbut, *Bible Atlas* (in the Library): the pages "The Great Oriental Empires" and "The Roman Empire", and the Chart of Bible History | 7 |
| World | John Rudd, *Chronology of Universal History*, at the end of each volume of *The Great Events by Famous Historians* (1905), volumes 1 to 10: 5867 BC to AD 1608. Every entry, word for word | 2,674 |
| Church | The headings with a date in Schaff's *History of the Christian Church* and Robertson's *Sketches of Church History* (in the Library) | 162 |

Volumes 1, 3, 4, 7, 9 and 10 come from GITenberg. No GITenberg copy of volumes 2, 5, 6 and 8 was found, so those four files are Project Gutenberg's own (one request each).

## What is ours

`config/timeline.json` says which entries are shown first when there is little room (`first`), and which pages of the Library a world event leads to (`links`). No wording is ours. Each line names its entry by year and words, and each link names words its page must hold; the import stops if they no longer match.

## Check

`python3 scripts/verify/timeline.py` reads the raw files again with a separate reader (2026-12-28): 2,674 world entries, 213,251 letters and digits in the printed order with nothing left out between them; 501 Bible events with 18,659 verse references; 162 church headings; 0 differences. The dates themselves are the sources' and were not checked against other works.

## Where the sources disagree

They are shown as they are, each with its own date:

- The Exodus is 1491 BC in Theographic, 1200 BC in Rudd. Solomon's accession is 1015 BC in Theographic, "1017 (998)" in Rudd.
- Rudd's first entries (Menes, 5867 BC) are earlier than Theographic's creation (4004 BC). Rudd calls all his dates before 776 BC approximate.
- Hurlbut leaves 626 to 606 BC, between the Assyrian and the Babylonian empires, without a ruling empire.
- Theographic's issue list says its dates for Acts are one to five years from Jones (DQ-0052) and that some events are missing (DQ-0055 to DQ-0059).
