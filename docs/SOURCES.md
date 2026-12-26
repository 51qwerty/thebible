# Third-party Bible texts: where they come from and how they get in

The site carries 45 Bible texts from five public GitHub repositories. The files used are kept in this repository under `sources/`, so converting and building do not depend on those repositories staying online or unchanged:

1. `config/sources.json` (the **registry**) names each repository, the exact **commit** it is pinned to, and for every text its file, format, license, credit line and notes.
2. `python3 scripts/sources.py fetch` downloads only the files listed (plus each repository's README and license files), at those commits, and copies them into `sources/<repo>/` with a `COMMIT` file. Commit that folder.
3. `python3 scripts/sources.py sync` converts them into the site's own format under `content/<type>/<id>/`, downloading only what `sources/` is missing. Commit the results, including `text.generated.json`: the deploy builds from them.
4. `python3 scripts/build.py` shards everything into `site/data/`. The deploy workflow runs only this step.

Because the commit is pinned, a build today and a build next year produce the same text, and nothing changes until you decide to update (see [Updating](#updating)).

Every text shows its license and a link back to its source in the **Sources and Licenses** pane (library, bottom group) and in the "Sources and licenses" line under the verses. [NOTICE.md](../NOTICE.md) is the same information as a file, generated from the registry.

## The four repositories

| Repository | What we take | Pinned commit | License |
|---|---|---|---|
| [seven1m/open-bibles](https://github.com/seven1m/open-bibles) | 36 texts in USFX, Zefania and OSIS XML, in 20 languages | `3c3298f0e12b` (2026-11-27) | **No LICENSE file.** The README's table gives each text its own license; the registry repeats it per text |
| [FordhamRamFan/public-domain-bible-translations](https://github.com/FordhamRamFan/public-domain-bible-translations) | ASV, Darby, Luther 1912 as JSON | `5da94bf8efc7` (2026-09-04) | **No LICENSE file.** The README says all are public domain; it gives no provenance per text |
| [flogvit/free-bible](https://github.com/flogvit/free-bible) | Open Source English, Español, Norsk Bokmål, Norsk Nynorsk | `50e07365dfcb` (2026-12-01) | Code MIT; each translation CC BY 4.0 in its own `license.json` |
| [morphgnt/sblgnt](https://github.com/morphgnt/sblgnt) | The SBL Greek New Testament with parsing and lemmas | `aaed91e57c8e` (2024-01-21) | Text CC BY 4.0 from its publishers; MorphGNT's parsing CC BY-SA 3.0 (see the flag below) |

Open-bibles also contains texts you did not ask for. `nor-norwegian`, `por-blivre` (CC BY 3.0 BR) and `por-blt` (CC BY-SA 4.0) are in the registry with `"enabled": false`.

Everything else in each repository is ignored, so the downloads are small (a sparse, partial fetch of just the files named).

### The texts

Id is the folder name under `content/` and the tab label in the app. Sizes are what each adds to `site/data/`.

**English.** `kjv-ob` KJV (with Apocrypha), `asv-ob` ASV, `web-ob` WEB, `webbe` WEB British Edition (Strong's tags), `bsb` Berean Standard Bible (Strong's tags), `bbe` Bible in Basic English, `darby-ob` Darby, `dra` Douay-Rheims 1899 (Strong's tags), `oeb-us` and `oeb-cw` Open English Bible, `osen` Open Source English (machine translation, CC BY 4.0), plus `asv-fr` and `darby-fr` from the Fordham repository. All public domain except `osen`.

**Original languages.** `sblgnt` (Greek NT with morphology), `hlc` Hebrew Leningrad Codex (plain text), `clementine` Latin Vulgate.

**Other languages.** Cherokee `cherokee`; Czech `bkr`; Danish `danish` (OT 1931, NT 1907; see the rights note in [Bibles](BIBLES.md)), `danish1871` (OT 1871, NT 1907; from scrollmapper); Dutch `statenvertaling`; German `luther1912`, `luther1912-fr`; Hungarian `karoli`; Italian `riveduta`; Japanese `bungo`; Korean `krv`; Polish `gdanska`; Portuguese `arc1911`, `bdl`, `bpm`, `onbv`, `tftp`; Russian `synodal`; Spanish `bes`, `pddpt`, `rv1909`, `vbl`, `oses`; Swahili `swahili`, `swhulb`; Greek (modern) `vamvas`; Indian Revised Version `irv-hi`, `irv-bn`, `irv-ur`, `irv-mr`, `irv-pa`, `irv-ta`, `irv-te`, `irv-gu`, `irv-kn`; Swedish `swedish`; Tagalog `tagalog`; Vietnamese `cadman`; Norwegian `osnb`, `osnn`.

Run `python3 scripts/sources.py status` for the full list with license, state and pinned commit.

### Turned off for unclear rights

`rccv` (Romanian), `cuv` and `cuv-simp` (Chinese), `finnish` and `kougo` (Japanese) are in the registry with `"enabled": false` and a `disabled_reason`. Their files were removed on 2026-12-14. Do not enable one without confirmation from its publisher. Earlier commits still contain the converted texts.

### Names that already exist

Your original project already has `kjv`, `asv`, `web` and `darby`. The new ones are named `kjv-ob`, `asv-ob`, `web-ob`, `darby-ob` (open-bibles) and `asv-fr`, `darby-fr` (Fordham) so nothing is overwritten. Compare them in the app, then keep the one you prefer and remove the other (`python3 scripts/admin.py remove bible/kjv-ob --yes`, or set `"enabled": false` in the registry).

## Licenses: what you have to do

Everything in `site/data/` is public and downloadable, so these obligations apply to you.

- **Public domain** (most texts): none. The site still credits them.
- **CC BY 4.0** (`bes`, the four `free-bible` texts, SBLGNT): keep the credit line and license link. The app shows both under the verses.
- **CC BY-SA 4.0 / 3.0 (share-alike)** (`bdl`, `onbv`, `tftp`, `pddpt`, `vbl`; the SBLGNT morphology): you may display and redistribute them, but a copy or adaptation must carry the same license and credit. The converted `site/data` files are such an adaptation, so the license must travel with them. They are marked "BY-SA" in the library and listed under their own heading in the Sources pane. If you do not want that obligation to cover your site's data, set `"enabled": false` for those five.
- **Machine translations** (`osen`, `oses`, `osnb`, `osnn`): legally CC BY 4.0 as published, but the text was produced by large language models, not by translators. The app labels them "AI" and says so under the verses. Do not present them as a published translation in a sermon or paper without saying that.

### Things to check yourself

1. **SBLGNT.** The text's publishers license it CC BY 4.0 (sblgnt.com/license), which is what your table says. The MorphGNT README still points to the older SBLGNT license terms, so open sblgnt.com/license once and confirm before you publish. MorphGNT's parsing and lemmas are CC BY-SA 3.0 on top of that. The files contain **no Strong's numbers**; the site links them by lemma from the Nestle 1904 text you already have, which means `sblgnt` needs `content/original/nestle1904/text.json` (the migration script creates it) to be clickable. Those links are the site's own work, not upstream data.
2. **Fordham repository.** Public domain is the repository's own statement. There is no license file and no record of which edition of each text was used. ASV (1901), Darby and Luther 1912 are old enough that this is very likely fine, but it is a claim, not documentation.
3. **Open-bibles has no license file.** The per-file licenses come from its README. If you ever have a dispute, the README at the pinned commit is the evidence, which is why the registry links to the file at that commit.
4. **`hlc`** is the Hebrew Leningrad Codex from tanach.us, which says the text may be viewed or copied without restriction and asks you to cite version 26.0. That is permissive but not a standard license; the credit line carries the wording.

## What the converter keeps and drops

Kept: verse text, book and chapter structure, Strong's numbers where the source tags them, and red-letter marks (words of Jesus; the Spanish PDDPT source also marks words of God).

Dropped: section headings, psalm superscriptions, footnotes, cross references, and the Greek additions to Daniel that some files store as a separate book (`DAG`). A combined verse range such as `15-16` puts the text at its first verse and leaves the second empty.

The Strong's tags in `bsb`, `webbe`, `dra`, `bes`, `pddpt`, `rv1909` and `vbl` are **as the sources have them**. Several carry noisy or misaligned tags (for example BSB links "earth" to H8064, "heaven", in Genesis 1:1). The app still offers lookups for them, but they are marked `tagging: "source"`. For careful word studies, work from the Hebrew and Greek panes (or a text whose tagging you have checked), not from these English tags. Your existing Strong's-tagged items are untouched. The numbers of `lsg1910` (French) are removed at build time (`UNRELIABLE` in `scripts/tags.py`): most were wrong.

The Hebrew Leningrad Codex file in open-bibles has no word breaks and no Strong's numbers, so it is imported as plain text. Your existing WLC stays the interlinear Hebrew.

## Commands

```bash
python3 scripts/sources.py status        # every item: type, language, enabled, pinned commit, up to date, license
python3 scripts/sources.py sync          # download what sources/ lacks, then convert (skips anything already current)
python3 scripts/sources.py sync bsb kjv-ob       # only these
python3 scripts/sources.py sync --force          # reconvert everything
python3 scripts/sources.py import        # convert only, from sources/ (no network)
python3 scripts/sources.py pin           # move every repo to its latest commit (see Updating)
python3 scripts/sources.py notices       # rewrite NOTICE.md from the registry
python3 scripts/build.py                 # then build site/data
python3 scripts/serve.py                 # and view it at http://localhost:8000
```

`sync` only writes into folders it created (their `meta.json` carries `"managed": "sources"`). It will not overwrite one you made by hand with `admin.py` unless you pass `--adopt`. The upstream files in `sources/` take about 350 MB, including the Hebrew source (the open-bibles XML files are large).

`sources/nestle1904/` holds the file the Nestle 1904 Greek text is made from (morphology CC0), and `sources/natural-earth/` the map layers.

`sources/morphhb/` holds the Open Scriptures Hebrew Bible (text public domain, lemma and morphology CC BY 4.0), which the `wlc` Hebrew text is made from.

## Cross references

341,403 links from 29,323 verses, from [OpenBible.info](https://www.openbible.info/labs/cross-references/) (CC BY), export dated 2024-11-04. openbible.info was not reachable when this was added, so the file comes from the copy in [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases) (`sources/scrollmapper/`). Compare it with a direct download when convenient. Links readers voted down to zero or below are left out. Ranges that run from one book into the next are split in two.

Parallel passages: the UBS Parallel Passage Database (CC BY-SA 4.0, © 2023 United Bible Societies) from [ubsicap/ubs-open-license](https://github.com/ubsicap/ubs-open-license), in `sources/ubs-open-license/`. `python3 scripts/sources.py import ubs-parallels` converts it (`scripts/parallels.py`); checks are in docs/DATA_VERIFICATION.md 15.5.

## Encyclopedia, lexicons and handbooks

`scripts/articles.py fetch` downloads these into `sources/`, pinned by SHA-256 in `config/articles.json`; `import` converts them into `content/lexicon/<id>/`; `python3 scripts/verify/articles.py` checks the result against the raw files. On 2026-12-16 it found no differences. It also reports that 89% of the Hebrew dictionary's references to one-number words reach a verse tagged with that number, about the same where the Hebrew and English verse numbers differ as where they agree.

| Work | Source | License |
|---|---|---|
| ISBE | CrossWire module `ISBE` (`sources/isbe/`) | Public domain by CrossWire's statement. The module names no text source. It names the revising editor, M. G. Kyle, so it's the revision of 1929 or so; the 1915 edition and the revision are both past the US term of 95 years |
| UBS Greek and Hebrew dictionaries, 6 languages each | [ubsicap/ubs-open-license](https://github.com/ubsicap/ubs-open-license) at `b5ec693` (`sources/ubs-dictionaries/`) | CC BY-SA 4.0 |
| UBS animals, plants, and human-made things, 3 languages each | the same | CC BY-SA 4.0 |

Not copied:

- Definitions that the UBS Hebrew files mark `AIGenerated="true"` (Spanish, French, and Portuguese). The raw files in `sources/` still hold them.
- The handbooks' pictures and sound. They have their own licenses, some non-commercial, and some pictures are AI-generated.

Skipped:

- **Easton's Bible Dictionary and Hitchcock's Bible Names:** CrossWire's modules say `TextSource=CCEL`. Wikisource's Easton is unfinished and also from CCEL.
- **STEPBible:** the repository allows use without permission (CC BY 4.0), but each data file asks you not to post copies of it elsewhere, and `sources/` would be a public copy. The Hebrew brief lexicon also says to get permission from Online Bible for its definitions.

## Punctuation

The `web`, `asv` and `ylt` texts and their variants write apostrophes and single quotation marks as backticks. `build.py` turns them into ’ and ‘. The content files are unchanged.

## Commentary

`sources/mhenry/` holds [lyteword/mhenry-complete](https://github.com/lyteword/mhenry-complete), a markdown edition of Matthew Henry's complete commentary, dedicated CC0 1.0 (the work itself is public domain). It is registered in `config/sources.json` like the Bible texts and converted by `scripts/commentary.py` into `content/commentary/mhenry/`.

`sources/tcp-calvin/` holds twelve Text Creation Partnership transcriptions (CC0 1.0, stated in each file) of English translations of Calvin printed 1570-1620, pinned by git commit and SHA-256 in `config/tcp-calvin.json`; `scripts/calvin.py` converts them. `sources/sefaria-rashi/` holds one English version of Rashi for each of the 39 books from [Sefaria's data export](https://github.com/Sefaria/Sefaria-Export), each marked CC-BY in the file (Metsudah, Judaica Press), pinned in `config/sefaria-rashi.json`; `scripts/rashi.py` converts them and moves Hebrew verse numbers to KJV numbers. `scripts/verify/commentaries.py` compares both with the raw files in every strict build.

## Spurgeon's sermons

`sources/spurgeon/` holds [lyteword/chspurgeon-sermons](https://github.com/lyteword/chspurgeon-sermons) at commit `e119f87bf728b36b04aa738cd723c004ccce25da`, byte for byte (3,599 markdown files, one per sermon, with its CC0 1.0 `LICENSE`, `SOURCE.txt` and a `SHA256SUMS` of every file). Spurgeon (d. 1892) is public domain and the compiler dedicates the digital edition to CC0 1.0. `python3 scripts/import_spurgeon.py fetch` fetches it again; `convert` writes `content/sermon/spurgeon/vol-NN.json`; `verify` compares the result with the raw files.

Other sources: elcafe7/spurgeon-json (CC0; adds dates and venues, but its text is re-flowed and cleaned, and it says it comes from the Spurgeon Gems PDFs) was looked at and not used. The Spurgeon Gems site's terms and CCEL's terms were not examined and nothing was fetched from either, because a CC0 edition was available. Both edition lineages print Spurgeon in a lightly modernised re-typeset; the text is shown exactly as the edition has it, and the Scripture lines at the head of the sermons (the edition's own wording, not always the King James) are kept as printed. The edition has no dates or places of preaching.

Normalisation, and nothing else: the front matter and the title line are read into fields (N1); blocks are the lines between blank lines, a block of `>` lines is a quotation with the `>` removed (N2); `##` begins a heading, anything else is a paragraph (N3); trailing white space on a line and runs of blank lines are dropped (N4); the quotation at the head is split into its text and its last line, the reference as printed, which `scripts/spurgeon_refs.py` reads into OSIS only when it can with confidence (N5). Sermons whose reference cannot be read are kept and listed in `content/sermon/spurgeon/unindexed.json`; they are in the list but not the passage index. `verify` checks that every sermon has the same words in the same order as its source, the same number of blocks, and that 200 sampled sermons equal their source character for character after N1 and N4. `tests/test_sermon_pack.py` proves the gzip-packed files unpack to the converted data.

It was checked for coverage: all 66 books and 1,189 chapters, every verse, plus book introductions and volume prefaces. The repository does not say which transcription it was made from. Seven chapters (Genesis 3, Ruth 1, Psalm 23, Isaiah 53, John 1, John 3, Romans 8) were compared with the [CCEL](https://ccel.org/ccel/henry) text on 2026-12-14: at least 99.9% of words match in order, and the differences seen were in how Bible references are written.

## Background texts (not Scripture)

`sources/background/` holds TEI files byte for byte from [PerseusDL/canonical-greekLit](https://github.com/PerseusDL/canonical-greekLit) at `a0ba24d352ce6fdd1c356ae1e6fdce3bf31221d0` and [OpenGreekAndLatin/First1KGreek](https://github.com/OpenGreekAndLatin/First1KGreek) at `7e515cb79f2a3cab7ee9789c27ba7bd08ebb7888`, with their `license.md`, `README.md` and a `SHA256SUMS`. Each file's header states CC BY-SA 4.0. `python3 scripts/import_background.py fetch` fetches them again; `convert` writes `content/background/`; `python3 scripts/verify/background.py` compares the result with the raw files (also run by the build). The conversion rules are at the top of the script.

- **Josephus:** Whiston's English (1856 printing) and Niese's Greek: Antiquities, War, Life, Against Apion.
- **Apostolic Fathers:** Kirsopp Lake's Greek and English: 1 and 2 Clement, Ignatius (seven letters), Polycarp, Martyrdom of Polycarp, Didache, Barnabas, Hermas, Diognetus.

Not imported: Whiston's Discourse on Hades and his dissertations (not in these files); the longer recension of Ignatius and the Clementine writings (in First1KGreek; spurious or outside the collection); Papias and Quadratus fragments (not found in these repositories); Lightfoot's translation (no openly licensed structured copy checked); CCEL copies (they need permission).

## open.bible

[open.bible](https://open.bible/) is Biblica, Inc.'s hub for free Bible texts, audio Bibles and maps (not [openbible.info](https://www.openbible.info/), which supplies this site's cross references and places). What has been imported is listed in [OPEN_BIBLE.md](OPEN_BIBLE.md). The survey, plan, duplicates and exclusions are in [OPEN_BIBLE.md](OPEN_BIBLE.md); the per-Bible list (532 entries, with id, license, status and reason) is [open-bible-catalogue.tsv](open-bible-catalogue.tsv). The owner holds Biblica's permission for content downloadable from open.bible. Anything offered only through api.bible or platform.youversion.com stays out. Each text's own license still applies and is recorded below and per item.

**How it was read.** open.bible and its download hosts weren't reachable from the research machine (2026-12-22). Pages come from Internet Archive captures; the study notes come from GitHub. Rate: under 1 request per second, generic identity `docs-survey-script/1.0`. The 2025 `robots.txt` disallows only `/wp-admin/`.

**Pages and repositories.**

| What | Where | Pin |
|---|---|---|
| Home, About, Resources | [open.bible](https://open.bible/), [/about/](https://open.bible/about/), [/resources](https://open.bible/resources) | 2026 captures; SHA-256 of the raw captures: home `3a332608b514c5451903741f786eeedf50a2a25ea1a802a6ae92ea10a6677042`, about `85a2d76fc621128d40aa35e2f7af393f0efef63394007ff06e0da19be88860d5`, resources `0c36057664280e747c94af9384ae83ecbe3cac46dc5261d7bde0af1742be0d2f` |
| Bible listing (532 entries) | [/bibles/](https://web.archive.org/web/20250909105634/https://open.bible/bibles/) | Capture 2025-09-09; SHA-256 `23d583338440ef2347c8afa0f8418f27a01480e6cb650eb99152e93030cfb131` |
| Per-Bible pages | `https://open.bible/bibles/<id>/` (id in the TSV); downloads USX, Paratext (USFM), Word, or MP3 plus timing files from `openbible-api-1.biblica.com/artifactContent/<id>` | Not downloaded |
| Maps | [/maps/](https://web.archive.org/web/20250717054331/https://open.bible/maps/); files under `open.bible/wp-content/uploads/` | Capture 2025-07-17; SHA-256 `ad4b7a73d104413cfe2fb2288a28167dcf3e7bef81bda683babefc22c580a56c`. The 2026 `/maps/` page is gone |
| Study notes | [BibleAquifer/BiblicaStudyNotes](https://github.com/BibleAquifer/BiblicaStudyNotes), [BookIntros](https://github.com/BibleAquifer/BiblicaStudyNotesBookIntros), [KeyTerms](https://github.com/BibleAquifer/BiblicaStudyNotesKeyTerms), release `v2026-11-02` | Commits `1a4501d9571f021bc99d07efb14c7bac79e5e13f`, `f1e56e241be2d46b51100e45f5a7f7739f10eb56`, `0252088a77d59ba116acbc163401e36173cfad04` |
| Bible Image Library | [bibleimagelibrary.org](https://bibleimagelibrary.org/) | Not readable (loads by script) |

**Bibles and downloads.**

| Item | Count | License (evidence) | Status | Pin or SHA-256 |
|---|---|---|---|---|
| Text Bibles, CC BY or CC BY-SA | 331 (52 are Biblica Open editions) | Per entry page; [license text](https://open.bible/bibles) | To add, in waves; see OPEN_BIBLE.md | Record file SHA-256 and artifact id at import |
| Texts already loaded | 5 (`bsb`, `onbv`, `pddpt`, `vbl`, `tftp`) | Site records | Duplicate | |
| Repeats and script variants inside open.bible | 35 | Same entry | Duplicate | |
| Non-commercial, no-derivatives, mixed labels | 59 | Entry page labels | Excluded | |
| Audio Bibles, timing files, video | 102 in the 2025 list (319 audio in 2026) | CC labels per entry | Out of scope | |
| Biblica Open Bible Maps (70 maps; PDF, AI, JPG, ZIP) | 1 collection | CC BY-SA, © 2023 Biblica, Inc. ([maps page](https://web.archive.org/web/20250717054331/https://open.bible/maps/)) | To add, optional (pictures only, no coordinates) | Sample `01-The-Holy-Land_relief.pdf` SHA-256 `3a9f3bd6a219f11d0674383d90ffa2e24e0f490cc7aed27742fcb19467f5e00b` |
| Biblica Study Notes, English (751) | 1 | CC BY-SA 4.0 © 2023 Biblica Inc. ([README](https://github.com/BibleAquifer/BiblicaStudyNotes/blob/1a4501d9571f021bc99d07efb14c7bac79e5e13f/README.md)) | Loaded (`biblica-notes`) | Commit pin in `config/notes.json` |
| Biblica Study Notes: Book Introductions, English (66) | 1 | CC BY-SA 4.0 (same) | Loaded (with `biblica-notes`) | Commit pin in `config/notes.json` |
| Biblica Study Notes: Key Terms, English (551) | 1 | CC BY-SA 4.0 (same) | Loaded (`biblica-terms`) | Commit pin in `config/notes.json` |
| The same three in 10 other languages ("adapted ... by Mission Mutual") | 3 | CC BY-SA 4.0; method of translation not stated | Excluded until people-made is confirmed | |
| Bible Image Library | 1 | Per image; not read | Excluded for now | |

Each import needs a `config/sources.json` (or `config/notes.json`) item pinned by file SHA-256, a credit line, and a check against the loaded texts (OPEN_BIBLE.md, "Check each import"). Credits should say the item came through open.bible and link both the original publisher and open.bible; Biblica texts keep Biblica's trademark line. The in-app Sources pane and NOTICE.md should show that origin through two optional fields, `via` and `via_url` (see OPEN_BIBLE.md, "Credits"). The items above are not loaded, so neither file lists them yet.

## Verse numbering

The site uses English (KJV) references. A text numbered differently declares `"versification"` (`org` Hebrew and Nestle-Aland, `vul` Latin Vulgate, `wlc` the Hebrew source), and `build.py` converts it with the tables in `sources/versification/` ([Copenhagen Alliance](https://github.com/Copenhagen-Alliance/versification-specification), data CC BY-SA 4.0) or `sources/morphhb/wlc/VerseMap.xml`. Content files keep their source's numbering. Where a number changes, the reader shows the original beside the verse. The build warns about an undeclared text whose verse counts differ widely.

A few chapters in some texts still have different counts from the KJV. These are mostly edition differences, such as the Greek additions in the Vulgate or verses a modern edition omits.

## Adding another text from one of these repositories

Add an object to `items` in `config/sources.json`. Copy a neighbor of the same format:

```json
{ "id": "asv-ob", "type": "bible", "repo": "open-bibles", "path": "eng-asv.zefania.xml",
  "format": "zefania", "name": "American Standard Version (open-bibles)", "short": "ASV", "lang": "en",
  "license": "Public Domain", "license_url": null, "attribution": "",
  "description": "Zefania edition of the 1901 ASV.", "year": 1901, "order": 12 }
```

Formats: `usfx`, `zefania`, `osis`, `fordham-json`, `freebible-json`, `scrollmapper`, `morphgnt`. A `scrollmapper` item is one JSON file (`path`); list it and the folder's `README.md` under `sparse` so the publisher's license statement is kept, and set `sha256` to the file's hash (`scripts/verify/raw.py` checks it). Then run `sources.py sync <id>` and `build.py`, and `sources.py notices` so NOTICE.md matches (CI fails if it does not).

A text from some other place: download the file and use `python3 scripts/admin.py add bible --id ... --file thefile.xml` (the format is detected: USFX, Zefania or OSIS). Fill in `--license` and `--source`, and see [ADMIN.md](ADMIN.md).

## Do I need to fork?

**No.** The files are already kept in `sources/`, so the site does not need the upstream to stay available. A fork only matters if you want to move to a newer commit after the original has disappeared.

Fork a repository only if you want to:

- carry a **fix** to a text (for example a wrong verse, a bad Strong's tag) that upstream has not taken,
- **guard against upstream deleting or rewriting history** (a deleted repository takes your pinned commit with it; a fork keeps its own copy), or
- **contribute back** a fix to the upstream project.

### Fork steps (using open-bibles as the example)

1. Open https://github.com/seven1m/open-bibles and choose **Fork**. Set the owner to `51qwerty`. Keep the fork **public**: the deploy runs without credentials and could not download a private fork.
2. Clone it next to your other projects and keep a link to the original so you can bring updates in:

   ```bash
   cd ~/Document
   git clone https://github.com/51qwerty/open-bibles.git
   cd open-bibles
   git remote add upstream https://github.com/seven1m/open-bibles.git
   git fetch upstream
   ```

3. Make your fix on a branch, push it, and (if you want it in the site) merge it to the fork's default branch:

   ```bash
   git switch -c fix-1john-5-7
   # edit the file
   git commit -am "Fix 1 John 5:7"
   git push -u origin fix-1john-5-7
   ```

4. Tell TheBible to use the fork. In `config/sources.json` set the top-level `forks` map (it is empty by default):

   ```json
   "forks": { "open-bibles": "https://github.com/51qwerty/open-bibles" }
   ```

5. Pin the fork's commit. With a fork set, `pin` reads the fork instead of the original:

   ```bash
   python3 scripts/sources.py pin --repo open-bibles --ref fix-1john-5-7
   python3 scripts/sources.py sync --force
   python3 scripts/build.py
   ```

6. Commit `config/sources.json` (and `NOTICE.md` if it changed). The registry still names the original repository to credit its authors; the fork URL is used for downloading and for the source links at the pinned commit.

To pick up new upstream work later in the fork:

```bash
cd ~/Document/open-bibles
git fetch upstream
git switch master                   # open-bibles and sblgnt use master; the other two use main
git merge upstream/master
git push origin master
```

or use **Sync fork** on the fork's GitHub page. Then run `sources.py pin --repo open-bibles` in TheBible, review the compare link it prints, and `sync`.

If the fork lacks the pinned commit (the error says "Could not fetch commit ..."), sync the fork with its upstream first, or re-pin.

Forking a repository that has no license file does not grant you more than the upstream licenses do. The texts here are public domain or Creative Commons, so a public fork is fine, but keep the README's license table in the fork.

## Updating

```bash
python3 scripts/sources.py pin                 # shows each repo's old and new commit and a GitHub compare link
python3 scripts/sources.py sync --force        # reconvert at the new commits
python3 scripts/build.py && python3 scripts/serve.py        # look at it
python3 scripts/sources.py notices
git add config/sources.json NOTICE.md content && git commit -m "Update Bible sources"
```

Read the compare link before you accept an update: a license in the README table can change between commits, and the `license` fields in the registry do not update themselves.

## Size

44 texts add about 237 MB to `site/data/` (each plain text is 4 to 5 MB; the Strong's-tagged ones are larger: WEB BE 16, Douay-Rheims 15, BSB 14, Biblia en Español Sencillo 12, Versión Biblia Libre 11, Palabra de Dios para ti 11, RV 1909 10). With your original content that is about 310 MB per site unpacked (about 230 MB with `--pack`, which the deploy uses). Production plus stage must fit the bucket's 5 GB; `build.py` fails a copy over 2000 MB (see docs/HOSTING.md).

To make room, in order of effort:

1. Set `"enabled": false` on texts you do not need (each plain text saves 4 to 5 MB; the Strong's-tagged ones save 10 to 16 MB).
2. Remove duplicates of what you already had (`kjv-ob`, `asv-ob`, `web-ob`, `darby-ob`).
3. Raise `"order"` on the texts you use so they appear first (no size effect, but it hides the rest in the library).

`build.py` stops with an explanation if one built copy passes 2000 MB (`--site-limit-mb`).

## Rights and provenance schema

Every `content/<type>/<id>/meta.json` must record: `license` (its name), `source` (where it came from, in words) or `source_url`, and `attribution` (the credit line; required for any CC BY license). The build (`check_rights` in `scripts/build.py`) fails if these are missing, and warns when there is no `source_url`. From the license it derives `rights` (`read`, `copy`, `share`, `print`, `redistribute`, `conditions`, `line`), which the Sources pane shows as "What may I do with this?". A license the build does not recognise needs an explicit `rights` object in meta.json.

Texts copied from the project's earlier repository (`asv`, `darby`, `web`, `ylt`, `strongs`, `webster1828`) have no verified upstream; their `source` says so. `webster1828` is a Webster's dictionary of the 1913 edition (it defines radium and the telephone), not the 1828 edition; the id is kept so saved links still work.

## Registry fragments

`config/sources.d/<task-id>.json` adds items without editing `config/sources.json`. A fragment is `{"items": [...]}` (optionally `"repos": {...}`) or a bare list of items. `scripts/sources.py` merges fragments in file-name order after the main items and stops on a repeated item id or repo key. `save` writes each entry back to the file it came from.

## Sermon books from Project Gutenberg

`scripts/gutenberg_sermons.py` (`fetch`, then `convert`) turns the books listed in `config/gutenberg-sermons.json` into
`content/sermon/<id>/`. Each book's HTML is kept unchanged in `sources/gutenberg-sermons/`, pinned by SHA-256. All are
public domain (the reason is in each work's credit line). Title pages, contents, prefaces, advertisements, page numbers
and Gutenberg's header and licence are left out; wording is unchanged, and faults in a file are kept as they are.
`scripts/verify/gutenberg_sermons.py` compares the content with the files, and `scripts/audit.py` covers paragraph breaks.
Known audit findings: in Luther's volume III a table puts verse numbers beside lines of a psalm, and the site puts each
number on its line (2 findings); one heading of Moody's "The Overcoming Life" also stands in its contents (1 finding).

## German, Portuguese and French sermons from Wikisource

`scripts/wikisource_sermons.py` (`fetch`, then `convert`) turns the pages listed in `config/wikisource-sermons.json` into
`content/sermon/<id>/`: Wilhelm Löhe, Hermann von Bezzel, Adolf von Stählin and Johannes Deinzer, António Vieira, Bossuet and Massillon. Each page's HTML is
kept unchanged in `sources/wikisource-sermons/`, pinned by SHA-256. From the German Wikisource only pages marked
proofread twice are used; Vieira's three sermons (Portuguese, 1854 edition) are those whose scan pages are all marked
proofread once or twice. The same holds for the French sermons (Bossuet in Brémond's 1913 edition, without the editor's
introductions and notes, and Massillon in the 1848 selection). Page numbers, navigation and the notes Wikisource's editors added are left out; title pages, printers' lines and
advertisements of the single pamphlets are cut by "start" and "stop" in the config. Where Wikisource's page shows its own
correction of a printer's fault (the print's reading is in a hover note), the text is the one the page shows.
`scripts/verify/wikisource_sermons.py` compares every paragraph with the pages, and `scripts/audit.py` covers the built site.
Fetch one page at a time, with the pause Wikimedia's `robots.txt` asks for; the API is not used.
