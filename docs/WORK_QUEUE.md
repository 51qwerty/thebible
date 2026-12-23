# Work queue

The master list of outstanding work, written 2026-12-22. Each task can go to one sub-agent. Waves say which tasks can run together without editing the same lines. Standing rules for every agent are in [AGENT_BRIEF.md](AGENT_BRIEF.md); give an agent that page plus the task text.

This page replaces no other. The reasons and evidence stay in [BIBLES.md](BIBLES.md), [OPEN_BIBLE.md](OPEN_BIBLE.md), [CCEL.md](CCEL.md), [WORD_LOOKUP.md](WORD_LOOKUP.md), [HOSTING_GROWTH.md](HOSTING_GROWTH.md), [TODO.md](TODO.md) and the reviews. When a task finishes, the integrator ticks it here and in TODO.md.

## Done

Merged into `word_lookup` by 2026-12-22:

- Wave 1, all of it: INFRA-01, INFRA-02, DUP-01, IMP-01, IMP-02, LANG-01, LOOK-01, QA-01, QA-02.
- Wave 2, in part: LIB-01, LANG-02 to LANG-09, OB-01, OB-02, OB-03, CCEL-01. Still to do: HOST-01, HOST-02, QA-03.
- LANG-11, the eBible long tail (2026-12-23).
- Wave 3, in part: CCEL-02 to CCEL-05, and CCEL-06 without Schaff's Creeds of Christendom (the 1931 text; public domain in the US from 2027-01-01).
- Wave 4, in part: CCEL-07. See [CCEL.md](CCEL.md#what-was-imported-ccel-03-to-ccel-07).
- Wave 2 and 3, open.bible (2026-12-23): OB-02, OB-03, OB-06, and OB-07 except the entries listed in [OPEN_BIBLE.md](OPEN_BIBLE.md#imported-ob-02-ob-03-ob-06-ob-07-2026-12-23).

## How to read a task

- **Size** is S (under 3 hours), M (3 to 8) or L (over 8). **h** is the estimate of Claude's working time, not elapsed time.
- **Files** is the number of files added to the built, bundled site (now about 1,617 of 20,000). A bundled Bible or lexicon adds about 3 files, a bundled commentary 10 to 25.
- **Shared** lists the shared files the task may edit, additively only (see [AGENT_BRIEF.md](AGENT_BRIEF.md#files-you-share-with-other-agents)). A task never edits `NOTICE.md` or `config/stage.lock.json`; the integrator regenerates them after each wave.
- **Flags:** **[D]** needs an owner decision, **[A]** needs an owner action, **[B]** needs a real browser (owner), **[N]** needs a host that was unreachable from the research machine, so the owner may have to download the file.
- **Rights** is the area's rule, below, unless the task adds one.

### Rights rules by area

| Area | Rule |
|---|---|
| Bibles (LANG, OB) | Public domain, CC0, CC BY, or CC BY-SA only. Read the license in the source file and at the distributor; use the stricter label if they differ. Biblica texts carry the trademark line and credit open.bible with `via` and `via_url`. BY-SA sets `share_alike`. Reject NC, ND and permission-only |
| CCEL | CCEL public-domain works only, each credited and linked to its CCEL page. Tier A (the file says "Public Domain") after CCEL-00. Tier B (rights field empty) only after CCEL confirms in writing. Never import CCEL's own descriptions, cover art or introductions |
| Word lookup | Wiktionary extracts (CC BY-SA) are decided and in use. Add LSJ, Littré and others only after reading the license in the source repository |
| Hosting, quality, manuscripts | No new third-party content. Manuscript images stay on the holders' servers |

## Owner decisions and actions

These block the most work. Resolve them in this order.

| # | Type | What | Blocks |
|---|---|---|---|
| O1 | A | CCEL's written permission is held by the owner (confirmed 2026-12-22; kept outside the repo, not shown on the site). Still open (CCEL-00): CCEL's credit wording, and whether blank-rights works (tier B) are covered | All of CCEL after CCEL-01's first import; Nave, Catena Aurea, Expositor's |
| O2 | A | Download the files the sandbox can't reach (eBible.org USFX, open.bible USX or USFM and the live catalogue, Tyndale's official download) into a folder the dispatcher names | LANG-01 (partly), LANG-02 to LANG-09, IMP-01's test, OB-01 to OB-07, QA-04 |
| O3 | A | Run `stage.py lock` and `stage.py push` after each wave, on the machine that holds the full raw set (it includes the 354 MB `sources/wiktionary/`) | Every wave's hand-over; raw files for stage and prod builds |
| O4 | D | Approve open.bible wave 3 (245 minority-language texts), and the maps gallery | OB-08 to OB-10 |
| O5 | D | Choose the custom domain (about $11 a year) before the public prod launch. Notes, highlights and offline copies are stored per web address | HOST-05, and any public launch |
| O6 | D | Approve removing large raw files from git without rewriting history (A6) | HOST-03 |
| O7 | D | German Schlachter 1951: eBible says CC BY 4.0, CrossWire says non-commercial. Confirm with the publisher or skip | LANG-10 |
| O8 | D | Archaeology: scope, reviewer, stance on disputed claims, sources, format, sign-off | ARCH-01 |
| O9 | D | STEPBible approval (requested 2026-12-16), UBS Bible routes, non-commercial licenses (Dead Sea Scrolls, Peshitta, Samaritan Pentateuch), Leningrad Codex image permission | STEP-01, ROUTE-01, MS-01 |
| O10 | A | Real-browser checks, listed under [Owner checks](#owner-checks-real-browser) | Ticking off 12 built items; HOST-04 |
| O11 | A | GitHub: run the staged-files check workflow (A5); live-check both sites. Prod has been deployed since 2026-12-16, so the Worker token fix is done | HOST-04 |
| O12 | D | Biblica, API.Bible and YouVersion terms and keys for the remote-Bible design (API-01) | API-01 to API-03 |

## Tasks

### Foundations (Wave 1)

**INFRA-01 Credit plumbing: `via`, `via_url`, and a shared credit link** (M, 5 h) [no owner needs]
- Goal: Add optional `via` and `via_url` fields to the registry, `meta.json`, the Sources pane, NOTICE.md and the handout, and one shared helper that prints the credit line with its link in every viewer. open.bible and CCEL both use it ([OPEN_BIBLE.md](OPEN_BIBLE.md#credits), [CCEL.md](CCEL.md#where-the-credit-shows)).
- Needs: nothing.
- Touches: `check_rights` in `scripts/build.py`, `scripts/sources.py` (`write_meta`, `cmd_notices`), `site/js/viewers/sources.js`, `commentary.js`, `lexicon.js`, `reader.js`, `background.js`, `wordstudy.js`, `handout.js`, a new `site/js/core/credit.js`, tests.
- Shared: owns the viewers above this wave. `build.py` and `sources.py` additively.
- Files: 0. 
- Checks: new Node test for the helper (with and without `via`); Python test that NOTICE.md prints `via`; build passes strict; every existing item's rendered credit is unchanged.
- Rights: the helper must never hide the CCEL or Biblica link.

**INFRA-02 Registry fragments** (S, 2 h)
- Goal: Let `config/sources.d/*.json` add items to the registry, so parallel import agents never edit the same array. Fragments are merged in file-name order and checked for duplicate ids.
- Needs: nothing. Merge before Wave 2.
- Touches: `scripts/sources.py` (`load`, `save`, `pick`), tests.
- Shared: `sources.py` (additive). `config/sources.json` is untouched.
- Files: 0. 
- Checks: unit tests (merge, duplicate id fails, `save` doesn't fold fragments into the main file); `sources.py status` and `notices` unchanged on today's data.

**DUP-01 Verse-text duplicate checker** (S, 3 h)
- Goal: A script that compares a raw or converted text with every loaded Bible: normalise white space, punctuation and case, count verses that are equal, and report the share. 98% or more equal is a duplicate; the figure goes in the item's `note` ([OPEN_BIBLE.md](OPEN_BIBLE.md#check-each-import) step 5).
- Needs: nothing. Required before every task that imports a text that might repeat a loaded one (OB-*, LANG-06, LANG-07).
- Touches: new `scripts/verify/duplicates.py`, `tests/test_duplicates.py`.
- Shared: none.
- Files: 0. 
- Checks: fixtures with an exact, a near and an unrelated text; run against the loaded `onbv` and `tftp` as a self-test.

**IMP-01 USX and USFM reader** (L, 8 h) [N]
- Goal: Read open.bible's USX and Paratext (USFM) downloads in `scripts/convert.py` and detect them in `sniff` and `admin.py`. Prove it by converting `onbv` both ways and comparing every verse.
- Needs: the `onbv` USX or USFM file from open.bible (O2). Build and test the parser on fixtures first, then run the comparison.
- Touches: `scripts/convert.py` (new functions only), `scripts/admin.py`, `scripts/verify/raw.py`, `tests/test_usx.py`.
- Shared: `sources.py` format dispatch (one line). Merge with IMP-02 in one pass; they edit different functions.
- Files: 0. 
- Checks: `onbv` from USX equals `onbv` already built (verse text, headings dropped as today); footnotes, `\w` word markers, `\add` and `\qs` handled; a made-up book id fails; NFC and no byte-order mark.
- Rights: no text is imported by this task.

**IMP-02 eBible USFX hardening and fetch helper** (M, 3 h) [N]
- Goal: Make the USFX reader handle eBible's combined book codes and Greek ids (Nehemiah, Daniel, Esther in `grcbrent`), and add a `fetch` command that downloads an eBible zip, records its SHA-256 and writes the registry fragment. eBible downloads have no checksum today.
- Needs: INFRA-02 for the fragment output (can start without it).
- Touches: `scripts/convert.py` (`usfx_to_collector` only), `scripts/sources.py` or a new `scripts/ebible.py`, tests.
- Shared: `convert.py` (own function only).
- Files: 0.
- Checks: existing USFX Bibles build byte for byte as before; `grcbrent` has Neh, Dan, Esth, Eccl; an unknown book code stops the import.

**QA-01 Verse numbering of Danish, Czech, Swedish and Hungarian** (M, 8 h)
- Goal: Resolve the chapters that still differ from the KJV: Danish `danish1871` (Gen 43, Num 29, 1 Sam 23, Job 38 and 41, Dan 5 and 10, Hos 11 and 13, Jonah 1, Nah 1, Zech 1), the older Danish (4), Czech `bkr` (6), Swedish (6) and Hungarian `karoli` (27). Add one evidenced override per fix ([DATA_VERIFICATION.md](DATA_VERIFICATION.md#153-verse-numbering-of-danish-czech-swedish-and-hungarian)).
- Needs: nothing. A speaker's review is an owner check.
- Touches: `config/verify/versify_overrides.json`, `scripts/versify_align.py`, `config/verify/structure.json`, the docs.
- Shared: `structure.json` (regenerate, don't hand-merge).
- Files: 0.
- Checks: `build.py --strict` passes; `scripts/versify_check.py` and the overlap test against the KJV show each fixed chapter; golden verses added for each override; the list of remaining differences shrinks and is written down.
- Rights: no new text. [B] A speaker of each language should read the changed chapters (owner check C9).

**QA-02 Brenton (English Septuagint) verse checks** (M, 5 h)
- Goal: Close the verse-by-verse checks of Psalms, Jeremiah, Daniel, Esther and Ezra-Nehemiah, and the unresolved places: Exodus 36 to 39, the Sirach prologue, and Leviticus 8, Numbers 1 and Joshua 24 ([DATA_VERIFICATION.md](DATA_VERIFICATION.md#151-brenton-septuagint-contentbiblebrenton)).
- Needs: nothing.
- Touches: `scripts/import_brenton.py`, `scripts/verify/brenton.py`, `config/verify/brenton.json`, `content/bible/brenton`.
- Shared: `checks.py` (only if a check is new).
- Files: 0.
- Checks: `scripts/verify/brenton.py` clean; the overlap score table for every listed chapter; raw verses all placed.

**LANG-01 French: Louis Segond 1910, Crampon 1923, Martin 1744, Synodale 1921 (NT)** (M, 6 h) [N]
- Goal: Add the first missing major language. LSG from eBible `fraLSG` (USFX), the other three from scrollmapper JSON ([BIBLES.md](BIBLES.md#first-missing-major-languages)).
- Needs: the `fraLSG_usfx.zip` file if eBible is unreachable (O2). This task is the only registry editor in Wave 1, so it writes to `config/sources.json` directly.
- Touches: `config/sources.json`, `sources/`, `content/bible/*`, `config/verify/golden.json`, `structure.json`, `docs/BIBLES.md` (own rows).
- Shared: registry (append), `structure.json` (regenerate).
- Files: about 12.
- Checks: `raw.py` clean for each; verse and book counts equal BIBLES.md (66 books 31,170 v; 73 books 35,486 v with 124 empty; 66 books 31,166 v; 28 books 10,418 v); LSG Joel 3 and 4, Numbers 17:14 onward and Malachi 3 are present (the BibleNLP corpus file loses them, so compare with the USFX); Crampon's Joel and Malachi numbering and deuterocanon mapped; Martin Psalm 3 has 9 verses; bracket markup kept as printed; a French verse-numbering overlap test against the KJV.
- Rights: LSG is public domain (eBible notice). Crampon and Martin are public domain (CrossWire `.conf`). Don't use CrossWire's Segond with Strong's (permission only) or néo-Crampon.

### Wave 1 independent items

**LOOK-01 LSJ lexicon and Greek lemma data** (L, 6 h) [N]
- Goal: Add the Liddell-Scott-Jones lexicon (Perseus) to Word Study (Greek) and a Greek form-to-lemma table, so words in Josephus and the Apostolic Fathers can be looked up ([WORD_LOOKUP.md](WORD_LOOKUP.md#phases), phase 2).
- Needs: the license of the Perseus repository read at the source. The measured gap: only 73% of running words and 19% of distinct words found in Josephus and the Fathers with New Testament forms.
- Touches: a new `scripts/lsj.py`, `config/dictionaries.json` (own entry), `content/lexicon/lsj`, `scripts/wiktionary.py` (Ancient Greek lemma lines, if the Perseus morphology isn't usable), tests.
- Shared: `build.py` only if `text_forms` needs Greek forms (additive), `library.js` none (the Word Study group is automatic).
- Files: about 60.
- Checks: coverage re-measured on the Josephus and Apostolic Fathers files, with before and after numbers; entry counts equal the source; accents and sigma forms fold correctly.
- Rights: CC BY-SA 4.0 if that is what the repository says; set `share_alike`.

### Wave 2: platform, first language set, study notes, CCEL core

**HOST-01 Base address per content item (C1)** (M, 4 h)
- Goal: Add an optional base address per item to the manifest and make `dataUrl()` use it, without moving any content ([HOSTING_GROWTH.md](HOSTING_GROWTH.md#recommendation), point 2).
- Needs: INFRA-01 merged (it edits `build.py` earlier). Same agent as HOST-02.
- Touches: `scripts/build.py` (manifest writer), `site/js/core/data.js`, `site/js/core/bundles.js`, `site/sw.js`, `docs/HOSTING_DESIGN.md`, tests.
- Shared: owns `build.py` and `data.js` this wave.
- Files: 0.
- Checks: a build with no base addresses is byte for byte the same; a fixture item with a base address loads in a Node test and in the service worker cache logic; CORS note recorded.

**HOST-02 Incremental builds per content item (C3)** (L, 8 h)
- Goal: Rebuild an item only when its raw files or its converter change. Builds get slower with every Bible added, and builds are serialized.
- Needs: HOST-01 (same agent, same files).
- Touches: `scripts/build.py`, a hash cache outside `site/data/`, `scripts/asset_report.py` tests, `tests/test_incremental.py`.
- Shared: owns `build.py` this wave.
- Files: 0.
- Checks: a full and an incremental build give identical output (`diff -r`) after touching one item, one converter and nothing; `--strict` still runs every check; the cache is ignored by git and by `stage.py`.

**LIB-01 Library language groups and names** (S, 3 h)
- Goal: Keep the Library readable with 50 to 300 Bibles: collapsed language groups with counts, a language jump or filter, names for languages `Intl.DisplayNames` lacks, and right-to-left flags for new scripts (Kurdish, Syriac, Urdu, Persian). The Word Study and Topical Study sections stay by language.
- Needs: LANG-01 merged (a second language to test). Re-run after each Bible wave.
- Touches: `site/js/ui/library.js`, `site/js/core/lang.js`, `site/js/ui/versions.js`, `tests/library.test.mjs`.
- Shared: owns `library.js` this wave; other tasks add one line (for example CCEL-09's `nave`) after it merges.
- Files: 0. [B] Check on a phone (owner check C2).
- Checks: Node test of grouping with 300 fake items; English first, then A to Z by the language's English name; `OPEN_LANGS` keeps `en` open.

**LANG-02 Greek Septuagint: Brenton's Greek text 1851 (`grcbrent`)** (M, 6 h) [N]
- Goal: Add the Greek OT and Apocrypha from eBible, replacing the rejected First1KGreek/Swete copy ([DATA_VERIFICATION.md](DATA_VERIFICATION.md#16-greek-septuagint-from-first1kgreek-not-imported-2026-12-16)). Number it with the `lxx` table so Psalms and Jeremiah line up.
- Needs: IMP-02, INFRA-02, the file (O2).
- Touches: `config/sources.d/LANG-02.json`, `content/original/*` (type `original`, lang `grc`), a new `scripts/verify/lxx_greek.py`, `config/verify/golden.json`.
- Shared: `checks.py` (one call in `source_audits`), `structure.json` (regenerate).
- Files: about 6.
- Checks: Ecclesiastes present; Exodus 20:13 reads `οὐ μοιχεύσεις`; Neh, Dan, Esth present; counts equal the publisher (36 + 16 books, 22,561 OT verses); no verse has Latin letters or digits inside Greek words; Psalm and Jeremiah numbering against Brenton English; verse-level overlap against the English Brenton for every chapter.
- Rights: public domain per eBible's notice; read the notice, and record the edition.

**LANG-03 Arabic: Smith and Van Dyck 1865, Ketab El Hayat** (M, 4 h) [N]
- Goal: Add `arb-vd` and `arbnav` from eBible with right-to-left display and a normalised search key.
- Needs: IMP-02, INFRA-02, DUP-01 (to compare `arbnav` with open.bible's New Arabic Version, which may be the same text), files (O2).
- Touches: `config/sources.d/LANG-03.json`, `content/bible/*`, `site/js/core/fold.js` if the Arabic marks need folding.
- Shared: `fold.js` only if needed.
- Files: about 6.
- Checks: counts 31,104 v and 31,103 v; text isn't in NFC order, so check search finds "الله" typed in either form; direction is right to left in the Bible viewer; verse overlap with the KJV by chapter.
- Rights: do not use CrossWire's `AraSVD` (non-commercial). `arbnav` is CC BY-SA 4.0 with Biblica's trademark line; set `share_alike`.

**LANG-04 Chinese: Union Version Wenli (`ChiUnL`)** (S, 3 h)
- Goal: Add the Literary Chinese Union Version from scrollmapper. Decide whether the Mandarin Free Easy-to-read Bible NT (method unstated) is added or skipped, and record why.
- Needs: INFRA-02.
- Touches: `config/sources.d/LANG-04.json`, `content/bible/*`.
- Shared: `structure.json`.
- Files: about 3.
- Checks: 66 books, 31,095 verses; the old punctuation (`、` only) is kept; sample verses against Chinese Wikisource.
- Rights: public domain (CrossWire `chiunl.conf`). Don't add `ChiUn`, `ChiUns` or the Studium Biblicum.

**LANG-05 Modern Greek (Vamvas 1850) and fuller Swahili (ULB 2019)** (S, 4 h) [N]
- Goal: Add `GreVamvas` (scrollmapper) and `swhulb` (eBible), which covers the Old Testament and Philippians that the loaded Swahili lacks.
- Needs: INFRA-02, DUP-01 (compare `swhulb` with the loaded Swahili).
- Touches: `config/sources.d/LANG-05.json`, `content/bible/*`.
- Shared: `structure.json`.
- Files: about 6.
- Checks: 66 books, 31,102 v and 31,101 v; the loaded Swahili's overlap figure recorded in `note`; polytonic and monotonic Greek folds.
- Rights: Vamvas public domain; ULB CC BY-SA 4.0 (`share_alike`).

**LANG-06 Indian Revised Version set** (M, 6 h) [N]
- Goal: Add the IRV in Hindi, Bengali, Urdu (Devanagari), Marathi, Punjabi, Tamil, Telugu, Gujarati and Kannada from eBible, once, so open.bible waves skip them.
- Needs: INFRA-02, DUP-01, IMP-02, files (O2). Read each eBible copyright page first; Bengali's isn't in the mirror ([BIBLES.md](BIBLES.md), note 5).
- Touches: `config/sources.d/LANG-06.json`, `content/bible/*`.
- Shared: `structure.json`.
- Files: about 30.
- Checks: 66 books, about 31,100 verses each; the 2019 and undated open.bible files compared in OB-05, keep both only if verse text differs; Indic scripts normalise in search.
- Rights: CC BY-SA 4.0 (`share_alike`), credit to the Bridge Connectivity Solutions and eBible as the page says.

**LANG-07 Geneva 1599 and Wycliffe (Middle English)** (S, 3 h)
- Goal: Add `Geneva1599` and `Wycliffe` from scrollmapper under "Older translations".
- Needs: INFRA-02, DUP-01 (Geneva against the loaded old English texts).
- Touches: `config/sources.d/LANG-07.json`, `content/translation/*`.
- Shared: `structure.json`.
- Files: about 6.
- Checks: 31,064 v (40 empty) and 36,227 v; Wycliffe's 76 books mapped; spelling kept as printed.
- Rights: Geneva public domain; Wycliffe CC BY-SA 4.0 (`share_alike`).

**LANG-08 European and Asian public-domain set** (L, 8 h) [N]
- Goal: Add Italian Diodati (`ita1885`), Swedish Karl XII 1873, Norwegian Nynorsk 1921 (human translation, beside the machine ones), Finnish 1776, Serbian 1865, Church Slavonic 1757, Persian OPV (credit fixed) and Burmese Judson.
- Needs: INFRA-02, IMP-02, DUP-01 (Diodati against the loaded Italian), files (O2).
- Touches: `config/sources.d/LANG-08.json`, `content/bible/*`.
- Shared: `structure.json`.
- Files: about 24.
- Checks: counts per BIBLES.md; Church Slavonic uses the `lxx` psalm numbers; Persian's credit read from a better source than "Wycliffe Bible Translators"; the 1776 Finnish text isn't the turned-off 1933/38 text.
- Rights: all public domain; read each eBible notice or `.conf`. Mark any machine-made text `machine_translation`.

**LANG-09 Syriac Peshitta NT (BFBS 1905)** (S, 2 h)
- Goal: Add `Peshitta` with right-to-left Syriac display, after the license is settled.
- Needs: INFRA-02. [D] The content review lists the Peshitta under non-commercial licenses; BIBLES.md lists it public domain. Read the CrossWire `.conf` and the BFBS 1905 status before importing (O9).
- Touches: `config/sources.d/LANG-09.json`, `content/translation/*`.
- Shared: `lang.js` (`syr` is already right to left).
- Files: about 3.
- Checks: 7,956 verses; Syriac renders right to left; sample against the CrossWire module.

**LANG-10 German: Schlachter 1951** (S, 2 h) [D]
- Goal: Add `deu1951` if the publisher confirms CC BY 4.0.
- Needs: O7, INFRA-02.
- Files: about 3. Checks: 66 books, 31,102 v.
- Rights: not importable until O7.

**LANG-11 eBible long tail** (L, 8 h, later) [N]
- Goal: Malayalam, Nepali, Yoruba, Igbo, Hausa, Chichewa, Shona, Luganda, Twi, Ewe, Cebuano, Ilocano, Haitian Creole, Esperanto, Albanian, Tongan, Hawaiian, Czech Kralice 1613, Spanish RV 1865, and German Elberfelder or Luther where the license clears. Skip any that open.bible wave 1 or 2 already adds.
- Needs: after OB-06 and OB-07, so duplicates are known (DUP-01).
- Files: about 3 per Bible. Rights: read each eBible page; reject the "Rejected or on hold" table in BIBLES.md.

**OB-01 Live open.bible catalogue, license and machine-translation checks** (M, 5 h) [N] [A]
- Goal: Refresh `open-bible-catalogue.tsv` from the live site (the 2026 list loads by script), read each wave-1 and wave-2 entry's "Provided by", license and description, and record any machine-translation or AI note. The entries to read first: Gods Boek, Plain Indonesian Translation Project, Free Easy-to-read Bible.
- Needs: access to open.bible, or the owner saves the listing and pages (O2). INFRA-01 for the field names.
- Touches: `docs/open-bible-catalogue.tsv`, `docs/OPEN_BIBLE.md`.
- Shared: none.
- Files: 0.
- Checks: counts agree with the page's filters (509 text, 319 audio); every "to add" entry has a text download, not only audio; each row has publisher, license and an AI note field.
- Rights: reject any machine or AI note; mixed labels go to OB-05.

**OB-02 Biblica Study Notes: the 751 notes** (L, 10 h)
- Goal: Add an Aquifer importer beside `scripts/studynotes.py` for Biblica Study Notes (English), pinned to the commit and the `English-json.zip` hash in [SOURCES.md](SOURCES.md#openbible). Map the notes' BSB verse ranges to the site's English verse numbers, and keep the wording unchanged.
- Needs: nothing (the files are on GitHub). INFRA-01 helps but isn't required.
- Touches: `scripts/studynotes.py` (new reader), `config/notes.json` (own entry), `content/notes/biblica`, `scripts/verify/notes.py` (own check), `tests/test_studynotes.py`.
- Shared: `library.js` none (type `notes` is a group); `checks.py` none (notes verify runs already).
- Files: about 40.
- Checks: 751 notes in, 751 out, text compared with the zip; every verse range exists in KJV numbering; a mapping table for notes that cite BSB-only verses (listed, not dropped); the HTML converts to the site's markup without losing links.
- Rights: CC BY-SA 4.0, (c) 2023 Biblica, Inc.; `share_alike`; link to open.bible and Biblica. Do not import the 10 other-language sets (method unknown).

**OB-03 Biblica Book Introductions (66) and Key Terms (551)** (M, 6 h)
- Goal: Add the 66 introductions to the book viewer and the 551 Key Terms ("Biblica Bible Dictionary") to Word Study as an English dictionary, linking the notes' `resource-ref` tags to the terms.
- Needs: OB-02.
- Touches: `scripts/studynotes.py`, `config/notes.json`, `config/dictionaries.json`, `content/lexicon/biblica-terms`.
- Shared: none beyond OB-02's files.
- Files: about 30.
- Checks: 66 and 551 entries match the zips; every `resource-ref` in OB-02's notes resolves or is listed.
- Rights: as OB-02.

**CCEL-01 Shared CCEL tooling** (L, 8 h) [N]
- Goal: Write `scripts/ccel.py`: a fetcher (one request per 10 seconds, pinned by SHA-256, a generic user agent), a ThML parser (headings, notes, `scripRef` with `osisRef`), a per-work config in `config/ccel/<work>.json` (work id, work URL, file URL, SHA-256, the file's rights text, date fetched), the credit string, and a CCEL section in `sources.py notices`.
- Needs: INFRA-01 (credit link helper) and INFRA-02 (fragment pattern). CCEL-00 before the first real import, not before the code.
- Touches: `scripts/ccel.py`, `config/ccel/`, `scripts/sources.py` (notices, additive), `scripts/verify/ccel.py`, `tests/test_ccel.py`.
- Shared: `sources.py` notices (additive), `checks.py` (one call).
- Files: 0.
- Checks: fixtures from a trimmed ThML file; the fetcher refuses faster than 10 seconds and refuses an HTML page at an `.xml` address (the body must start with `<ThML`); the parser reproduces every `scripRef` and footnote count of a whole downloaded work (Easton).
- Rights: drops CCEL descriptions, cover art, acknowledgements. Tier is read from `DC.Rights`; an empty field is tier B and refuses to import without a flag that names CCEL-00's confirmation.

**QA-03 Greek New Testament editions** (M, 6 h) [N]
- Goal: Add Tischendorf 8th (`morphgnt/tischendorf`) and the Statistical Restoration text (CC BY 4.0, `SR.tsv`), beside the Textus Receptus already built, for the compare view.
- Needs: INFRA-02. Read the Tischendorf morphology data's license first; eBible says the text is public domain, the repository's data license wasn't read.
- Touches: `config/sources.d/QA-03.json`, `scripts/import_*.py` (new), `content/original/*`, `scripts/verify/`.
- Shared: `checks.py` (one call), `structure.json`.
- Files: about 12.
- Checks: verse and word counts equal the sources; the edition is named as the repository states it, not guessed (the TR file's Stephanus-or-Scrivener label is the repository's inference); compared word for word against the raw file.
- Rights: PD or CC BY 4.0 only.

### Wave 3: language lookup, open.bible wave 1, CCEL tier A

**LOOK-02 Greek in background texts, "Show the Greek"** (M, 6 h) [B]
- Goal: Set the `lang` attribute in the background, reader and commentary viewers so press-and-hold finds Greek lemmas and LSJ entries; add "Show the Greek" side by side per section for Josephus and the Fathers. Don't guess word links between English and Greek.
- Needs: LOOK-01, INFRA-01 merged (same viewers), LIB-01 not required.
- Touches: `site/js/viewers/background.js`, `reader.js`, `commentary.js`, `site/js/core/wordlookup.js`, `site/js/ui/holdlookup.js`, `tests/wordlookup.test.mjs`.
- Shared: viewers (owned this wave).
- Files: 0. Checks: Node tests for language detection per viewer; coverage figures re-measured; keyboard route (Alt+L) works. Owner check C5.

**LOOK-03 French word lookup** (M, 4 h) [N]
- Goal: French definitions and forms from Wiktionary, plus Littré (XMLittré) if its license is read and allows it ([WORD_LOOKUP.md](WORD_LOOKUP.md#sources-to-check)). Measure coverage in one chapter of each French Bible.
- Needs: LANG-01, `scripts/wiktionary.py`, the full `sources/wiktionary/` folder.
- Touches: `config/wiktionary.json`, `scripts/wiktionary.py`, `content/lexicon/*` (French), `docs/WORD_LOOKUP.md` (own row).
- Shared: none.
- Files: about 40. Checks: coverage table row for French (target 80% or more, like Czech and Danish); `tests/test_wiktionary.py` extended. Rights: CC BY-SA, `share_alike`.

**LOOK-04 Lookup for the Wave 2 languages** (M, 6 h) [N]
- Goal: Arabic, Chinese, modern Greek, Hindi and the other IRV languages, Persian, Serbian, Finnish, Swedish (old), Church Slavonic where Wiktionary has entries; coverage per language in one chapter; say plainly where there is none.
- Needs: LANG-02 to LANG-09, LOOK-03's pattern.
- Touches: `config/wiktionary.json`, `scripts/wiktionary.py`, `docs/WORD_LOOKUP.md`.
- Files: about 3 per language. Checks: coverage table; `Intl.Segmenter` for Chinese; unknown languages say "no dictionary".

**OB-04 Verify the five loaded duplicates; Berean and label notes** (S, 3 h) [N]
- Goal: Compare `bsb`, `onbv`, `pddpt`, `vbl` and `tftp` with the open.bible files by verse text, record the equal-verse share in each `note`, and record the label mismatches (open.bible's BSB label CC BY-NC-ND against the site's public-domain label, the owner's decision of 2026-12-22; `pddpt` CC BY against CC BY-SA 4.0).
- Needs: IMP-01, DUP-01, OB-01 or O2.
- Touches: `config/sources.json` notes (own items), `docs/OPEN_BIBLE.md`.
- Shared: registry notes (edit only these five items' `note`).
- Files: 0. Checks: 98% or more equal for each, or the difference listed; stricter licence kept; BSB stays public domain.

**OB-05 Mixed-label and repeated entries** (M, 4 h) [N]
- Goal: For the 20 mixed-label entries (Biblia Livre Para Todos, Free Bible Version, Literal Standard Version, Dawro NT, Yalunka, Tay NT and others), read the copyright text inside each text file. Include the entry only if that file's own license is BY or BY-SA. Settle the IRV 2019 and undated files for LANG-06.
- Needs: IMP-01, OB-01.
- Touches: `docs/open-bible-catalogue.tsv`, `docs/OPEN_BIBLE.md`.
- Files: 0. Checks: every kept entry has the file's license text quoted in its `note`.

**OB-06 Wave 1: 46 Biblica Open Bibles in major languages (five batches)** (L, 5 × 6 h) [N]
- Goal: Import the wave-1 list in [OPEN_BIBLE.md](OPEN_BIBLE.md#import-plan) in batches of about 10, languages the site lacks first: 6A Chinese (2022, 2023), Arabic, Hebrew NT, Persian, Urdu; 6B Hindi, Bengali, Tamil, Telugu, Kannada, Malayalam, Marathi, Nepali (skip IRV already in LANG-06); 6C Spanish, Vietnamese, Hungarian, Czech, Polish, Finnish, Icelandic; 6D Slovak, Croatian, Serbian, Ukrainian, Estonian, Lithuanian, Norwegian NT; 6E Swahili (2), Hausa, Yoruba, Igbo, Cebuano, Hiligaynon and the rest.
- Needs: IMP-01, DUP-01, OB-01, OB-04, INFRA-01 and INFRA-02, files (O2). One agent per batch; each writes `config/sources.d/OB-06<letter>.json`.
- Touches: `config/sources.d/*`, `sources/open.bible/<id>/`, `content/bible/*`, `config/verify/golden.json`, `docs/OPEN_BIBLE.md` (own rows).
- Shared: `structure.json` (regenerate), `checks.py` none.
- Files: about 3 per Bible, 140 in all. Checks per entry: the six steps in [OPEN_BIBLE.md](OPEN_BIBLE.md#check-each-import) (page read, SHA-256 and artifact id, copyright text equals label, counts, duplicate figure, NFC); `raw.py` clean.
- Rights: CC BY-SA 4.0, Biblica trademark line, `via` and `via_url`, `share_alike`. Reject a machine or AI note.

**CCEL-02 Easton, Hitchcock, Schaff's Dictionary** (M, 6 h) [N]
- Goal: Add three English dictionaries to Word Study, each its own entry (type `lexicon`), from the ThML files.
- Needs: CCEL-00 (O1), CCEL-01. Check Schaff's date before importing.
- Touches: `config/ccel/*`, `content/lexicon/{easton,hitchcock,schaff}`, `scripts/dictionaries.py` (shared shard writer; additive).
- Shared: none beyond CCEL-01's.
- Files: about 33.
- Checks: entry counts equal the ThML; every `scripRef` kept; compare with CrossWire's Easton and Hitchcock as an error check; Smith and Torrey on the site are not replaced.
- Rights: tier A.

**CCEL-03 Jamieson-Fausset-Brown and Wesley** (L, 8 h) [N]
- Goal: Add two commentaries now unblocked. JFB has a `scripCom` anchor for each verse. Wesley has only chapter anchors, so cut verses by the numbers in the text.
- Needs: CCEL-00, CCEL-01.
- Touches: `config/ccel/*`, `scripts/commentary.py` (ThML reader hook, additive), `content/commentary/{jfb,wesley}`, `scripts/verify/commentaries.py` (own check).
- Shared: `docs/COMMENTARIES.md` (own rows).
- Files: about 40. Checks: 1,236 and 1,233 chapter divisions; JFB's 64,008 `scripRef` links resolve to KJV verses; Wesley's verse split compared with CrossWire's Wesley for 20 chapters; no verse text is lost.
- Rights: tier A.

**CCEL-04 Calvin Translation Society, 45 volumes** (L, 8 h) [N]
- Goal: Add all 45 volumes as one commentary entry beside the TCP entry; this fills Isaiah 49 to 66 and 30 other books.
- Needs: CCEL-01 (CCEL-03's commentary hook).
- Touches: `config/ccel/*`, `content/commentary/calvin-cts`.
- Files: about 95. Checks: volume and chapter counts; verse anchors; compare with the TCP entry on the books both cover. Rights: tier A.

**CCEL-05 Barnes' New Testament Notes and People's New Testament** (M, 6 h) [N]
- Goal: Add two NT commentaries. Barnes' 19 separate volumes are page pictures and stay out.
- Needs: CCEL-03.
- Files: about 31. Checks: as CCEL-03. Rights: tier A.

**CCEL-06 Creeds of Christendom, Heidelberg, Larger Catechism, Dort** (M, 6 h) [N]
- Goal: Add the creeds and catechisms as "Creeds and Reading" guides through the book reader.
- Needs: CCEL-01.
- Touches: `config/ccel/*`, `content/guide/*`, `scripts/books.py` (ThML to blocks, additive).
- Files: about 20. Checks: block counts; proof texts kept as links; the "sharp language" notice shows on chapter pages too (pastor review). Rights: tier A; confirm the edition of the sixth *Creeds of Christendom* (1931 reprint).

### Wave 4: large and second-wave imports

**CCEL-07 ANF, NPNF 1, NPNF 2 into Background (three tasks)** (L, 3 × 7 h) [N]
- Goal: Extend `scripts/import_background.py` to read ThML and import the 37 volumes as three Background entries; volumes are works, treatises are books. 07a ANF, 07b NPNF 1, 07c NPNF 2.
- Needs: CCEL-01 and a clean merge of any change to `import_background.py` (one agent owns that file per wave). ANF 10 is page pictures and is skipped.
- Files: about 190 in all. Checks: treatise boundaries; footnote counts; every `scripRef`; the 10-second delay means about 1 hour of fetching for each task.
- Rights: tier A.

**CCEL-08 Edersheim and the other study books** (M, 8 h) [N] [D]
- Goal: Add Edersheim, Helps to the Study of the Bible, Gray, Harnack, Berkhof, Burgon, Tischendorf and Deane as Books, after the owner confirms the editions (the edition of *Helps*, Berkhof and Robertson's *Word Pictures* were not checked against a library catalogue).
- Needs: CCEL-06, O1, and an owner list of editions (O1).
- Files: about 40. Checks: as CCEL-06. Rights: tier A; leave Robertson's *Word Pictures* out until the owner decides (1931 to 1933 volumes reach the US public domain in 2027 to 2029 unless unrenewed).

**OB-07 Wave 2: 40 Bibles (four batches)** (L, 4 × 5 h) [N]
- Goal: Import Dutch, the Orthodox Jewish Bible, Translation for Translators English, Central Kurdish, Oromo and the rest of wave 2 in four batches; repeats of loaded texts are skipped, and "same name, different edition" ones carry the year in the title.
- Needs: OB-06's pattern merged.
- Files: about 120. Checks and rights: as OB-06.

**OB-08 Biblica Open Bible Maps gallery** (M, 4 h) [D] [N]
- Goal: Add the 70 maps (10 OT, 6 NT, 54 book maps) as a gallery in the map pane, each linking to Biblica, with CC BY-SA credit. The 2026 capture of the maps page is "Page Not Found", so first confirm the files still exist and read the license document.
- Needs: O4, OB-01, INFRA-01. Large JPG or PDF files don't bundle; check the 25 MiB limit.
- Touches: `config/maps-gallery.json` (new), `content/map/biblica-gallery`, `site/js/viewers/maps.js`, `scripts/verify/`.
- Shared: `library.js` none (the map group exists).
- Files: about 70. Checks: SHA-256 per image; license text read; no map data is derived by us. Owner check C8.
- Rights: sourced images only; never redraw or retrace.

**QA-04 Tyndale introductions, themes and profiles** (M, 6 h) [A] [N]
- Goal: Import the Tyndale book introductions, themes and profiles from the official download, with nothing adapted.
- Needs: the official download from tyndaleopenresources.com in `sources/` (O2), and a comparison with the adapted copies on the site.
- Touches: `scripts/studynotes.py`, `config/notes.json`, `content/notes/tyndale-*`, `scripts/verify/notes.py`.
- Files: about 15. Checks: counts equal the download; license file read and kept. Rights: CC BY-SA 4.0.

**QA-05 Published sources for story indexes and measures** (M, 4 h)
- Goal: Find a published public-domain table for "money, measures, time and feasts" and an index of well-known stories and passages, and import it if clean text exists ([BOOKS.md](BOOKS.md#gaps)). Candidates to read: Angus's *Bible Hand-book*, Freeman's *Manners and Customs*, Edersheim's *The Temple*. If none is clean, record that and stop; don't write a table.
- Needs: none. OCR-only scans don't qualify.
- Touches: `config/books.json`, `sources/books/`, `docs/BOOKS.md`. Files: about 5. Checks: `python3 scripts/verify/books.py`. Rights: public domain; one-line warning where old.

**QA-06 Remaining commentaries** (L, 10 h each, later)
- Goal: Matthew Poole (TCP, CC0, whole Bible, about 1,200 unbundled files), Geneva 1560 notes (CC0), Luther on Genesis 1-9 and on Peter and Jude (Gutenberg), Ramban (Sefaria, CC-BY). Ryle has no proofread copy; don't use OCR.
- Needs: CCEL-03's pattern, bundling in place. One agent per work.
- Files: about 25 each. Checks: `scripts/verify/commentaries.py`; verse links resolve. Rights: as COMMENTARIES.md.

**QA-07 Aramaic labels and word tagging** (M, 5 h)
- Goal: Check the labelled Aramaic passages and add word-level Aramaic tags where the Hebrew source marks them.
- Touches: `scripts/convert.py` (`morphhb_to_tagged`), `content/original/*`, `site/js/viewers/parsing.js`. Shared: `convert.py` (own function).
- Files: 0. Checks: Ezra 4:8-6:18, 7:12-26, Dan 2:4-7:28, Jer 10:11, Gen 31:47 flagged; counts equal the source.

**QA-08 Data verification: remaining list** (L, 8 h)
- Goal: Close the "Remaining" list in [DATA_VERIFICATION.md](DATA_VERIFICATION.md#remaining): the token join that leaves a space before a dash (1,411 places), single-letter headwords dropped by `forms()`, raw-file hashes for the legacy texts (task 9), the change ledger, and verifier coverage of Matthew Henry, cross references and word dictionaries.
- Needs: HOST-02 merged. Owns `build.py`, `checks.py` and `site/js/core/data.js` in its wave.
- Files: 0. Checks: one injected-fault test per check; unchanged output otherwise. [D] F7 (psalm superscriptions) and F11 (omitted verses) need O-decisions first; leave them out otherwise.

**QA-09 Highlights notice after renumbering** (S, 1 h) [B]
- Goal: Tell users that highlights or notes on renumbered verses may now sit on a different verse.
- Touches: `site/js/ui/notice.js`, `tests/`. Files: 0. Owner check C4.

**LOOK-05 Lookup for open.bible languages** (M, 6 h)
- Goal: As LOOK-04, for languages added in OB-06 and OB-07.
- Needs: those waves. Files: about 3 per language.

### Wave 5: gated work

**CCEL-09 Nave's Topical Bible** (M, 6 h) [N] [D]
- Goal: Add Nave to Topical Study with the verse references per topic (add `nave` to the `TOPICAL` set in `library.js`).
- Needs: O1 for tier B, CCEL-01 and LIB-01. Nave's coded references have 13 of 77,934 out of KJV range; list them.
- Files: about 10. Rights: tier B.

**CCEL-10 Catena Aurea** (S, 4 h) [N] [D]
- Goal: Matthew and Mark from CCEL; Luke and John from `lemtom/catena` (CC0, partly derived from CCEL; the owner's approval removes the doubt).
- Needs: O1. Files: about 7. Rights: tier B for CCEL's two; CC0 for the others.

**CCEL-11 Expositor's Bible, MacLaren, minor commentaries** (L, 12 h, optional) [N] [D]
- Goal: One Commentary entry per series after sampling one volume for verse anchors; otherwise Books.
- Needs: O1 (35 volumes have empty rights). Files: about 100.

**CCEL-12 Update the pages that say CCEL is not used** (S, 1 h)
- Goal: Edit BOOKS.md, COMMENTARIES.md, TOPICAL.md, CONTENT_PLAN.md and TODO.md after the imports.
- Needs: CCEL-02 to CCEL-11 that ran.

**OB-09 Wave 3 tooling** (M, 6 h) [D]
- Goal: A config-driven batch importer for the 245 minority-language texts, with ISO names, `lang` codes, a license check per entry and an AI-description check.
- Needs: O4, OB-06 and OB-07 done.

**OB-10 Wave 3: 245 minority-language Bibles (five batches)** (L, 5 × 8 h) [D] [N]
- Goal: Import in batches of about 50, one agent each.
- Needs: OB-09. Files: about 740 in all. Checks and rights: as OB-06; `OPEN_LANGS` and `lang.js` names for each new language (LIB-01).

**STEP-01 STEPBible lexicons and names** (L, 10 h) [D] [N]
- Goal: Import the brief lexicons and names (CC BY 4.0) after the owner's approval. Leave out the AI-derived descriptions.
- Needs: O9. Files: about 150. Rights: CC BY 4.0, credit Tyndale House.

**ROUTE-01 UBS Bible routes** (M, 6 h) [D]
- Goal: Add UBS's 178 routes (CC BY-SA 4.0) only if the owner accepts one scholar's reconstructions without verse references. Don't link them to passages ourselves.
- Needs: O9. Files: 1 to 180.

**ARCH-01 Archaeology entries** (L) [D]
- Goal: Cited entries with disputed views, from published sources.
- Needs: O8. Not estimated until the owner answers.

**MS-01 Leningrad Codex images, more holders, Apocrypha** (M, 5 h) [D] [A]
- Goal: If the owner decides (West Semitic Research asks for written permission; Commons says public domain), map Leningrad pages to passages by link. Re-try the unreachable holders (Yale, Harvard, Princeton, papyri.info and others) and add the Apocrypha. P52 needs the holder's download in a browser.
- Needs: O9. Touches `scripts/manuscripts.py`, `config/manuscripts.json`. Files: about 20. Rights: holders' terms read per item; CC BY-NC items come out if the project becomes commercial.

**HOST-03 Remove large raw files from git (A6)** (M, 3 h) [D]
- Goal: `git rm` the large raw files (not history), keep them in Filebase and the lock file, and update `.gitignore`, the docs and the check workflow.
- Needs: O6, O3 (lock current), HOST-04.
- Touches: `.gitignore`, `.github/workflows/*`, `docs/HOSTING_DESIGN.md`. Checks: `stage.py check` clean; a pull into an empty folder and a build equal today's.

**HOST-04 Check workflow, prod and the live sites (A5, B5)** (S, 1 h of agent work) [A] [B]
- Goal: Owner runs the staged-files check on GitHub (A5), fixes the prod Worker token and does the first prod deploy, and live-checks both sites (O11). The agent then reads the run logs the owner pastes.
- Needs: O11.

**HOST-05 Custom domain** (S, 2 h) [D]
- Goal: After O5, set the `SITE_URL` variable, add the address to the docs, and add a notice about per-address storage (notes and highlights don't move). Add an export or migration reminder.
- Needs: O5, ideally before any public prod launch.

**HOST-06 Remove the interim Filebase data upload and Pages publishing (B5)** (S, 3 h) [A]
- Goal: After the live check, delete the data upload and `gh-pages` publishing code (`scripts/pages_publish.py`, `scripts/s3_sync.py` if unused) and their tests; the owner unpublishes Pages.
- Needs: HOST-04.

**HOST-07 Images and large single files beyond the limit** (S, 2 h, later)
- Goal: Test whether Workers static assets serve HTTP range requests (PMTiles, large images); decide a second Worker for a `media` class only when a trigger in [HOSTING_GROWTH.md](HOSTING_GROWTH.md#revisit-this-decision) fires.

**API-01 to API-03 Remote Biblica Bibles through API.Bible and YouVersion** (L, 25 to 33 h in all) [D] [A]
- Goal: Spike CORS and response shapes with the owner's keys (API-01, 1 to 2 h); build `remote.js` adapters, the manifest type and the copyright display (API-02); FUMS, CSP and per-text search (API-03). Nothing from the API is stored in git, the build or browser storage beyond what the terms allow.
- Needs: O12; the providers' written answers on browser keys, caching, side-by-side, export and a custom domain ([BIBLE_APIS.md](BIBLE_APIS.md#7-what-needs-a-decision-or-written-permission)).

### Later (parked, unchanged)

- **LATER-01 Pastoral care content:** visit and service sheets, prayers, more topics, a new-believer course. Only from published sources.
- **LATER-02 Crisis phrases in topic search:** deferred by the owner on 2026-12-16. Left as is. The pastor review calls the missing matches a safety defect; the owner has decided.
- **LATER-03 Optional ideas, each only from sourced data:** who's who and family trees from Theographic, M'Cheyne and other reading plans typed from a published list, Lewis and Short Latin, the arc and Sankey views of incoming cross references (owner decides), an opt-in online map. None is started.

### Owner checks (real browser)

None of these can be done by an agent. Each is one line in a hand-over.

| # | Check | Covers |
|---|---|---|
| C1 | Open the stage site on a desktop and a phone: Library, Word Study, continuous scroll (up and down), the Places base map | TODO step 1 |
| C2 | Library language groups with many languages; touch targets | LIB-01 |
| C3 | Press and hold a word in Bible texts and in other viewers; the keyboard route Alt+L; focus outlines | Word lookup phase 1, LOOK-02 |
| C4 | "Psalm 23" in Douay-Rheims and the Vulgate, Ezekiel in Hebrew, Joel 2:28 side by side; the renumbering notice | TODO step 3, QA-09 |
| C5 | Commentary: Genesis 1, Psalm 119, John 3:16 in Matthew Henry; commentary search; clickable references | TODO step 4 |
| C6 | Bundling: first load, repeat load, offline after "Make available offline"; no missing file | hosting C2 |
| C7 | Every new viewer: sermons, background, manuscripts, books, study notes, map pane, print and handout | TODO "where things stand" |
| C8 | The maps gallery and the credit and link on each new source (Biblica, CCEL) | OB-08, INFRA-01 |
| C9 | A speaker reads the changed chapters of Czech, Hungarian, Swedish and Danish; people review topic lists, variant notes and sermon text | QA-01 |
| C10 | Click once the manuscript holder links that did not answer from the build machine (Israel Museum, Sinaiticus, Geniza) | MANUSCRIPTS.md |
| C11 | Offline use of a whole version; the service worker after a deploy | hosting |

## Waves

Tasks in one wave edit no common line except the additive shared files. Within a wave, start tasks in the order listed; run at most four at once.

| Wave | Tasks | Edits exclusively |
|---|---|---|
| 0 (owner, all along) | O1 to O12 | |
| 1 | INFRA-01, INFRA-02, DUP-01, IMP-01 and IMP-02 (one agent), LANG-01, LOOK-01, QA-01, QA-02 | INFRA-01: credit viewers and `build.py` `check_rights`; IMP: `convert.py`; LANG-01: `config/sources.json` |
| 2 | HOST-01 then HOST-02 (one agent), LIB-01, LANG-02 to LANG-09, OB-01, OB-02 then OB-03, CCEL-01, QA-03 | HOST: `build.py`, `data.js`; LIB-01: `library.js`; LANG and QA-03: own registry fragment |
| 3 | LOOK-02 to LOOK-04, OB-04, OB-05, OB-06 (A to E), CCEL-02 to CCEL-06 | LOOK-02: background, reader and commentary viewers; CCEL-03: `commentary.py` hook |
| 4 | CCEL-07 (a to c), CCEL-08, OB-07 (A to D), OB-08, QA-04 to QA-07, QA-08, QA-09, LOOK-05, LANG-10, LANG-11 | QA-08: `build.py`, `checks.py`, `data.js`; CCEL-07: `import_background.py` |
| 5 | CCEL-09 to CCEL-12, OB-09, OB-10, STEP-01, ROUTE-01, ARCH-01, MS-01, HOST-03 to HOST-07, API-01 to API-03 | each gate is an owner decision |
| Later | LATER-01 to LATER-03 | |

Why this order:

- **Wave 1** builds the tools every import needs (credit fields, registry fragments, the duplicate checker, USX and USFM) and ships French, the owner's first language. The independent checks (QA-01, QA-02, LOOK-01) touch no shared registry.
- **Wave 2** needs INFRA-01 and INFRA-02 merged. HOST-01 and HOST-02 take `build.py` alone, so no import task edits it. Language tasks write their own fragments and never edit one another.
- **Wave 3** needs the Wave 2 tooling: the CCEL tool, the USX reader, duplicate figures. Wave 3 viewer work (LOOK-02) comes after INFRA-01's viewer edits.
- **Wave 4** is the long tail and the exclusive `build.py` and `import_background.py` jobs.
- **Wave 5** waits on the owner.

### Between waves (the integrator's checklist)

Do this after every wave, once, on a branch that takes each task branch in turn.

1. Merge task branches one at a time. Merge first the ones that edit shared code (INFRA-01, HOST, LIB-01), then fragments and content.
2. Resolve conflicts in shared files by keeping both sides' added lines. Never hand-merge generated files: `NOTICE.md` (`python3 scripts/sources.py notices`), `config/verify/structure.json` (`python3 scripts/build.py --update-structure`, then review the diff), `config/stage.lock.json` (O3).
3. One full strict build under `flock`, with `--pack --bundle`, then `python3 scripts/asset_report.py`. The file count must stay inside the budget below; restore `site/data/manifest.json`.
4. Run `python3 -m unittest discover -s tests -p 'test_*.py'`, every `tests/*.test.mjs`, and every `scripts/verify/*.py` that `checks.source_audits` doesn't run.
5. Owner: `stage.py lock`, `stage.py push`, `scripts/release.sh stage`, then the owner checks for the wave (C1 to C11).
6. Tick this page and TODO.md; update the docs the tasks named; delete merged worktrees.

## Machine limits

The machine has 6 GiB of memory and 4 cores. A build peaks at about 1 GB, and builds are serialized with `flock`. An importer for a large work (ANF, Wiktionary) can use as much again. Each worktree holds about 1.3 GB of tracked raw files, plus scratch output.

**Run at most four agents at once**, one per core. Run three when two of them are heavy (CCEL-07, LOOK-03, LOOK-04, HOST-02). Never run two `stage.py pull` jobs or two CCEL fetchers together: CCEL's crawl delay applies to all of them, so give it one fetching agent at a time. Agents that wait on the build lock use no memory, so a fifth light agent (documents only) is safe.

## File budget

The built, bundled site has about 1,617 of 20,000 files. Estimated additions if everything ungated is done:

| Group | Files |
|---|---|
| French, Septuagint, Arabic, Chinese, Greek, Swahili, IRV, Geneva, Wycliffe, Peshitta, European set (LANG-01 to LANG-09) | about 100 |
| Greek editions (QA-03), LSJ (LOOK-01), Biblica notes and terms (OB-02, OB-03), Tyndale (QA-04) | about 160 |
| open.bible waves 1 and 2 | about 260 |
| CCEL core (tier A) | about 465 |
| Lookup dictionaries for new languages | about 150 |
| Gated: wave 3 Bibles about 740, maps 70, Nave, Catena, optional CCEL about 120, STEP about 150 | about 1,100 |
| Total without the gated group | about 1,135; the site reaches about 2,750 (14%) |
| Total with the gated group | about 2,235; the site reaches about 3,850 (19%) |

Bundling and incremental builds (HOST-02) keep these figures. If a wave's `asset_report.py` shows more than 6,000 files, stop and review before the next wave; per-Bible bundling should hold at about 3 files each.

## Counts

- Task ids: 65 (plus 3 parked ideas). Batched ids expand to 83 dispatchable agent jobs: CCEL-07 is 3, OB-06 is 5, OB-07 is 4, OB-10 is 5, API-01 to API-03 is 3, and the 3 parked items.
- Waves: 5, plus the parked list; Wave 0 is the owner's.
- First wave: INFRA-01, INFRA-02, DUP-01, IMP-01 with IMP-02, LANG-01 (French), LOOK-01 (LSJ), QA-01 (numbering), QA-02 (Brenton checks).
