# Grammar books read as page images

Gesenius's *Hebrew Grammar*, Burton's *Moods and Tenses* and Trench's *Synonyms of the New Testament* are on the site arranged by printed section, with a link to the image of each printed page. No typed copy was found that could be confirmed as complete and accurate (checked 2027-01-01). Burton and Trench were therefore typed from the images by software ([GRAMMAR_TEXT.md](GRAMMAR_TEXT.md)); Gesenius is still links alone.

```bash
python3 scripts/grammar_books.py fetch    # download the page lists into sources/grammar-books/
python3 scripts/grammar_books.py import   # write content/guide/grammar-<id>/ (standard library only)
```

| Item | Printing linked (archive.org identifier) | Rights |
|---|---|---|
| `guide/grammar-gesenius` | Second English edition, 1910, a later Oxford lithographic reprint (`geseniushebrewgr00geseuoft`) | Public domain: published 1910; Cowley died in 1931 |
| `guide/grammar-burton` | Third edition, T. & T. Clark, a later impression (`syntaxofmoodsten0000edew`) | Public domain: this edition 1898; Burton died in 1925 |
| `guide/grammar-trench` | Ninth edition, Macmillan, 1880 (`in.ernet.dli.2015.20778`) | Public domain: published 1880; Trench died in 1886 |

The images are served by the Internet Archive (`iiif.archive.org`); the site keeps only their addresses.

## What is ours

`config/grammar-books.json` holds:

- each book's section headings and page numbers, typed from its printed table of contents (Burton's are the headings over groups of numbered paragraphs);
- `terms`: which sections treat a term that a word's parsing uses (such as `Hiphil` or `aorist`);
- `words` (Trench): the Greek words in each section heading, and `lemmas`, where the site's Greek text files a word under another dictionary form.

Leaf numbers count from 0 in the IIIF manifest. Leaf = printed page + `page_offset` throughout each book.

## For a typed text

Each section is one page of the guide with a fixed id (`s053`; Trench § i is `s001`; Burton's are the first paragraph number of the group). The links from parsing point at these ids and not at page images, so text added to a section needs no change to them.
