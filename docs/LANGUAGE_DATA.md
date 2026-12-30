# Word meanings, references and sentence trees

`scripts/syntax.py` imports Clear Bible's MACULA data for the site's Hebrew (`wlc`) and Greek (`nestle1904`) texts into `content/syntax/`. The site's texts are only read. The pins are in `config/syntax.json`.

```bash
python3 scripts/syntax.py fetch     # download the pinned commits
python3 scripts/syntax.py import    # convert, no network (about a minute)
python3 scripts/verify/syntax.py    # compare content/ with the raw files (also run by every build)
```

| Work | Licence, and where it was read | Source and pin |
|---|---|---|
| MACULA Hebrew | CC BY 4.0: `LICENSE.md` of the repository. Word meanings: Cherith Glosses, CC BY 4.0. Trees: Groves Center, CC BY 4.0 | `Clear-Bible/macula-hebrew` at `47db250b` |
| MACULA Greek | CC BY 4.0: `LICENSE.md` of the repository. Word meanings: Berean Interlinear Bible, public domain | `Clear-Bible/macula-greek` at `8423afe4` |

## What is left out

The word senses and domains of the United Bible Societies, which MACULA holds "with permission". The Hebrew is imported from the upstream files that don't have them (`sources/Clear`, `sources/Cherith`). The Greek files have them (`LN`, `LexDomain`), and the importer doesn't read them. Those raw Greek files are therefore not in git: `fetch` downloads them and checks their SHA-256. Without them, the build checks the Greek only against its text.

## How it fits the texts

| | Hebrew | Greek |
|---|---|---|
| Verses | 23,213 | 7,943 |
| Verses with the same words | 21,992 | 7,943 |
| Words | 305,507 | 137,779 |
| Words with nothing attached, because MACULA has other letters there | 1,410 | 0 |
| Words with a meaning | 295,656 | 137,622 |
| Words that stand for another word | 51,185 | 14,471 |
| Verbs whose subject is named | 42,452 | 16,575 |
| Sentences with a tree | 23,160 of 23,213 | 8,011 of 8,011 |

In the differing verses that were read, the site has the written form (ketiv) and MACULA the read form (qere). 53 verses are divided into words differently and have no tree. Words without a meaning are mostly the object marker, which the source leaves empty.

## Known faults of the source, kept as they are

Some references are wrong upstream. Deuteronomy 29:2 "those", for example, points to Deuteronomy 13. A reference to part of a word is stored as a reference to the whole word.

## Grammar terms

`scripts/grammar.py` takes what James Strong's primer *Greek in a Nutshell* (1876, public domain, Project Gutenberg 11130) says about each term used in parsing a Greek word. `config/grammar-terms.json` says which numbered paragraphs belong to which term. The paragraphs are shown word for word, and the whole book is in the Library under Books. There is nothing yet for Hebrew and Aramaic terms: no clean public-domain text was found.
