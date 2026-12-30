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

Changes a person has checked against the image are listed in `config/scans.json` under `checked`, leaf by leaf.

## Adding a book

Add it to `config/scans.json`: the Internet Archive identifier, the first and last leaf, `page_offset` (leaf minus printed page number), the running heads, and the warning and notice. Run `fetch` and `import`, read the result against a sample of images, and record the error rate below. Before choosing a book, check that no typed copy exists (CCEL, Project Gutenberg, Wikisource).

The layout rules were developed on a single-column English book in clear print. Two columns, Greek, Hebrew, tables and old long-s print are not handled.

## Books

### James W. Alexander, *Thoughts on Family-Worship* (1847)

[Internet Archive scan](https://archive.org/details/thoughtsonfamily00alex), 264 page images, about 50,000 words.

- Five pages drawn at random from the body (1,003 words), compared with their images by eye: the body text had no wrong words; a footnote had one wrong numeral and one wrong mark, and there were three stray symbols.
- `[?]` marks: 266.
- Footnotes are weaker than the body: of 70 Bible references in footnotes found by a pattern, 14 have a chapter numeral that is not a numeral (`viil` for `viii`).
- The whole book has not been proofread.
- Corrected after comparing with the image (`checked`): chapter numerals, the title over chapter I, three chapter openings printed in small capitals, and stamp marks on two front pages. Other small capitals may still be misread.
