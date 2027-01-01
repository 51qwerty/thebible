# Typed text of the grammar books

Burton and Trench were typed from their page images by software. The owner allowed typing scan-only books on 2026-12-30, if the site says how accurate the text is and links each page to its image. Gesenius is still page images only.

- Typed pages: `sources/grammar-typed/<book>/pNNN.txt`, one file per image of the scan, NNN being the number in the image's file name.
- Importer: `scripts/grammar_text.py`, run by `scripts/grammar_books.py import`. It keeps each section's page id, so the links from parsing need no change. It leaves out running heads and printer's signature marks, joins words broken at a line's end, and puts a link to the page image where each page begins.
- Not typed: Burton's table of contents and indexes, Trench's table of contents on images 30 to 32, and the last pages of Trench's indexes. Those stay as image links.

## How it was typed

The instructions and helper scripts are in `scripts/grammar_typing/`. The English was typed by Claude Haiku from each page cut into halves; Claude Sonnet then compared every Greek and Hebrew word with the image. A second reading by Tesseract was used to find skipped or invented lines, and disputed words and numbers were compared with the image. Missing paragraph breaks were restored from where each line sits on the page.

## How accurate it is

Nobody has proofread it. No count of errors over the whole book exists. In a trial, one reading by Sonnet of ten pages of Trench typed by Haiku corrected all six Greek words found wrong. Accents and breathings are the likeliest errors. A word the print itself gets wrong is meant to stay as printed.
