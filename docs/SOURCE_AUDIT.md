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

## First results (2026-12-23)

Word faults:

- `brenton` and `grcbrent`: 50 verses held text from two chapters of the source and 7 places were out of order (since fixed on another branch; not re-audited).
- `kjv`: Psalm titles come from another edition and differ from the KJV source in Psalms 35, 36, 60, 69, 80, 81 and 141 (since changed on another branch; not re-audited).
- `smith`: 69 pieces, the ones sampled showing Bible references changed by `config/smith-errata.json`.
- `webster1828`: the transcriber's "Defn:" label is left out.

Bibles, otherwise: Psalm 119 letter headings inside verses (`asv`, `web`, `martin1744`, `crampon1923`, `swhulb`) and one declared erratum in `asv`. Formatting only (not faults): extra spaces in tagged Bibles (`lsg1910` 21,123 verses), quotation marks, repaired letters.

Same words as the source: `torrey`, `treasury-of-david`, `mhenry`, `daily-light`, the books under `guide/book-*` that are audited, `josephus`, `apostolic-fathers`, `dodson`, `hitchcock`, `easton`, `tyndale-notes`.

Not sorted:

- Paragraph breaks that differ, which matter for everything but Bibles: many in `spurgeon`, `clarke`, `keil-delitzsch`, the books, `webster1828` and the lexicons. Some are probably the readers' limits.
- Word findings in `calvin`, `lsj`, `strongs`, `calderon`, `rae1914`, `figueiredo`, the UBS dictionaries and `ubs` articles. Several of these are composed or converted by the site, so the generic readers can't follow them.
- Small groups not traced: `rashi`, `keil-delitzsch`, `bdb`, `creeds`, `swe1917`, `uw-academy`, `schaff`, `clarke`, `spurgeon`, `isbe`.

Psalm titles are checked only for USFX, OSIS, USX and USFM sources.
