# Source text audit

`scripts/audit.py` checks that what a reader sees is the same as the source, word for word and paragraph for paragraph. It reads the built site and the files in `sources/`. It changes nothing.

```bash
python3 scripts/build.py --strict
python3 scripts/audit.py              # every work; a full run takes a while
python3 scripts/audit.py smith kjv    # some works
```

Each run writes `audit-report/summary.tsv` and one file of findings per work. A work is `same`, `formatting` (nothing but the two formatting findings) or `REVIEW`. It exits 1 if any work is `REVIEW` or was not audited. A `source_replace` or `repairs` line in `config/audit.json` hides what it names, so read them when you change one.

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
| `source not shown` | A stretch of the source that no displayed text matched: headings, notes and front matter, or something lost. The 200 longest are listed |

A finding is something to look at, not proof of a fault. A source file laid out in a way the readers don't know (a new tag that is a paragraph, a number held in an attribute) shows up as findings too.

## What it does not check

- Where a text stands: a verse under the wrong number is still found. `scripts/verify/raw.py` compares verse by verse.
- Paragraphs in Bibles: the owner accepts verse by verse, if the verses are in order (2026-12-23). Psalm titles must be kept.
- How the browser draws the page.
- Letters, punctuation and accents are compared as they are. Only `*`, `∗`, `•`, a hyphen that opens a list item, and the site's own link, heading and list marks are ignored.
- Words the site writes itself are reported unless `site_text` in `config/audit.json` names them. Each pattern there can hide a difference, so keep them narrow.
- Concordances, cross references, parallels, maps, manuscripts and the Wiktionary word lists.

## Results (2026-12-23, after PRs 11, 12, 14 and 15)

274 works: 133 the same, 20 differ in formatting only, 75 to review, 46 not audited.

- Psalm titles: none missing in any Bible whose titles the script can read (92 of the 148 audited). The other 56 with Psalms mark no titles it can read.
- Verse order: nothing out of order in `brenton` or `grcbrent` since Jeremiah 49 took the Greek order (Elam first).
- Formatting only: 25,887 spacing and 82,036 other findings.

Word differences:

- `webster1828`: no word differences. About a quarter of the source's characters are not shown: `scripts/originals.py` starts each entry at its first definition, leaving out pronunciation and etymology.
- `smith`: the same. The "[corrected: ...]" notes of `config/smith-errata.json` are taken out before comparing (`site_remove`); the printed reference is compared.
- `keil-delitzsch`: 5 findings, among them a title the site writes.
- `calvin-cts`: 1 piece, a reference CCEL added in brackets (its own additions are left out; what its scan had lost is kept, `restored` in `scripts/ccel.py`).
- Bibles: `asv` 1Sam 17:20 is a declared erratum. `brenton` Lam 1:1, `swahili` and `osen` (notes removed) have the source's words.

Not sorted:

- `lsj`, `strongs`, `rae1914`, `calderon` and the `ubs-*` article sets: the site composes headwords, labels and references, so this script cannot follow them. They hold nearly all the `different` findings.
- Small groups not traced to the end: `bdb`, `creeds`, `barnes`, `swe1917`, `uw-academy`, `figueiredo`, `clarke`, `spurgeon`, `isbe`, `abbott-smith`, `uw-notes`.
- Paragraph breaks in works other than Bibles: 223,871 joined and 1,064,655 split. Some are the readers' limits.

Not audited: `tr` and `byz` (word-by-word files; `scripts/verify/tr.py` and `byz.py` compare them), `find-help` (written for the site), the Wiktionary word lists, manuscripts, maps, concordances and cross references.
