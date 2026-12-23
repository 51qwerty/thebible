# Source text audit

`scripts/audit.py` checks that what a reader sees is the same as the source, word for word and paragraph for paragraph. It reads the built site and the files in `sources/`. It changes nothing.

```bash
python3 scripts/build.py --strict
python3 scripts/audit.py              # every work; a full run takes a while
python3 scripts/audit.py smith kjv    # some works
```

Each run writes `audit-report/summary.tsv` and one file of findings per work. It exits 1 unless every work is `same`.

## Adding a source

A Bible listed in `config/sources.json` needs nothing: run `python3 scripts/audit.py <id>`. For anything else, try it first, then add the line to `config/audit.json`:

```bash
python3 scripts/audit.py my-id --source sources/my-work
```

```json
"guide/my-id": {"sources": ["sources/my-work"]}
```

It reads XML, HTML, Markdown, plain text, JSON, CSV, TSV, USFM and CrossWire modules, also inside `.gz` and `.zip`.

## Reading the findings

| Finding | Meaning |
|---|---|
| `different` | These words, in this order, are not in the source. The row shows where they part |
| `spacing` | Same characters, but a space was added or lost |
| `paragraphs joined` | The site shows as one paragraph what the source breaks |
| `paragraph split` | The site starts or ends a paragraph where the source does not |
| `source not shown` | A stretch of the source that no displayed text matched: headings, notes and front matter, or something lost. The 200 longest are listed |

A finding is something to look at, not proof of a fault. A source file laid out in a way the readers don't know (a new tag that is a paragraph, a number held in an attribute) shows up as findings too.

## What it does not check

- Where a text stands: a verse under the wrong number is still found. `scripts/verify/raw.py` compares verse by verse.
- Paragraphs in Bibles, which the site shows verse by verse.
- How the browser draws the page.
- Letters, punctuation and accents are compared as they are. Only `*`, `∗`, `•`, a hyphen that opens a list item, and the site's own link, heading and list marks are ignored.
- Words the site writes itself are reported unless `site_text` in `config/audit.json` names them. Each pattern there can hide a difference, so keep them narrow.
- Concordances, cross references, parallels, maps, manuscripts and the Wiktionary word lists.

## First results (2026-12-23)

- Bibles: the word differences looked at are the build's own repairs (backticks and control characters turned into quotation marks, Hungarian letters, leftover footnotes and tags, Psalm 119 letter headings moved into verses, one declared erratum). Not yet explained: Exodus 39 in `grcbrent` and `brenton`.
- Bibles with tagged words show spaces the source lacks, because the site joins words with one space (`lsg1910` 21,123 verses, `bsb` 837, `webbe` 181, `vbl` 97, `bes` 37, `brenton` 23, `rv1909` 2).
- Commentaries, dictionaries, guides and notes have many findings that are not yet sorted into real differences and limits of the source readers. The UBS dictionaries are composed by the site from structured data, so this audit says little about them.
- Too slow to finish: `lsj` and `figueiredo` (over 25 minutes), and `ubs-hebrew-pt`, `-zhs`, `-zht` (not run).
