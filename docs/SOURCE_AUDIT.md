# Source text audit

`scripts/audit.py` checks that what a reader sees is the same as the source, word for word and paragraph for paragraph. It reads the built site and the files in `sources/`.

```bash
python3 scripts/build.py --strict
python3 scripts/audit.py --jobs 3          # every work, about 6 minutes on 4 cores; 9 GB of memory
python3 scripts/audit.py smith kjv         # some works
python3 scripts/audit.py --changed origin/word_lookup   # what your commits can have changed
```

Each run writes `audit-report/summary.tsv` and one file of findings per work. It exits 1 if any work is `FAIL`.

| Result | Meaning |
|---|---|
| `same` | Shown as the source has it |
| `formatting` | Only spacing, quotation marks, dashes or listed letter repairs differ |
| `listed` | Differs only as `config/errata.tsv` says |
| `known` | Has differences recorded in `config/audit-baseline.tsv`, not yet traced. Not a clean pass |
| `NOT CHECKED` | The script cannot compare this work; `config/audit.json` says why |
| `FAIL` | An unlisted difference, a listed correction that no longer matches, a changed known finding, or a new work with no source named |

## Corrections: `config/errata.tsv`

Every place where the words shown are meant to differ from the source, one row each: the work, the place, the source's words, the published words, the reason and the evidence. GitHub shows the file as a table. The importers apply the rows, so this is the only place to add, change or remove one. Then run the importer for that work, build and audit. Changes of formatting only are not listed; the summary counts them.

## Known differences: `config/audit-baseline.tsv`

For each work, how many findings of each kind are already known, with a fingerprint of them (source text not shown is held by its length). Any change, for better or worse, fails the run until someone reads the findings and records them again:

```bash
python3 scripts/audit.py smith --update-baseline    # that work; with no ids, everything
```

The diff of this file in a pull request is the list of works whose findings moved. It never covers a listed correction that stops matching.

## On GitHub

`.github/workflows/audit.yml` builds the site and runs the audit: on a pull request, for the works it changed (all of them if it changes a source or an audit rule), and on every push to `word_lookup`, for everything. The end of the run is copied to the job's summary. The "Run workflow" button appears only once the file is on the default branch.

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
| `spacing` | Same characters, but a space was added or lost. Formatting, not a fault |
| `formatting only` | The words match once quotation marks, dashes and listed letter repairs are made alike. Not a fault (owner, 2026-12-23) |
| `paragraphs joined` | The site shows as one paragraph what the source breaks |
| `paragraph split` | The site starts or ends a paragraph where the source does not |
| `out of order` | A Bible verse stands in the source before the verse shown ahead of it |
| `psalm title missing` | The source marks more copies of this Psalm title than the site shows. Checked for USFX, OSIS, USX and USFM only |
| `listed correction does not match` | A row of `config/errata.tsv` that the source or the site no longer bears out |
| `source not shown` | A stretch of the source that no displayed text matched: headings, notes and front matter, or something lost. The 200 longest are listed |

A finding is something to look at, not proof of a fault. A source file laid out in a way the readers don't know (a new tag that is a paragraph, a number held in an attribute) shows up as findings too.

## What it does not check

- Where a text stands: a verse under the wrong number is still found. `scripts/verify/raw.py` compares verse by verse.
- Paragraphs in Bibles: the owner accepts verse by verse, if the verses are in order (2026-12-23). Psalm titles must be kept.
- How the browser draws the page.
- Letters, punctuation and accents are compared as they are. Only `*`, `∗`, `•`, a hyphen that opens a list item, and the site's own link, heading and list marks are ignored.
- Words the site writes itself are reported unless `site_text` in `config/audit.json` names them. Each pattern there can hide a difference, so keep them narrow.
- Concordances, cross references, parallels, maps, manuscripts and the Wiktionary word lists.

## State on 2026-12-24

274 works: 97 the same, 13 formatting only, 5 differ only as listed, 88 with known differences, 71 not checked, none failing.

- Psalm titles: none missing in any Bible whose titles the script can read. It cannot read titles in 56 Bibles that have Psalms.
- Verse order: no finding in any Bible.
- Not checked: `lsj`, `strongs`, `rae1914`, `calderon` and the `ubs-*` article sets (the site composes headwords, labels and references); `tr` and `byz` (word-by-word files, compared by `scripts/verify/tr.py` and `byz.py`); `find-help` (written for the site); the Wiktionary word lists, manuscripts, maps, concordances and cross references.
- Known and not traced: small word differences in `bdb`, `creeds`, `barnes`, `swe1917`, `uw-academy` and a few others, paragraph breaks in many works other than Bibles, and source text not shown (headings, notes and front matter, or something lost). The counts are in `config/audit-baseline.tsv`.
