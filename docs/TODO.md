# To-do

The master list of outstanding work, split into tasks for sub-agents and grouped into waves, is [WORK_QUEUE.md](WORK_QUEUE.md); the standing rules for those agents are in [AGENT_BRIEF.md](AGENT_BRIEF.md).

Work through steps 1 to 4 in order. Each step is finished when its "Done when" line is true. Background is in [PLAN.md](PLAN.md), and the request and all review findings are in [FEATURE.md](../FEATURE.md).

## Hosting phases (decided 2026-12-16; design: [HOSTING_DESIGN.md](HOSTING_DESIGN.md))

**Phase A: stage the raw files in Filebase** (no Cloudflare account needed)
- [x] A1. `scripts/stage.py`: deterministic archives, `config/stage.lock.json`, `lock` and `check`
- [x] A2. `push` and `pull` with checksum verification and safe unpacking; offline tests with a fake S3
- [x] A3. Prove that a pull into an empty folder reproduces the raw files, and that a build from it equals today's build byte for byte
- [x] A4. Manual GitHub workflow: pull, verify, build (publishes nothing); document the owner's steps (written, not yet run on GitHub: that is A5)
- [ ] A5. (owner) First real `push` (done 2026-12-16), then run the workflow from A4
- [ ] A6. (owner approval) Remove large raw files from git, without rewriting history

**Phase B: Cloudflare** (stage is live; prod is pending)
- [x] B1. (owner) Cloudflare account, API token and account ID as GitHub secrets
- [x] B2. Port `thebible-cloudflare.patch`; pin the action; separate stage and prod Workers
- [x] B3. Stage detection and service worker for a stage Worker served at its root
- [x] B4. CI report of files, size and headroom; fail over the limits
- [ ] B5. (the workflow no longer uploads data or publishes Pages; the live check and clean-up remain) After checking the live site: remove the Filebase data upload and `gh-pages` publishing, and unpublish Pages

**Phase C: growth**
- [ ] C1. Base address per content item in the manifest
- [x] C2. Loaders ask for logical keys; bundle small files (`build.py --bundle`; not yet checked in a browser)
- [ ] C3. Incremental builds per content item

## Content phases

Plan: [CONTENT_PLAN.md](CONTENT_PLAN.md).

**1. Fix what's live**
- [x] Correct the apparatus and Byzantine statements in the compare view
- [x] Remove the variant notes' attribution to NA28, UBS, and Metzger, and show that they aren't checked
- [x] Link topics, Daily Light, sermons, and maps from the start screen and help

**2. Add small data**
- [x] UBS Parallel Passages; the "probable quotation" guess is removed
- [x] All place identifications with scores
- [x] Textus Receptus
- [ ] Other Greek editions
- [x] Greek Septuagint: First1KGreek was rejected (Ecclesiastes missing, scanning faults); Brenton's Greek text from eBible is imported as `grcbrent` (LANG-02)
- [ ] Missing-language Bibles, after checking each license

**3. Find published guides** (public domain; no AI-written content)
- [x] Book introductions ([BOOKS.md](BOOKS.md))
- [x] Introductions to reading the Bible
- [ ] Indexes of well-known stories and passages
- [ ] Money, measures, time, and feasts
- [x] Glossaries of Bible words

**4. Add large works** (after hosting task C2)
- [x] Translators' and study notes ([NOTES.md](NOTES.md)); Tyndale introductions, themes and profiles need the official download
- [x] ISBE
- [x] Easton, Hitchcock's Bible Names and Schaff's Dictionary: imported from CCEL (CCEL-01, CCEL-02)
- [x] UBS dictionaries and handbooks
- [ ] STEPBible lexicons and names: waits on your decision ([SOURCES.md](SOURCES.md#encyclopedia-lexicons-and-handbooks))
- [ ] Commentaries from more traditions (Calvin and Rashi added; Ryle has no proofread copy; Catena Aurea waits on the CCEL decision)
- [x] Josephus and the Apostolic Fathers

**Word lookup** ([WORD_LOOKUP.md](WORD_LOOKUP.md))

- [x] Phase 1: press and hold any word (not yet tried in a browser)
- [ ] Phase 2: Greek in the background texts
- [ ] Phase 3: French and other languages, as their Bibles are added

**Bibles** ([BIBLES.md](BIBLES.md))

- [x] Settle the Danish 1931 Old Testament's rights: the owner approved its use on 2026-12-22 (US public domain from 2027-01-01); recorded in the registry, Sources pane and NOTICE.md
- [x] Import Danish OT 1871 + NT 1907 (`danish1871`) and the reusable `scrollmapper` format
- [ ] Spot-check the 12 chapters of `danish1871` that still differ from the KJV after conversion (list in BIBLES.md)
- [ ] Import the other scrollmapper texts in BIBLES.md with the same format

**5. Waiting on others**

- [ ] CCEL permission (Easton, Hitchcock, Catena Aurea, Nave) and STEPBible approval: requested by the owner on 2026-12-16; keep for later

**6. Waiting on you**
- [ ] Decide on UBS Bible routes, non-commercial licenses, CCEL permission, and archaeology

**Later**
- [ ] Pastoral care content
- [ ] Crisis phrases in topic search (deferred by the owner, 2026-12-16)

## Where things stand (2026-12-16)

- Stage and prod are live on Cloudflare (prod deployed 2026-12-16 from `phasec_hostingandcontent`).
- Source files are staged in Filebase. The check workflow hasn't run.
- Bundling (hosting phase C) is on hold.
- Check the site on a real phone and desktop browser. Offline use and most new viewers haven't been tried.
- People still need to review the topic lists, variant notes, Czech and Hungarian verse numbering, and sermon text.

The sections after this one record earlier work.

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
- [ ] Later: label the Aramaic passages; a speaker reads the Danish, Czech, Swedish and Hungarian chapters changed by QA-01 (owner check C9; the list of what is left is in DATA_VERIFICATION.md 15.3)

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
- [ ] Byzantine Majority Text and the Brenton Septuagint (English) are built; Textus Receptus is not. Brenton verse-by-verse checks of Psalms, Jeremiah, Daniel, Esther and Ezra-Nehemiah are done (QA-02, DATA_VERIFICATION 15.1); the Sirach prologue is chapter 0 of Sirach in Brenton (owner decision 2026-12-22; real-browser check of Sirach 0, the chapter picker and a cross reference pending); Exodus 36-39 numbering stays open
- [ ] Manuscript links and Leningrad Codex images, mapped to passages
