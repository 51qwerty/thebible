# Books read from page images

Some public-domain books exist only as page images. The owner allowed reading them into text by software on 2026-12-30 (an exception, for scans only, to the rule that text matches its source word for word), if the site says how accurate the text is and links each page to its image.

```bash
python3 scripts/scans.py fetch      # needs Tesseract 5 and tessdata_best; writes sources/scans/<id>.json.gz
python3 scripts/scans.py import     # writes content/guide/scan-<id>/ (standard library only)
python3 scripts/scans.py review <id> > review.tsv   # every doubtful word, with its page image
```

For `fetch`, set `TESSDATA_BEST` to a folder holding `eng.traineddata` from
<https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/4.1.0/eng.traineddata>
(SHA-256 `8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba`).

## What the software does

- Reads each page twice: with Tesseract's most accurate English model and with its packaged fast model.
- Shows the first reading. Nothing is respelled. A word the two readings dispute and the first was unsure of is followed by `[?]`. One exception: this print's "i" is often read as "1" ("1s"); where the fast model read the same word with the letter, that is shown.
- Leaves out running heads, page numbers, printer's signature marks, stamps and, where listed, the printed table of contents (its page images are still linked). Joins words broken at a line's end, and paragraphs broken at a page's end.
- Puts footnotes after the paragraph they interrupt.

Changes made after comparing a line with its page image are listed in `config/scans.json` under `checked`, leaf by leaf.

## Layout settings for a book

A book with a `chapters` list (the leaf each chapter begins on, and its title from the printed contents) also gets these rules, which the first book does not use:

| setting | what it does |
|---|---|
| `running_heads`, `no_running_head` | Heads to leave out of the top of a page, with some allowance for misread letters; leaves that have none. |
| `image_only` | Contents, chapter title pages and two-column lists of references: only the link to the image is shown. |
| `as_printed` | Leaves kept line for line (title pages, chapter outlines). |
| `drop_caps` | The corrected first line beside a large initial, so the next line is not taken for a new paragraph. |
| `margin_marks` | Leave out pencil strokes and specks standing off from the end of a line. |
| `pictures` | Leaves with an engraving or handwriting, where lines the software hardly believes are left out. |
| `specks` | Browned paper: drop lines read without confidence that are only a letter or two. |
| `sidenotes` | Notes cut into the margin: box and text of each. |
| `drop` | Patterns of whole lines to leave out (signatures, stray heads). |
| `figures` | Boxes of engravings and captions, whose words are left out. |
| `numbered_heads` | A line beginning with a number, full stop and dash starts a heading. |
| `chapter_at` | Chapters that begin part way down a page: leaf and the heading they begin at. |
| `psm` | Tesseract's page layout mode for `fetch` (4 unless given). |
| `plates` | Leaves bound in outside the page numbering. |
| `lists` | Numbered and lettered outlines: each item its own paragraph. |
| `footnotes` | `false` for a book with no footnotes, so that a list item at the foot of a page is not taken for one. |

A raised footnote mark can make the software read one printed line as two; they are put together again.

## Adding a book

Add it to `config/scans.json`: the Internet Archive identifier, the first and last leaf, `page_offset` (leaf minus printed page number), the chapters, the running heads, and the warning and notice. Run `fetch` and `import`, read the result against a sample of images, and record the error rate below. Before choosing a book, check that no typed copy exists (CCEL, Project Gutenberg, Wikisource).

The layout rules were developed on a single-column English book in clear print. Two columns, Greek, Hebrew, tables and old long-s print are not handled.

## Books

### James W. Alexander, *Thoughts on Family-Worship* (1847)

[Internet Archive scan](https://archive.org/details/thoughtsonfamily00alex), 264 page images, about 50,000 words.

- Five pages drawn at random from the body (1,003 words), compared with their images by eye: the body text had no wrong words; a footnote had one wrong numeral and one wrong mark, and there were three stray symbols.
- `[?]` marks: 266.
- Footnotes are weaker than the body: of 70 Bible references in footnotes found by a pattern, 14 have a chapter numeral that is not a numeral (`viil` for `viii`).
- The whole book has not been proofread.
- Corrected after comparing with the image (`checked`): chapter numerals, the title over chapter I, three chapter openings printed in small capitals, and stamp marks on two front pages. Other small capitals may still be misread.

### James Stalker, *The Life of Jesus Christ* (second edition, 1880)

[Internet Archive scan](https://archive.org/details/lifeofjesuschris03stal), 146 page images, about 47,000 words.

- Four pages drawn at random (printed 32, 58, 67, 146), compared with their images by eye (about 1,900 words): two wrong words (`thé`, `autheritativeness`). The list of events on page 146 is complete but broken into uneven paragraphs.
- `[?]` marks: 140.
- Corrected after comparing with the image: chapter headings and the preface's title.

### James Stalker, *Imago Christi* (New York, 1889)

[Internet Archive scan](https://archive.org/details/imagochristiexam00stal), 327 page images, about 66,000 words.

- Four pages (printed 59, 116, 139, 321): three wrong words or marks (`wz`, `yc`, a stray `~`).
- `[?]` marks: 394.
- Corrected after comparing with the image: chapter headings, section numerals, and the first line beside each chapter's large initial.
- The two-column lists of passages that open each chapter are shown as page images only.

### R. A. Torrey, *How to Study the Bible for Greatest Profit* (1896)

[Internet Archive scan](https://archive.org/details/howtostudybible00torrgoog), 117 page images, about 22,000 words.

- Four pages (printed 33, 55, 66, 110): three wrong words (`Itis`, `andsee`, an italic word).
- The outlines were much weaker than the prose. Before correction, four outline pages (printed 36, 42, 46, 75) had 36 errors: 18 of 45 item letters and numbers wrong, 6 numbers, 7 words, 3 tokens lost and 2 added. Only 14 of the 44 places in error carried `[?]`.
- Corrected after comparing with the image, by an AI (`checked`): the outline pages, printed 21, 26, 29, 31, 32, 36 to 54 and 67 to 77. Words and marks printed wrongly in the book are kept ("arrange-men ot", "should should", "Annointed").
- Four corrected pages looked at again (printed 44, 49, 68, 76): no wrong words, letters or numbers; two differences in the spacing after a colon. The same AI did both, and nobody else has checked the pages. A second engine (RapidOCR, not part of the build), compared on the letters and numbers of printed 36 to 54 and 67 to 77, showed no further error.
- Not proofread: the other pages. Some still have misread item letters or abbreviations, for example `¢¢` on printed page 108 and `e¢. g.` on page 80.
- `[?]` marks: 183.

### J. C. Ryle, *Old Paths* (second edition, 1878)

[Internet Archive scan](https://archive.org/details/oldpathsbeingpla00ryle), 531 page images, about 186,000 words.

- Three pages drawn at random (printed 97, 185, 505), compared with their images by an AI (about 1,400 words): four wrong words (`m` for `in`, `Sundng`, `wepentance`, `or retire,` for `ordinances,`) and one word left split.
- `[?]` marks: 967.
- Corrected after comparing with the image: chapter numerals and headings.

### James Orr, *The Resurrection of Jesus* (a printing of about 1912)

[Internet Archive scan](https://archive.org/details/resurrectionofje00orrj), 290 page images, about 65,000 words.

- Three pages (printed 44, 57, 222), compared the same way (about 1,000 words): two wrong words (`involyéd`, `Lhrist`, both under a scratch or a stroke).
- `[?]` marks: 1,336. Greek and the footnote marks are weak.
- Corrected after comparing with the image: chapter numerals. The index is shown as page images only.

### J. J. Blunt, *Undesigned Coincidences* (New York, 1851)

[Internet Archive scan](https://archive.org/details/undesignedcoinci1851blun), 361 page images, about 114,000 words.

- Four pages (printed 35, 127, 181, 249), compared the same way (about 1,700 words): six wrong words (`rroceED`, `Rehohoam`, `unon`, `Stechem`, `ber`, `ghall`) and a few stray quotation marks.
- `[?]` marks: 1,422.
- Corrected after comparing with the image: chapter numerals and some running heads read badly. Some chapter numerals stand in the text and not as headings.
- The paper is browned, so this book uses `specks`, which drops marks read as a letter or two.
- An 1847 printing (`undesignedcoinc03blungoog`) was read first and left: broken print gave about one wrong word in 40 on its worst page.

### W. M. Ramsay, *The Bearing of Recent Discovery on the Trustworthiness of the New Testament* (1915)

[Internet Archive scan](https://archive.org/details/cu31924029303760), 441 page images, about 131,000 words.

- Three pages (printed 49, 279, 316), compared the same way (about 1,300 words): four wrong words or marks (`fi.` for `ff.`, `!` for a note mark, a lost apostrophe, stray stops).
- `[?]` marks: 1,758. Greek is weak.
- Plates are bound in outside the page numbering; `plates` names them so that later page numbers stay right.
- The index, the map and the illustrations are not converted.

### F. G. Kenyon, *Our Bible and the Ancient Manuscripts* (fourth edition, 1903)

[Internet Archive scan](https://archive.org/details/ourbibleancientm00keny), 349 page images read, about 100,000 words.

- Three pages (printed 33, 101, 223), compared with their images by an AI: four wrong words or marks (`¢Llant` for `extant`, `intc`, and two lines of small capitals), besides stray spacing.
- `[?]` marks: 756.
- The notes cut into the margin (`sidenotes`) were each read from the image by an AI and stand as headings before their paragraph. Each entry is the box the note fills on the image and its words.
- Corrected after comparing with the image: chapter headings and the lines beside large initials.
- Plates, the table of contents, the table of translations and the index are shown as page images only.

### James M. Freeman, *Hand-Book of Bible Manners and Customs* (1874)

[Internet Archive scan](https://archive.org/details/handbookofbible00free) (a printing dated 1875), 506 page images read.

- Four pages (printed 144, 197, 330, 391), compared with their images by an AI: about 12 wrong words or marks in about 2,700 words.
- `[?]` marks: 2474.
- Read with `psm` 6. With Tesseract's usual setting, some headings under a ruled line were not read at all.
- The 893 note headings: misread numbers were set from the book's own numbering (`checked`), and titles were cleaned of scraps.
- The Bible reference under each heading was compared with the King James text. Where they differed and the misreading was not a known one (3 read as 8), an AI read the page image. References inside the notes were not checked.
- `figures` holds the boxes of the engravings and their captions, found by a one-off image script and looked over by an AI; what was read inside them is left out. The captions are not in the text.
- The list of engravings, the indexes and the full-page engravings are shown as page images only. Two images that repeat pages under a library slip, and blank stamped pages, are skipped.

## Books tried and held

Read on 2026-12-30 and left out, because their samples (four pages each, about 1,900 words) had about one wrong word in 170, clearly more than the first book's:

- Horatius Bonar, *God's Way of Holiness* (1883): a reader's pencil underlining spoils words, and the Greek in the appendix is unreadable.
- G. M. Mackie, *Bible Manners and Customs*: faint, uneven print; wrong chapter numerals in references; scraps from the engravings.

A cleaner scan of either would be worth trying.

Read or sampled on 2026-12-31 and left out:

- Newman Hall, *Come to Jesus* (an 1861 printing): about one wrong word in 75 to 170 on the pages checked.
- Matthew Henry, *A Method for Prayer* (1834): wrong words and wrong verse numerals.
- J. L. Hurlbut, *Story of the Bible*: pronunciation marks spoil the proper names.
- Gesenius's Hebrew grammar, Trench's *Synonyms* and Burton's *Moods and Tenses*: full of Greek or Hebrew, which this method does not read.
