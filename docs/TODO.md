# To-do

Work through steps 1 to 4 in order. Each step is finished when its "Done when" line is true. Background is in [PLAN.md](PLAN.md), and the request and all review findings are in [FEATURE.md](../FEATURE.md).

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

- [ ] JFB and Spurgeon's *Treasury of David* (there is room for about one more work this size in two environments)
- [ ] Search across a whole commentary
- [ ] Make the Bible references inside comments clickable

**Done when:** choosing a verse opens Matthew Henry's comment on it, with its source and license shown.

## Publishing each step

- [ ] Commit on the branch, `scripts/release.sh stage`, check `/staging/`, then merge and `scripts/release.sh prod`

## Decisions needed before the step that uses them

- [x] Step 3: remove the legacy `vulgate` and use `clementine` (decided)
- [x] Step 4: the full Matthew Henry (decided)
- [x] Merge `FEATURES.md` into `FEATURE.md` (done)

## After step 4

Text and licensing
- [ ] Credit both Strong's dictionaries (Greek is CC BY-SA)
- [ ] Rename "Webster 1828" (a 1913 or later text) and confirm its source
- [ ] Replace or relabel the old `web` draft; record sources for `asv`, `darby`, `web`, `ylt`
- [ ] Stop labelling source-supplied English Strong's tags "exact"
- [ ] Fix backticks shown for apostrophes in WEB, ASV and YLT
- [ ] One rights and provenance schema for all content, with "What may I do with this?" in the Sources pane

Reading and study
- [ ] Accept "John 3 16" and "1st Corinthians 13"; stop "john316" opening John 21
- [ ] Search the whole Bible by default, with no silent 300-result cut-off
- [ ] Fix verse ranges that cross chapters
- [ ] Keyboard and screen-reader word lookup; restore focus outlines
- [ ] Book and chapter picker, bookmarks, reading plans, topical index
- [x] Import OpenBible.info cross references
- [ ] Show incoming cross references; decide on the arc and Sankey views
- [ ] Topical studies: see [TOPICAL.md](TOPICAL.md)

Sermons
- [ ] Settle the rights to the Spurgeon sermon text
- [ ] New sermon type and viewer, indexed by passage

Geography and archaeology
- [x] Public-domain base map for Places
- [ ] Places with every passage, linked from the text
- [ ] Route maps, tribal areas, "Open in Google Maps" links, opt-in online map
- [ ] Archaeology entries with citations and disputed views (needs a reviewer)

Original texts and manuscripts
- [ ] Aramaic tagging; choose the edition per language
- [ ] Byzantine, Textus Receptus and Brenton Septuagint
- [ ] Manuscript links and Leningrad Codex images, mapped to passages
