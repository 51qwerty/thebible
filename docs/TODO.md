# To-do

Work through steps 1 to 4 in order. Each step is finished when its "Done when" line is true. Background is in [PLAN.md](PLAN.md), and the request and all review findings are in [FEATURE.md](../FEATURE.md).

## Hosting phases (decided 2026-12-16; design: [HOSTING_DESIGN.md](HOSTING_DESIGN.md))

**Phase A: stage the raw files in Filebase** (no Cloudflare account needed)
- [x] A1. `scripts/stage.py`: deterministic archives, `config/stage.lock.json`, `lock` and `check`
- [x] A2. `push` and `pull` with checksum verification and safe unpacking; offline tests with a fake S3
- [x] A3. Prove that a pull into an empty folder reproduces the raw files, and that a build from it equals today's build byte for byte
- [x] A4. Manual GitHub workflow: pull, verify, build (publishes nothing); document the owner's steps (written, not yet run on GitHub: that is A5)
- [ ] A5. (owner) First real `push`, then run the workflow from A4
- [ ] A6. (owner approval) Remove large raw files from git, without rewriting history

**Phase B: Cloudflare** (waits for the owner's account)
- [x] B1. (owner) Cloudflare account, API token and account ID as GitHub secrets
- [x] B2. Port `thebible-cloudflare.patch`; pin the action; separate stage and prod Workers
- [x] B3. Stage detection and service worker for a stage Worker served at its root
- [x] B4. CI report of files, size and headroom; fail over the limits
- [ ] B5. (the workflow no longer uploads data or publishes Pages; the live check and clean-up remain) After checking the live site: remove the Filebase data upload and `gh-pages` publishing, and unpublish Pages

**Phase C: growth**
- [ ] C1. Base address per content item in the manifest
- [ ] C2. Loaders ask for logical keys; bundle small files
- [ ] C3. Incremental builds per content item

## Where things stand (2026-12-15)

The merged branch `dictionaries_and_supportingdocs` (commit b9f5ec1, local, 26 commits ahead of `origin`, which is still at 1941b9a and has a broken `data.js`: push before releasing) passes `python3 scripts/build.py --strict` and the Node and Python tests. Nothing in this round has been tried in a browser or on a phone. Commits made in this sandbox are unsigned (no `ssh-keygen`); re-sign them before pushing if you want that.

**Built this round:** rights schema and Sources pane line; Byzantine text, Brenton Septuagint, SBLGNT apparatus, Keil & Delitzsch; commentary search and Matthew Henry's clickable references; word popup, phone tool sheet, per-version offline download; "Cited by" and probable OT quotations; map data from Theographic and OpenBible with journeys by passage and chapter/book maps; Spurgeon's 3,534 sermons; notes tags and export; variant notes; verified Brenton and versification fixes; lossless `--pack`; release to the Filebase bucket (incremental upload, smoke test, `docs/HOSTING.md`).

**Size:** 521 MB per site plain, 253 MB with `--pack` (proved byte-identical after unpacking). The build limit is now 2000 MB per site; the Filebase free plan holds 5 GB, so production plus staging fit with room.

**Hosting:** Filebase free plan, S3 bucket `thebible`, folders `prod/` and `stage/`. Not yet run against Filebase. The first real run will show where `index.html` is served, the right endpoint (`.com` or `.io`), the public URL, whether headers come back as set, and whether deletes count as writes. Limits to watch: 100,000 write and 1,000,000 read operations a month, and one account-wide key.

**Needs you (not agents)**
- Do the setup in `docs/HOSTING.md` (environments `stage` and `prod`, keys, variables, tag protection), push, and run `scripts/release.sh stage`.
- Check on a real phone and desktop browser: the word popup, the tool sheet, offline download, the compressed `Cited by` files, the maps and journeys, the sermons viewer, Brenton labels.
- Answer the archaeology questions (scope, reviewer, stance on disputed claims, allowed sources, entry format, sign-off).
- Decide: Jamieson-Fausset-Brown (permission to republish), whether browser notes stay unencrypted, whether to hide the probable OT quotations, whether to keep unsigned commits.
- Reviews by people: Find Help (pastoral), the variant notes (a second reader), Czech and Hungarian verse numbering (a native reader), the Webster and Strong's credits, and the sermon text against an original printing.

**Loose ends for the next session**
- Versification: most of Job, 2 Cor 13 and about 14 Hungarian chapters are unresolved (`docs/DATA_VERIFICATION.md` section 15).
- `scripts/kd.py` (Keil & Delitzsch check) is slow and run by hand.
- Add the new importers' sources to `config/sources.json`; give six items a `source_url`; regenerate `NOTICE.md`.
- 16 sermons are not indexed by passage; the source has no preaching dates.
- Notes stored against a verse range or a single word (`NOTE_KEY` in `store.js`).
- The `worktree-agent-*` branches and the worktrees under `.claude/worktrees/` are backups from the crashed session and this round; delete them once you are happy with the merges.

## Step 1: phone Library and Word Study (built, needs a phone check)

- [x] `site/js/main.js`: close the Library (`lib-open`) when an item is opened or added to a Bible pane
- [x] `site/js/main.js`: when a word is tapped and Word Study is already open, expand it and scroll it into view
- [ ] Try both on a phone, along with continuous scrolling (including scrolling up) and the new Places base map

**Done when:** tapping a Library item or a second word on a phone visibly shows the result.

## Step 2: verb-tense codes in the Greek (done)

Numbers from G5627 to G5772 are tense codes, not Strong's entries. They are on 27,898 words in Nestle 1904 and 27,401 in SBLGNT, always beside the real number.

- [x] `scripts/convert.py`: make `nestle_csv_to_tagged` drop numbers above the lexicon's range, as `strongs_ids` already does
- [x] Clean the committed `content/original/nestle1904/text.json` the same way
- [x] Reconvert SBLGNT, which takes its numbers from Nestle: `python3 scripts/sources.py sync sblgnt --force`
- [x] Find the upstream Nestle 1904 file, confirm its license, and keep it in `sources/`
- [x] `scripts/build.py`: fail on a Strong's number outside the lexicon's range

**Done when:** neither Greek text has a number above G5624, no word has lost its real number, and the build checks it.

## Step 3: verse numbering and the Hebrew re-import (built, needs a browser check)

- [x] List the texts that number verses differently from the KJV
- [x] Mapping tables: `VerseMap.xml` for Hebrew, Copenhagen Alliance tables for the others, both kept in `sources/`
- [x] `morphhb` importer: Strong's numbers, morphology, ketiv and qere
- [x] Split the five partial Hebrew verses; convert numbering during the build (`scripts/versify.py`)
- [x] Replace the damaged Hebrew, credit Open Scriptures, regenerate the concordance
- [x] Remove the legacy `vulgate`; `clementine` is now labelled "VUL"
- [ ] On stage: "Psalm 23" in Douay-Rheims and the Vulgate, Ezekiel in Hebrew, Joel 2:28 side by side
- [ ] Tell users that highlights or notes made on renumbered verses may now sit on a different verse
- [ ] Later: label the Aramaic passages; spot-check Danish, Czech, Swedish and Hungarian chapters that still differ

**Done when:** "Psalm 23" shows the shepherd psalm in every text, Ezekiel has Hebrew under `Ezek`, and Joel 2:28 lines up across Hebrew and English.

## Step 4: commentaries

Matthew Henry (built, needs a browser check)

- [x] Choose a transcription of the full Matthew Henry and read its terms (`lyteword/mhenry-complete`, CC0)
- [x] Keep the files in `sources/` at a pinned version; `sources.py` handles commentary
- [x] Convert to the commentary format, with English references
- [x] `scripts/build.py`: split commentary by chapter (GitHub Pages compresses the files itself)
- [x] Viewer: introductions, source and license line, filter within a chapter
- [x] "Commentary" in the verse menu
- [x] Total size: about 694 MB for production and staging together (limit 1 GB)
- [ ] On stage: open a verse's menu and choose "Commentary: Matthew Henry"; try Genesis 1, Psalm 119, John 3:16
- [x] Compare a few chapters with CCEL (seven chapters, 99.9% or better)

Later

- [x] Spurgeon's *Treasury of David* and Keil & Delitzsch (Old Testament) are built; JFB is **blocked**: its CCEL terms need the owner's permission to republish (see COMMENTARIES.md)
- [x] Search across a whole commentary (chapter-level word index, built; not tried in a browser)
- [x] Make the Bible references inside comments clickable (Henry linked at build time, about 75,000; about 480 Henry and 900 Clarke citations stay as text because the source lost the book number)

**Done when:** choosing a verse opens Matthew Henry's comment on it, with its source and license shown.

## Publishing each step

- [ ] Commit on the branch, `scripts/release.sh stage` (publishes to the bucket's `stage/` folder), check it, then merge and `scripts/release.sh prod` (publishes to `prod/`). One-time setup and rollback: [HOSTING.md](HOSTING.md)

## Decisions needed before the step that uses them

- [x] Step 3: remove the legacy `vulgate` and use `clementine` (decided)
- [x] Step 4: the full Matthew Henry (decided)
- [x] Merge `FEATURES.md` into `FEATURE.md` (done)

## After step 4

Text and licensing
- [x] Credit both Strong's dictionaries (Hebrew CC BY 4.0, Greek CC BY-SA, `share_alike` set); check how the Sources pane shows it, and regenerate `NOTICE.md`
- [x] Rename "Webster 1828": now "Webster's Dictionary (1913)", Gutenberg #29765; the id `webster1828` is kept so saved links work
- [x] Replace or relabel the old `web` draft (now "World English Bible (Free Bible Software Group file)"); sources recorded for `asv`, `darby`, `web`, `ylt`, `kjv`, checked against the upstream files
- [x] Stop labelling source-supplied English Strong's tags "exact"
- [x] Fix backticks shown for apostrophes in WEB, ASV and YLT (`fix_quotes`)
- [x] One rights and provenance schema for all content, with "What may I do with this?" in the Sources pane (`check_rights` in `build.py`)

Reading and study
- [x] Accept "John 3 16" and "1st Corinthians 13"; "john316" no longer opens John 21 (`tests/refs.test.mjs`, 21 cases)
- [x] Search the whole Bible by default, with no silent 300-result cut-off; `a | b` and `a OR b` added
- [x] Fix verse ranges that cross chapters (John 3:16-4:2)
- [x] Keyboard and screen-reader word lookup; restore focus outlines (needs a real-browser check)
- [x] Book and chapter picker, bookmarks, reading plans, topical index
- [x] Import OpenBible.info cross references
- [ ] Incoming cross references are built ("Cited by"); still to decide: the arc and Sankey views
- [ ] Topical studies: see [TOPICAL.md](TOPICAL.md)

Sermons
- [x] Settle the rights to the Spurgeon sermon text (owner: public domain; the source repository is CC0)
- [x] New sermon type and viewer, indexed by passage (3,534 sermons; 16 not indexed)

Geography and archaeology
- [x] Public-domain base map for Places
- [x] Places with every passage, linked from the text (verse menu: "Places in this verse/chapter")
- [ ] Journeys, region outlines and "Open in Google Maps" links are built from sourced data (Theographic, OpenBible); tribal territories and the Exodus route have no source and were removed; the opt-in online map is still open
- [ ] Archaeology entries with citations and disputed views (waiting on the owner's answers: scope, reviewer, stance, sources, format, sign-off)

Original texts and manuscripts
- [ ] Aramaic passages are labelled; word-level Aramaic tagging is not done; choose the edition per language
- [ ] Byzantine Majority Text and the Brenton Septuagint (English) are built; Textus Receptus is not. Brenton needs verse-by-verse checks of Psalms, Jeremiah, Daniel, Esther and Ezra-Nehemiah
- [ ] Manuscript links and Leningrad Codex images, mapped to passages
