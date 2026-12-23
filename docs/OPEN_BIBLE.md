# open.bible: survey and import plan

Surveyed on 2026-12-22; what has been imported since is listed below.

**Permission.** The owner holds Biblica's permission to use and download the content published on open.bible. The permission is the owner's to keep and isn't quoted here. It covers open.bible downloads only. Anything offered only through api.bible or platform.youversion.com (the NIV family and similar) stays out, because that content can't be held on the site. Each text still gets its own license check, and its credit names Biblica and links back to Biblica and to open.bible.

## Read this first: what could not be checked

The research machine could not resolve `open.bible`, `downloads.open.bible`, `openbible-api-1.biblica.com`, `ebible.org` or `stepbible.org` (DNS failure on every try). Only `github.com` and the Internet Archive answered. So:

- **Pages were read from Wayback Machine captures** of open.bible, not from the live site. The captures are dated 2025-07-17 to 2026. The live site may have changed.
- **No Bible, map or audio file was downloaded from open.bible.** Duplicate decisions rest on matching edition, publisher, year and the existing site records, not on comparing verse text. Verse comparison is a required step before import (see [Check each import](#check-each-import)).
- **Only one open.bible-hosted file was sampled**: a map PDF, from the Wayback copy. The study notes were downloaded from GitHub, where Biblica publishes them.
- **The catalogue is a 2025 snapshot.** The listing page captured on 2025-09-09 has 532 entries. The 2026 page's filter counts are larger (509 text, 319 audio and 1 video entries; 891 by license), and the 2026 list loads by script, so it couldn't be captured.

Request rate was under 1 per second with the generic identity `docs-survey-script/1.0`. The captured `robots.txt` (2025) disallows only `/wp-admin/`. open.bible's `llms.txt` invites agents to read its Markdown catalogue; that file wasn't captured.

## Live survey (OB-01, 2026-12-22)

Run by `scripts/openbible_catalogue.py` (`fetch`, `manifest`, `build`, `check`); tests in `tests/test_openbible_catalogue.py`. The raw listing and every entry page are kept unchanged in `sources/open-bible-catalogue/` (SHA-256 of each in `MANIFEST.tsv`). The table is [open-bible-catalogue.tsv](open-bible-catalogue.tsv); the 2025 snapshot it replaces is kept as [open-bible-catalogue-2025.tsv](open-bible-catalogue-2025.tsv) because `build` reads it to carry each entry's old status, wave and note.

**What was reachable.** `open.bible` answers scripts (generic user agent `bible-study-catalogue-script`, one request every 2.5 seconds, 1,123 requests, no error or block). Its `robots.txt` (2026) disallows `/admin/`, `/api/` and `/next/` only. The listing `/bibles` shows "1123 Bible translations found" and its filter counts load through `/api/`, which robots.txt forbids, so they were not read. Instead the site's own Markdown catalogue (`/bibles.md`, named in `/llms.txt`) and its per-entry pages (`/bibles/<slug>.md`) were read. `downloads.open.bible` answered `robots.txt` with `403 AccessDenied` (an S3 error page); nothing was tried to get around it. **The links to the Bible files are on a third host, `api.open.bible/artifactContent/<id>`, which the task didn't name. No file was downloaded from it.** See "Owner action" below.

**Counts** (entry pages, not the page's filters):

| Measure | Count |
|---|---|
| Entries in the listing | 1,123 (two entries repeat under the same address, so 1,121 distinct pages; the table has 1,121 rows) |
| With a text download | 589 (all text-only entries; none has text and audio) |
| With an audio download | 470 |
| With a video download | 36 |
| With no download listed | 26 (23 of them are CC BY or CC BY-SA, so "no download" in the table) |
| Rows with a rights holder, a license and an AI-note field | 1,121 of 1,121 |

The earlier "509 text, 319 audio, 1 video" figures (an earlier 2026 capture of the page's filters) don't match: the live catalogue has grown to 1,121 entries, and they can't be re-checked because the filters are behind `/api/`. The 2025 snapshot had 532 rows.

**Text entries by status** (589): to add 378 (CC BY or CC BY-SA, text download), excluded 108 (one NC or ND label), mixed 23 (two labels, for OB-05), duplicate 35, review 45. The 45 "review" entries are marked `PD` by open.bible: 37 have eBible.org as rights holder (World English Bible, Brenton, Reina Valera 1909, Diodati, Leningrad Codex and similar), the rest are United Bible Societies 3, Bible Society of Uganda 2, and one each from BSB Publishing, Bibles et Publications Chretiennes and Wycliffe Bible Translators. Most probably repeat texts the site already has or lists in [Candidate Bibles](BIBLES.md); compare them first (DUP-01). They have a different rights basis than the CC texts, so read each one's statement.

**Waves.** 45 entries carry wave 1 (46 in 2025), 26 carry wave 2 (40 in 2025) and 122 carry wave 3 (245 in 2025). 185 "to add" entries have no wave (new since 2025, or the title changed so the old row couldn't be matched). `build` prints the 151 rows of the 2025 snapshot that match no live title (122 wave 3, 14 wave 2, 15 others) and `open-bible-catalogue-2025.tsv` keeps them. The 14 wave 2 rows are the IRV entries and one more whose 2025 titles now belong to Davar Audio Bibles recordings (audio only, e.g. "Hindi Indian Revised Version (IRV) Old Testament"); the text IRV entries are Bridge Connectivity Solutions' ("Indian Revised Version (IRV) Assamese - 2019" and so on) and carry wave 2. Of the 122 unmatched wave 3 rows, 77 have no live "to add" entry at all in that language, so wave 3 needs re-planning before the owner decision O4; matching was by language and title only.

**Changes against the 2025 notes.**

- One wave 1 entry has no download: Tamil, "Biblica Open Indian Tamil Contemporary Version" (status `no download`). Another Biblica entry, the Cebuano audio edition, also lists none.
- Free Bible Version, Literal Standard Version and Biblia Livre Para Todos still carry two labels (mixed; OB-05). Versión Biblia Libre now carries "CC-BY-SA + CC-BY-ND" on the live page, so it is mixed too (it is already loaded as `vbl`, from eBible).
- Berean Standard Bible: the live page now says `PD` (BSB Publishing, LLC), the same as the site's label. The owner's decision stands either way. The status is `duplicate`.
- Palabra de Dios para ti is `CC-BY` on the live page; the site holds it as CC BY-SA from eBible, and the more open label is allowed (owner decision, 2026-12-22), with both labels recorded in the item's `note`.

**AI and machine translation.** The pages carry only a rights holder, a license list, scope, dates, download links and a one-line description. None of the 1,121 pages mentions machine or AI translation (words searched: machine, AI, artificial, automat, generated, Google Translate, ChatGPT, GPT, LLM, neural, software). **That is absence of a statement, not a clearance**: there is no description field to read. Rows are marked `none stated on the open.bible page` or, for the entries named in the task and the notes above, `unverified`:

| Entry | Rights holder on open.bible | Page says |
|---|---|---|
| Gods Boek (Dutch, Belgium) | Operation Mobilization International | "Bible Translation in Dutch (Belgium)", CC-BY-SA |
| Plain Indonesian Translation Project | The Our Language Bible Organization | "Plain Indonesian Translation", CC-BY-SA |
| Free Easy-to-read Bible (Mandarin) | Free Bible Ministry, Inc. | no method note, CC-BY-SA |
| Ndwewe Bible Version | The Word for the World International | CC-BY-SA |
| Southern Arabic | Pioneer Bible Translators | "Southern Arabic", CC-BY-SA |
| Indian Revised Version Malayalam 2025 | Bridge Connectivity Solutions Pvt. Ltd. | CC-BY-SA |

Each of these six needs the publisher's own page, or the copyright and method text inside the downloaded file, read before import (OB-05). Until then none is cleared.

**Publisher names.** The pages say "Rights holder", not "Provided by"; the table column is `rights_holder`. The biggest holders: Hosanna/Faith Comes By Hearing 198 (audio), The Word for the World International 149, Davar Audio Bibles 136 (audio), The Seed Company 93, Biblica, Inc. 88 (70 text to add, 15 audio, 2 with no download, 1 duplicate), Rhema for the Nations 67, eBible.org 56.

**Owner action.** To import any of these, the download files are needed. `open.bible` and `downloads.open.bible` were the granted hosts. Either approve `api.open.bible` (the host the "artifactContent" links use) or save the files by hand. The exact addresses are in each entry page under "Downloads", for example the Biblica New Arabic Version USX file: `https://api.open.bible/artifactContent/c4de893e-b328-4f89-b41d-59352e4e1541` (`b17e246951402e50-rev7-release.zip`). `sources/open-bible-catalogue/pages/<slug>.md` lists every file's name and address for an entry. No Bible was imported or downloaded in this task.

## Imported (OB-02, OB-03, OB-06, OB-07; 2026-12-23)

- **Biblica study notes, book introductions and key terms:** see [NOTES.md](NOTES.md).
- **54 Bibles and New Testaments** from waves 1 and 2, by `scripts/openbible.py` (entries in `config/sources.d/OB-06.json` and `OB-07.json`; zips in `sources/open.bible/`). Each zip's own metadata names CC BY or CC BY-SA. `scripts/verify/raw.py` finds every verse equal to its source.
- **Not in the verse text:** section headings, footnotes, cross-reference lines and paragraph or poetry layout (the site stores verse by verse). Psalm titles that stand before verse 1 are shown as titles. Verses the source joins ("11-12") show under the first number.
- **Not imported, already on the site** (99.8% or more of verses equal): New Arabic Version (`arbnav`) and the Bengali, Gujarati, Kannada, Marathi, Punjabi, Tamil, Telugu and Urdu IRV.
- **Not imported, method not stated:** Gods Boek, Plain Indonesian, Free Easy-to-read Bible (Chinese), Ndwewe, Southern Arabic, IRV Malayalam 2025.
- **Not imported, no licence inside the file:** Orthodox Jewish Bible, Bib Sen An (Haitian). Their open.bible pages say CC BY and CC BY-SA.
- **Still open:** OB-04 (the other loaded duplicates), OB-05 (mixed labels), Biblica entries with no wave, and waves 3 and the maps (owner decision O4).

## What open.bible is

Open.Bible says it is "your online hub for free Bible texts, audio Bibles, and maps, all freely released for use under Creative Commons licensing" ([home](https://open.bible/), [about](https://open.bible/about/)). Biblica manages it, and says translations reach it "within hours" of release into Creative Commons through the Digital Bible Library (DBL). The resources "are provided by their respective agencies under various CC license types", so the publisher differs per item. Pages show a "Provided by" line, such as Biblica, eBible.org, Pioneer Bible Translators, The Word for the World International, Wycliffe Bible Translators, Operation Mobilization and Davar Partners.

| Section | What it holds | Where the files really live |
|---|---|---|
| [Bibles](https://open.bible/bibles) | Text Bibles, audio Bibles (MP3 plus timing files) and one video, in 6 CC license types | Per-Bible downloads in USX, Paratext (USFM) and Word, served from `openbible-api-1.biblica.com/artifactContent/<id>` |
| Maps (`/maps/`, 2023 to 2025) | 70 Biblica Open Bible Maps: PDF, Adobe Illustrator, JPG and ZIP sets | `open.bible/wp-content/uploads/`. The 2026 capture of `/maps/` is "Page Not Found" |
| [Resources](https://open.bible/resources) | Links to Biblica Study Notes, Book Introductions and Key Terms, and to the Bible Image Library | GitHub: `BibleAquifer/BiblicaStudyNotes*` releases; `bibleimagelibrary.org` |

## Rights

open.bible says that CC BY and CC BY-SA translations "may be freely used" and that the other four types "may be used within their respective restrictions". Each product page names its license. The aggregator's label doesn't always match the publisher's:

| Item | open.bible label | Publisher or repository says | Rule applied |
|---|---|---|---|
| Berean Standard Bible | CC BY-NC-ND | Public domain. The site's `bsb` record says so | Duplicate; keep the site's label. The owner confirmed on 2026-12-22 that the Berean Bible is public domain |
| Palabra de Dios para ti | CC BY | CC BY-SA 4.0 (eBible; site's `pddpt`) | Use the stricter label |
| Versión Biblia Libre | CC BY-ND + CC BY-SA | CC BY-SA 4.0 (eBible; site's `vbl`) | Duplicate |
| Biblia Livre Para Todos | CC BY-ND + CC BY-SA | CC BY-SA 4.0 for the NT in open-bibles | Excluded until the SA file is identified |
| Projects with two labels (19 + 1 more) | for example "BY-NC-ND + BY-SA" | not known. Probably one license per file type | Excluded. A page must show the text file's own license |

Rule: record the publisher's license and the aggregator's label. Use the stricter one. Each USX or USFM file must carry its copyright text, and that text must match the label.

## Findings

### Bibles

The 2025 listing has 532 entries in about 280 languages. 274 languages have at least one entry to add.

| Status | Count | Meaning |
|---|---|---|
| To add | 331 | CC BY or CC BY-SA, text, not on the site. 162 full Bibles, 152 New Testaments, 17 smaller portions. 52 are "Biblica® Open" editions (39 Bibles, 12 New Testaments, 1 portion) in 47 languages |
| Duplicate | 40 | 5 are loaded texts. 35 are repeats inside open.bible (the same title twice, Ethiopic and Latin scripts, and 19 extra scripts of one Sanskrit NT) |
| Excluded | 59 | 39 have one non-commercial or no-derivatives license. 20 have mixed labels |
| Audio | 102 | Recordings (28 are Biblica's audio editions). Not a license problem. The site has no audio player, and audio doesn't bundle |

Audio, text and the "to add" count come from entry titles only, so a few entries marked "to add" may be audio. Check the page's "Available Downloads" before import. Biblica's entries were found by the name "Biblica" in the title. Biblica may also provide entries without that name; read each entry's "Provided by" line.

#### Duplicates of loaded texts

| open.bible entry | Site item | Basis |
|---|---|---|
| Berean Standard Bible | `bsb` | Same edition and name. The label differs; see Rights |
| Biblica Open Nova Bíblia Viva 2007 | `onbv` | Same Biblica edition. The site's record already names open.bible as the original work. |
| Palabra de Dios para ti | `pddpt` | Same Asociación Bíblica Latinoamericana text |
| Versión Biblia Libre | `vbl` | Same Gallagher and Barrios text |
| Translation for Translators in Portuguese | `tftp` | Same Wycliffe Associates NT |

These five are duplicates by name, publisher, year and scope. Compare verse text on the first import and record the result in the item's `note`.

#### Same name, different edition (add, with the year in the title)

The owner keeps every version, so these are added and the title carries the date:

- Indian Revised Version (IRV): open.bible lists a "2019" file and an undated file for Assamese, Bengali, Gujarati, Hindi, Kannada, Malayalam (also "2025"), Marathi, Odia, Punjabi, Tamil, Telugu and Urdu. [Candidate Bibles](BIBLES.md) lists the eBible `hin2017`, `benirv`, `urd` and the other IRV files. Import one source per language, compare the verse text, and keep both only if the text differs.

#### Biblica Open editions (52 to add)

All 52 are CC BY-SA 4.0 on open.bible and Biblica is the publisher, so they follow the permission above and the usual CC BY-SA duties (credit, link, say what changed, share alike, and Biblica's trademark terms). The license in each source file still has to be read at import. The `Biblica` rows of [open-bible-catalogue.tsv](open-bible-catalogue.tsv) (2025 snapshot: [open-bible-catalogue-2025.tsv](open-bible-catalogue-2025.tsv)) list them. They include the only open.bible texts in: Chinese (Simplified 2022, Traditional 2023), Arabic (New Arabic Version 2012), Hindi, Bengali, Tamil, Telugu, Kannada, Malayalam, Marathi, Nepali, Urdu, Persian, Hebrew (Living NT 2009), Spanish (Nueva Biblia Viva), Vietnamese (2015), Hungarian, Czech, Polish, Finnish, Icelandic, Slovak, Croatian, Serbian (2 scripts), Ukrainian, Estonian, Lithuanian (Luke and Acts), Norwegian (NT 2005), Swahili (2), Hausa, Yoruba, Igbo, Cebuano, Hiligaynon, Ndebele, Shona, Tswana, Twi (2), Luganda, Lingala, Kikuyu, Luo, Chichewa, Chhattisgarhi, Central Kurdish, Oromo (2 scripts), Kiyombe and Ewe. The Arabic text also appears as eBible `arbnav` in [Candidate Bibles](BIBLES.md); import it once and compare.

Nothing from api.bible or YouVersion is on open.bible, and none was looked at.

#### Gaps this fills

The site has no text in Arabic, Chinese, French, Hindi, Bengali, Urdu, Persian, Tamil, Telugu, Kannada, Malayalam, Marathi, Nepali, Turkish, Indonesian, Thai, Finnish, Romanian or modern Hebrew. The Biblica Open editions cover most of these except French, Turkish, Thai and Romanian.

### Excluded Bibles and reasons

| Reason | Entries (examples) |
|---|---|
| CC BY-NC-ND (25) | Thai KJV, Swedish Kärnbibeln, Elberfelder (bibelkommentare.de), Urdu Geo (3 scripts), English Majority Text Version, Family 35 Greek NT, Pular, Susu (2), Zaramo, Khanty (2) and others |
| CC BY-ND only (9) | Gdańska modernised (UBG), Yorumsuz Türkçe Çeviri (Turkish), Kapingamarangi, Yapese, Maale NT, Takuu, Tsakhur, Eastern Slovak Romani, Kharam |
| CC BY-NC only (5) | Belarusian (2), Malayalam Bible 1910 (3 entries), Chitwan Tharu |
| Only on api.bible or platform.youversion.com | Biblica texts such as the NIV family aren't downloadable from open.bible. They can't be held on the site, so they are out of scope |
| Mixed labels (20) | Free Bible Version, Literal Standard Version (NC + SA), Biblia Livre Para Todos, Dawro NT, Yalunka, Tay NT, and others |

These agree with the "Rejected or on hold" table in [Candidate Bibles](BIBLES.md) for Thai KJV, Turkish YTC and Urdu Geo. No excluded entry was reclassified from the publisher's side, because the publisher pages weren't reachable.

#### AI and machine translation

The seven entry pages that were readable (Gods Boek, Hiligaynon 2022, Aromanian, Haitian Creole (audio), Turkish YTC, Malayalam 1910 and Estonian (audio)) don't say machine or AI. That is not a check of the other entries. Before import, read each entry's description and the original publisher's page. These need an extra check first: Gods Boek, Plain Indonesian Translation Project, Free Easy-to-read Bible (Mandarin; a ministry translation developed from the English Free Bible Version, see note 7 in [Candidate Bibles](BIBLES.md)), Ndwewe, Southern Arabic, and IRV Malayalam 2025. If a description is missing, exclude.

### Maps and other downloads

| Item | License and evidence | Compared with the site | Status |
|---|---|---|---|
| Biblica Open Bible Maps: 10 Old Testament, 6 New Testament and 54 book-by-book maps (PDF, AI, JPG, ZIP sets). The book maps also come in black and white | "Biblica Open Bible Maps collection, copyright 2023 Biblica, Inc." under CC BY-SA ([maps page capture 2025-07-17](https://web.archive.org/web/20250717054331/https://open.bible/maps/)). The linked terms document wasn't readable. Trademark limits apply | The site's map is built from coordinates and verse links ([Map sources](MAPS_SOURCES.md)). These are pictures with no coordinates, so they can't feed places or journeys, and nothing in the site duplicates them | **To add, optional, low priority** as a picture gallery. Re-confirm that the files are still served: the 2026 `/maps/` page is gone. Import the 70 colour JPG or PDF files. Skip `.ai` (needs Adobe Illustrator) and the ZIP sets (repeat the files) |
| Sample: `01-The-Holy-Land_relief.pdf` | Wayback copy of the live file, 4,633,351 bytes, 1 page, a raster image. SHA-256 `3a9f3bd6a219f11d0674383d90ffa2e24e0f490cc7aed27742fcb19467f5e00b` | | Format checked |
| Biblica Study Notes (English), 751 notes | CC BY-SA 4.0, © 2023 Biblica Inc. ([README](https://github.com/BibleAquifer/BiblicaStudyNotes/blob/1a4501d9571f021bc99d07efb14c7bac79e5e13f/README.md)). English, 751 articles, keyed to verse ranges | Not duplicated. The site has Tyndale and unfoldingWord notes, not these. Written for the Berean Standard Bible, which the site carries as `bsb` | **To add** (first in the order) |
| Biblica Study Notes: Book Introductions (English), 66 | CC BY-SA 4.0, same publisher | New | **To add** |
| Biblica Study Notes: Key Terms (English), 551 | CC BY-SA 4.0. The README names it "Biblica Bible Dictionary" | New. A short dictionary, linked from the notes | **To add** |
| The same three, in 10 other languages | "adapted ... by Mission Mutual". The READMEs don't say whether people or software did the work | | **Excluded** until the method is confirmed. Rule 4: no AI material |
| Bible Image Library (`bibleimagelibrary.org`) | Each image has its own license. The site loads by script and couldn't be read | The site already hosts manuscript images by link | **Excluded** for now: license per image unknown, and some free image libraries hold AI-generated pictures |
| Audio Bibles (319 entries) and the one video | Per-entry CC labels | The site has no audio feature | Out of scope |
| Timing files (per audio Bible) | Same as the audio | | Out of scope |
| Word (`.docx`) downloads | Same text as USX or USFM | | Duplicate format |

## Import plan

Do the steps in this order. Don't start until hosting task C2 (bundling) is checked in a browser: without it, 162 full Bibles are about 10,700 extra files ([Hosting growth](HOSTING_GROWTH.md)).

| Step | What | Effort | Needs |
|---|---|---|---|
| 1 | Biblica Study Notes: notes (751), introductions (66), key terms (551), English | Medium: 2 to 3 days | An Aquifer importer beside `scripts/studynotes.py`, entries in `config/notes.json` pinned to the three commits and the three `English-json.zip` hashes in [Sources](SOURCES.md#openbible), and HTML-to-site-markup conversion. Notes cite the BSB's verse ranges, so map them to the site's English verse numbers. Keep wording unchanged. Link the `resource-ref` tags to the Key Terms |
| 2 | USX or USFM reader in `scripts/convert.py` (the site reads USFX, Zefania and OSIS). **Built (IMP-01, 2026-12-22):** `format` `usx` or `usfm`, for a file, a folder or the zip as downloaded. Proved on a public-domain BSB in both shapes from one source (31,086 verses equal). Still to run: `onbv` from open.bible's own USX or USFM | Medium: 1 to 2 days | A parser, a test against `onbv` (convert the same text both ways and compare verses), and `admin.py` format detection |
| 3 | Wave 1: 46 Biblica Open Bibles in major languages (Chinese 2022 and 2023, Arabic, Hindi, Bengali, Tamil, Telugu, Kannada, Malayalam, Marathi, Nepali, Urdu, Persian, Hebrew NT, Spanish, Vietnamese, Hungarian, Czech, Polish, Finnish, Icelandic, Slovak, Croatian, Serbian, Ukrainian, Estonian, Lithuanian portions, Norwegian NT, Swahili (2), Hausa, Yoruba, Igbo, Cebuano, Hiligaynon and others) | Small per Bible, about 1 day for the first 10, then batches | One `config/sources.json` item each, with `lang` and `region`, the year in the title, and the credit line below. Run the checks in the next section |
| 4 | Wave 2: 40 Bibles (IRV, Dutch, Orthodox Jewish Bible, Translation for Translators English, Central Kurdish, Oromo, and others) | Small per Bible | Same, plus the IRV source choice above |
| 5 | Maps gallery, 70 pictures | Small: 1 day | A new item type or a section on the map pane; the credit; a link back to Biblica. Optional |
| 6 | Wave 3: 245 minority-language Bibles and New Testaments | Large in total, mechanical per item | Owner approval first. ISO language names, `lang` codes, a source check per entry, and an AI-description check |

Order inside the Bible waves: languages the site lacks, then new editions of languages it has, then repeats of a loaded text (skipped).

## Check each import

1. Read the entry page and note the "Provided by" publisher, the license and the description. Reject any machine-translation or AI note.
2. Download USX or USFM. Record the SHA-256 and the artifact id from the download link.
3. Confirm the copyright text in the file matches the page's license.
4. Count books and verses. Compare with the page's scope and against the nearest loaded text.
5. For a suspected duplicate, compare verse text with the loaded item: normalise white space and punctuation, then count equal verses. 98% or more equal is a duplicate. Record the figure in `note`.
6. Check encoding: NFC text, no byte-order mark, no replacement characters.

## Credits

Every imported item should say that it came through open.bible and link both ways. Recommended `attribution` line:

> `<Title>`, © `<year>` `<holder>`, `<license>`. Original publisher: `<publisher> (<link>)`. Obtained through [open.bible](https://open.bible/) (`<entry link>`). `<Biblica trademark line, if any>`. Changes: converted from USX/USFM to the site's JSON; wording unchanged.

For the in-app Sources pane and [NOTICE](../NOTICE.md), without editing them now:

- Add two optional fields to each item's `meta.json` and to `config/sources.json`: `via` (for example `open.bible`) and `via_url` (the entry page).
- `site/js/viewers/sources.js` should show "Obtained through open.bible" with that link, after the "Source" line, and filter on the word `open.bible`.
- `scripts/sources.py notices` should print `via` in each NOTICE.md table row and add an "open.bible" heading with the pinned listing capture. Biblica texts also carry the trademark line, as `onbv` already does.
- Existing items that came from [open-bibles](SOURCES.md) keep their source. Only `onbv` names open.bible, and its credit already does.

## File budget

The built site has about 1,600 of 20,000 files after bundling. Per-item sizes weren't measured. The estimates below use about 3 files per bundled item, as in [Hosting growth](HOSTING_GROWTH.md), and 66 per-book files per item without bundling.

| Step | Items | Files after bundling | Files without bundling |
|---|---|---|---|
| Study notes (3 works) | 3 | about 100 | about 800 |
| Wave 1 | 46 | about 140 | about 2,200 |
| Wave 2 | 40 | about 120 | about 2,000 |
| Maps gallery | 70 pictures | 70 (pictures don't bundle) | 70 |
| Wave 3 | 245 | about 740 | about 6,900 |
| **Total** | | **about 1,170** | about 12,000 |

The site would be near 2,770 files (14%). The 10,000 or so files of a whole-Bible commentary don't fit in the remaining space; nothing here competes with them. Without bundling, the total would pass 20,000 files on top of the current 13,700, so bundling comes first. Packed text size is about 1 GB of JSON for waves 1 to 3, and about 300 MB packed (estimate).

## Not verified

- The live open.bible catalogue (2026), the per-entry license and description of about 520 entries, and every download.
- The text of the maps' license document, and whether the map files still exist.
- That entries marked "to add" are text and not audio.
- Whether the Mission Mutual translations of the study notes were made by people or by software.
- All duplicate decisions by verse text.
