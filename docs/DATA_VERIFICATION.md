# Data verification: is the text on the site the text in the sources?

Audit and plan, made at commit `166a8e8`. "Confirmed" below means the difference was seen in the data itself; "suspected" means it still needs a person to decide. Sections 1 to 5 describe the state before any fix; section 0.1 says what has been done since.

## 0.1 Status

Fixes and checks were made on commit `3bac115`. Not yet carried onto `7f17890` (see "Before merging onto the newer main" below).

### Fixed

| # | What | Verses or entries changed |
|---|---|---|
| F1 | Source order of punctuation is kept | Bungo 602, TFTP 330 (and 1 with a recovered mark) |
| F2 | Susanna and Bel stay in Daniel 13-14; no `DAG` book | `dra`, `clementine`: Dan 13 (65 verses) |
| F3 | Synodal Daniel 3-4; Douay split verses; also two found now: `dra` Ps 42:6 was appended to Ps 42:5 (belongs to 43:5), and Danish Joel 3 was shown five verses late | `synodal` Dan 3:24-90 (to `PrAzar`), 3:24-30, 4:1-3; `dra` Ps 16, 43, 126, 136; `danish` Joel 3 |
| F4 | Long zCom entries read whole; every byte must be claimed | Clarke Job 1, Isa 1 |
| F5 | Greek Daniel imported as `DanGr`; an unknown book stops the import | 530 verses each in `webbe`, `bpm` |
| F6 | Text of `lh` and `lf` paragraphs after a verse's end | `onbv`, 10 verses |
| F8 | Trailing marks | `danish` 3 verses, `bpm` John 8:58, `tftp` Luke 23:16 |
| F9, F10 | Spacing as in the source | most in `clementine` (21,202), `synodal` 2,267, `oeb-cw` and `oeb-us` 1,196, `vbl` 1,180, `onbv` 748, `swedish` 651 |
| F12 | Treasury: prose typed in headings, Spurgeon's preface; also 175 stray "Psalms 119:N∗" lines removed | 5 psalms |
| F13 | Figueiredo's appendix preface off its last entry; Calderón headwords without a full part of speech | 1 entry; Calderón rebuilt (13,457 to 13,158 Tagalog words: pronunciations are no longer words) |
| F14 | Torrey label "Le 17:11" | 1 entry |
| F16 | `web` Psalm 119 headings moved to their stanza | 42 verses (21 pairs) |
| F17 | Chapter counts are the most any text has; reading plans keep the usual ones (`plan` in the manifest) | Esther, Daniel, Baruch |
| F18 | A headword spelled like a form of other words is still found by typing it | Radak 96, Figueiredo 6, RAE 2 |

Also: a closing run of backticks after a space is no longer read as an opening quotation mark, and red-letter spans of `web-ob`, `pddpt` and `kjv-ob` follow the corrected words.

### Checks in place

| Where | What |
|---|---|
| Every build (`scripts/checks.py`) | Each text's shards hold the characters of `content/`, each verse where its number says and in order; files are exactly the expected ones and add up (texts, commentaries, cross references, word dictionaries, concordance); books are known and in order; verse numbers differing from the KJV are those listed in `config/verify/structure.json`; the verses in `config/verify/golden.json` begin as listed |
| `scripts/verify/raw.py` | Its own readers compare every configured Bible, Nestle 1904, Clarke, the Treasury, Torrey and Smith with `content/`. Allowed differences: `config/verify/rules.json`; single cases: `config/verify/exceptions.json` |
| `scripts/verify/unchanged.py` | After the importers run again, `content/` is what is committed |
| `.github/workflows/check.yml` | All of the above on pull requests, read-only |

After a change that is meant to move or remove verses: `python3 scripts/build.py --update-structure`, and review the difference.

### Remaining

- Not covered by `raw.py`: Matthew Henry, cross references, the word dictionaries (RAE, Figueiredo, Calderón, Radak, Swedish), morphology, lemmas and red-letter spans. Treasury of David is compared word for word per psalm, not in order.
- Not done: S0 hashes of all sources, S4 (client under Node), change ledger and per-book digests (2.3), raw files for the legacy texts and Strong's (task 9).
- `structure.json` records the current differences; they were not each reviewed. `nestle1904` has a Mark 16:99.
- F10 in tagged verses: the site joins tokens with one space, so a space can still appear where the source joins a tagged word to a dash or another word (1,411 places). Needs a change to the client's token join.
- F18: single-letter headwords (Webster 25, Smith 1) are dropped by `forms()` in `site/js/core/data.js`.
- `bpm` also prints Psalm 119 stanza names inside verses (BETE, GUÍMEL…), as its source does.
- Susanna and Bel are in Daniel 13-14 for `dra`, `clementine` and `synodal`, but in books `Sus` and `Bel` for `web-ob`, so the two do not stand side by side. The Song of the Three is in `PrAzar` for all.
- `site/js/ui/books.js` still has unused `DAG` entries in `NAMES` and `CHAPTERS`.

### For the owner to decide

- Psalm superscriptions outside verse 1 (F7). **Decided 2026-12-23: keep them.** `scripts/textnotes.py` reads them from the source and the Bible viewer shows them above the psalm; the verse text is unchanged. This covers the F7 texts, `bes`, `swhulb`, `irv-bn`, `ulb-ilo`, the fragment texts and the title of Psalm 151 in `cslelizabeth`.
- How to show omitted verses (F11: `bbe`, `bdl`, `pddpt`).
- Calderón's 12-line cap, and publishing Strong's notes.
- `kjv-ob` (OSIS) and others place the prologue of Sirach outside any verse, so it is not shown.

### Before merging onto the newer main (`7f17890`)

- Re-apply the code changes, then regenerate `content/` with `sources.py`, `sword.py` and `dictionaries.py`; do not merge the JSON.
- Done 2026-12-16: `raw.py` applies the Smith errata and merged same-letter entries; commentaries keep the source's braces.
- `check.yml` should also run the newer importers, so that `unchanged.py` covers their output.
- `textnotes.py` of that commit, run against the texts built here, finds at least as many italic, footnote, heading and title positions as before.

## 0. Summary

The build and the sharding are sound: a rebuild is byte-identical, shards are complete and non-overlapping, and `site/js/core/data.js` reads back every chapter and commentary chapter as built. The committed `content/` also regenerates exactly from `sources/` (56 imported items). So the faults found are in the importers and in verse renumbering, and they are repeatable. Nothing checks for them today: there are no tests, and CI (`.github/workflows/deploy.yml`) runs only `build.py --strict`, on the `stage` and `prod` tags.

Most serious confirmed faults:

| # | Fault | Scale |
|---|---|---|
| F1 | Punctuation moved behind the following word, fusing words (Portuguese TFTP, Japanese Bungo) | 933 verses |
| F2 | Daniel 13-14 and the Song of the Three filed under a book called `DAG` or left unreachable (Douay-Rheims, Clementine) | Dan 3:24-90, 13 and 14 in 2 editions |
| F3 | Verses shown under the wrong reference (Synodal Daniel 4; Douay-Rheims Psalms 15, 125, 135) | all of Dan 4 and 3 psalm verses |
| F4 | Two Clarke notes cut off mid-word | 128 KiB of commentary |
| F5 | A whole book skipped on import (Greek Daniel, `DAG`, in WEB British and BPM) | 530 verses in each |
| F6 | Verse text outside verse milestones dropped (ONBV) | 10 verse endings |

## 1. Pipeline map

Flow: `sources/` → importer → `content/` (committed) → `scripts/build.py` → `site/data/` (not committed) → `site/js/core/data.js`.

Marks: **I** intended change, **R** risky (can lose or alter text without anyone noticing).

### 1.1 Content types

| Type (items) | Raw files | Importer → content file | Build transforms | Shards | Client reader |
|---|---|---|---|---|---|
| Bibles, USFX (17) | `sources/open-bibles/*.usfx.xml` | `sources.py` → `convert.py` `usfx_to_collector` → `text.generated.json`, `redletter.generated.json` | 1.3 | `text/<id>/<Book>.json`, `red.json`, `native.json` | `getBook`, `getChapter`, `getRed`, `getNative` |
| Bibles, OSIS (14), Zefania (5) | same folder | `osis_to_collector`, `zefania_to_collector` | 1.3 | same | same |
| Bibles, Fordham JSON (3) | `sources/fordham/` | `fordham_to_tagged` | 1.3 | same | same |
| Bibles, free-bible JSON (4) | `sources/free-bible/generate/bibles_raw/` | `freebible_to_tagged` | 1.3 | same | same |
| Hebrew WLC | `sources/morphhb/wlc/*.xml` | `morphhb_to_tagged` | 1.3 | same, plus `conc/wlc/` | `getConcordance` |
| SBLGNT | `sources/morphgnt-sblgnt/*.txt` | `morphgnt_to_tagged` (Strong's bridged from Nestle) | 1.3 | same, plus `conc/` | same |
| Nestle 1904 | `sources/nestle1904/Nestle1904.csv` | `nestle_csv_to_tagged` → `text.json` | 1.3 | same, plus `conc/` | same |
| **KJV, ASV, Darby, WEB, YLT** | **none in `sources/`** | legacy `content/bible/*/text.json` | 1.3 | same | same |
| Cross references | `sources/scrollmapper/.../cross_references.txt` | `openbible_to_xrefs`, `kjv_refs` | grouped by book | `xrefs/<id>/<Book>.json` | `getXrefs` |
| Matthew Henry | `sources/mhenry/**.md` | `commentary.py` | none | `commentary/<id>/<Book>/<ch>.json` | `getCommentary` |
| Clarke, Treasury of David | `sources/sword/*.zip` | `sword.py` `commentary`, `treasury` | none | same | same |
| Smith, Torrey | `sources/sword/*.zip` | `sword.py` `dictionary` | keyed `a-z`, duplicates joined | `dict/<id>/<ab>.json`, `_index.json` | `getDictionary`, `dictionaryIndex` |
| RAE, Figueiredo, Calderón, Radak, Swedish | `sources/dictionaries/*.gz` | `dictionaries.py` → `dictionary.json.gz` (`fixes.tsv` for RAE) | keyed by `fold()`, word-form table built from the Bibles | `dict/<id>/{e,f}/*.json.gz`, `shards.json` | `lookupWord`, `wordPrefix` |
| Strong's | **none** (`content/lexicon/strongs/` is the origin) | none | tags stripped, fields renamed, gloss and reverse index made | `lex/strongs/{H,G}/NNN.json`, `gloss-*`, `rev/` | `getStrongs`, `getGlosses`, `reverse` |
| Webster | **none** | none | as Smith | `dict/webster1828/` | `getDictionary` |
| Manuscript images | `sources/manuscripts/` | `manuscripts.py` → `images.json` | copied | `manuscript/<id>/images.json` | `getImages` |
| Map | `sources/natural-earth/` (base map only; `places.json` is hand-written) | `basemap.py` | copied | `map/<id>/` | `getPlaces` |

`scripts/admin.py add` is a second way into `content/` that records no raw file.

### 1.2 Import steps that change text

| Step | Mark | Note |
|---|---|---|
| Notes, cross references, headings, book intros, front matter dropped | I | By element name; `NOTICE.md` says so |
| Psalm superscriptions outside verse 1 dropped (`<d>`, canonical `<title>`) | R | 12 texts. `NOTICE.md` says "headings"; texts numbered the Hebrew way keep them inside verse 1. Owner to decide |
| `Collector.text`: punctuation-only pieces attached to the previous word, or held for the next if in `OPENERS` | R | Causes F1, F9, F10 |
| `Collector.word`: a tagged word always starts a new token | R | Inserts spaces (F10) |
| Held punctuation discarded if the verse ends | R | F8 |
| Unknown book ids skipped with a printed note only | R | F5 |
| Text between `<ve/>` and the next `<v>` ignored | R | F6 |
| Verses with unreadable numbers, or number < 1, skipped silently | R | No case found |
| Verses with no letters not stored | R | F11 |
| Errata replacement (`config/sources.json`, 1 Sam 17:20) | I | Declared, and fails if the verse is missing |
| JSON importers: `text` only, stripped | I | Exact match found |
| MorphGNT: Strong's added by lemma | I | Declared in `meta.json` |
| Cross references: only positive votes; ranges split per book | I | |
| Matthew Henry: quoted verses (`>` lines), `\` escapes, volume indexes, README removed | I | Verified |
| SWORD: tags stripped, `Verse N` markers removed, linked verses merged | I | `Verse N` removal also loses "Verses 1-3" wording |
| SWORD: entry length taken from the stored field | R | F4 |
| Treasury: sections reordered by verse; section headings dropped; introductions skipped | I / R | F12 |
| SWORD references rewritten to `{ref\|label}`; tags removed from labels | I / R | F14 |
| Figueiredo, RAE, Calderón: lines re-joined, sense marks and page numbers removed, headwords repaired | I / R | Heuristic on OCR or plain text; F13 |
| Calderón reversed: at most 12 lines per Tagalog word | I | 2,061 of 15,635 English headwords appear nowhere; say so in the description |
| Swedish: unreadable entries reported, then skipped | R | F15 |

### 1.3 Build steps that change text (in order, for every Bible)

| Step | Mark | Note |
|---|---|---|
| `read_text`: verse strings stripped; a repeated verse number overwrites | I / R | No duplicates today |
| `cleanup.markup`: cp1252 punctuation, leftover footnotes and `<b>/<i>`, Swahili captions, `[fn]`, Hungarian letters, Riveduta `}` | I | Regex over all texts; a false match deletes words |
| `cleanup.psalm_titles`: "Psalm N+1 …" moved to the next psalm; "BOOK II" dropped; Ps 119 letter headings moved | I / R | Verified on ASV: only "Psalm N" and "BOOK" removed. Misses F16 |
| `fix_quotes`: backtick → ‘ ’ | I | |
| `versify.to_english`: renumber, split five Hebrew verses, merge verses, 2 Cor 13 | I / R | F2, F3 |
| `tags.filter_tags`: remove unreliable Strong's numbers | I | Verified: only removes, never adds |
| Red-letter offsets moved with verses | I | All in range |
| `build_dictionary`: key = `a-z` only; same key joined | R | Webster: 3 headwords with no key; 231 keys join different headwords such as "col" and "col-" |
| `build_strongs`: `clean()` removes anything like a tag; `note` field not published | I / R | 125 Hebrew entries have correction notes users never see |

### 1.4 Client

`data.js` passes text through unchanged. Two limits (F17, F18): the chapter count in `manifest.json` comes from one "primary" text, and dictionary lookup goes through word-form tables. Viewer rendering in the DOM was not checked.

## 2. Verification design

### 2.1 Rules

1. **Independent readers.** The verifier lives in `scripts/verify/` and imports nothing from `convert.py`, `sword.py`, `dictionaries.py`, `commentary.py`, `cleanup.py`, `versify.py` or `build.py`. Book tables are its own copy.
   - XML: streaming `expat` with a stack, not `ElementTree` recursion.
   - JSON, CSV, MorphGNT: own loops; report every key and every file not used.
   - SWORD: walk offsets, and require every byte of every block to be claimed by exactly one entry, apart from declared separators (this is what found F4).
   - Markdown and plain text: a line classifier that gives each line a named reason when excluded.
2. **Every character has a fate.** Each raw character is `kept`, `excluded:<rule>` (note, heading, markup, page number) or unaccounted. Unaccounted fails. Excluded totals per rule and item are pinned in a committed baseline, so a jump is visible.
3. **Compare twice.** First all non-whitespace characters in order, then whitespace positions. The second is where F9 and F10 show.
4. **Do not trust the code under test to report its own changes.** The verifier finds differences and matches them to declared rules; whatever matches no rule fails.

Python's and Node's standard libraries are enough.

### 2.2 Invariants by stage

| Stage | Invariant |
|---|---|
| S0 sources | SHA-256 of every file under `sources/` and of every file in `content/` with no raw source matches a committed manifest (today only `sword`, `dictionaries` and `manuscripts` are pinned by hash) |
| S1 raw → content | Same set of books and verse or entry keys, unless listed. Non-space characters equal. Word boundaries equal. No Unicode normalisation: compare code points as they are, and report separately where only NFC differs. Strong's, morphology, lemma, red-letter spans equal per word. Source order kept |
| S2 content → site | Per book, the text in site order equals the content text after the declared rules. Verse counts per book add up (merged and split verses listed). Strong's numbers are a subset. Order by native number is strictly increasing except listed splits. Round trip: undoing `native.json` gives back the content numbering |
| S3 shards | Union of shards equals the whole; no key in two shards; no orphan or missing file; `books` in the manifest equals the files; each key in the shard the client will ask for; concordance equals one recomputed from the text |
| S4 client | Under Node with a file-backed `fetch`: every chapter, commentary chapter, dictionary headword and Strong's number returns what was built; every built chapter is within the manifest's chapter count; every book has a name |
| S5 structure | Books in canonical order. Each chapter's verse count compared with KJV; every difference (gap, extra, empty chapter) is on a per-text allow-list with a reason |
| S6 meaning | Golden verses per text and scheme (for example Ps 23:1, Ps 51:1, Dan 4:1, Ps 16:11, Joel 2:28, 3 John 14), checked by a person once. This is the only guard against a consistent off-by-some renumbering |

Normalisation policy: NFC is applied only to lookup keys (`fold()`), never to displayed text. The verifier should fail if any displayed string differs from its source by normalisation alone.

### 2.3 Recording intended changes

Three committed files under `config/verify/`; anything not covered is a failure.

- `rules.json`: one entry per allowed transformation: id, stage, items or languages it applies to, an exact matcher (character map, element name, anchored pattern), and why.
- `changes/<id>.jsonl`: one line per actual change that a rule produced, such as `{"ref":"Ps.3.1","rule":"psalm-title","before":"…","after":"…"}`. Regenerated by the verifier and diffed in review, so a rule that starts matching more verses shows up. For high-volume rules (backtick, cp1252, tag filtering) store counts and a digest per book instead.
- `exceptions.json`: verses or entries known to differ (omitted verses, source defects, errata, KJV verse-count differences), each with a reason. An entry that no longer matches anything fails too.

Also keep `digests/<id>.json`, one hash per book of the site text, so any change to published text is a visible diff.

### 2.4 When each check runs

| When | Checks | Cost measured on the prototypes |
|---|---|---|
| Every build, including deploy | S2, S3, S5; fail the build | under 1 minute |
| Every pull request (new workflow; the deploy one runs only on tags) | S0, S1, S4, regenerate-and-compare `content/` | about 3 to 5 minutes |
| On demand: new pin, new text, importer change | Full ledger review, sibling-edition comparison (KJV against KJV-OB, and so on), sampling against a printed or independent edition, browser spot checks | manual |

## 3. Trial run findings

Prototypes (throwaway) are in `/tmp/claude-1000/s/262668201025/scratchpad/w-verify/`: `rawbible.py`, `check_import.py`, `classify.py`, `check_build.py`, `check_order.py`, `check_orig.py`, `check_mh.py`, `check_sword.py`, `sword2.py`, `check_dicts.py`, `rae2.py`, `check_shards.py`, `client.mjs`, `regen.py`. That folder is temporary.

### 3.1 Confirmed discrepancies

**F1. Punctuation reordered, words fused.** A comma or bracket followed by marked-up text with no space lands after the next word.
- TFTP, 331 verses. Matt 2:22: source `aconselhado {Deus aconselhou José}`, site `aconselhadoDeus{ aconselhou José}`.
- Bungo, 602 verses. Gen 8:22: source `播種時、收穫時、寒熱`, site `播種時收穫時寒熱…、、`.

**F2. Deuterocanonical Daniel broken (`dra`, `clementine`).** `sources/versification/vul.json` uses the code `DAG`, which `canon.USFM_TO_OSIS` lacks. Dan 13:1-63 is built as book `DAG` chapter 13, 13:65 as `DAG` 14:1, 13:64 as `Sus` 1:64, 3:24-90 as `PrAzar`. `Dan` chapter 13 is empty, and `DAG` appears in the site's book list.

**F3. Text under the wrong reference.**
- `synodal`: Dan 4:1-3 show native 3:31-33 (the prayer of Azariah); the real 4:1-3 sit at 3:98-100, so chapter 4 is shifted.
- `dra`: the verse belonging at Ps 16:11 is shown as Ps 15:11 (Ps 15:6-10 blank); Ps 126's last verse is shown as 125:7; Ps 136's as 135:27. The Douay splits a verse the table does not list.

**F4. Clarke truncated.** zCom stores an entry length in 16 bits; two entries are longer than 65,535 bytes. Job 1:1 ends "…even without a gl", Isa 1:1 ends "…of Darius, a". 65,536 bytes of each are still in the module, unclaimed by any index entry.

**F5. Book skipped.** `webbe` and `bpm`: `<book id="DAG">`, 530 verses each, printed as "not recognised" and dropped.

**F6. Verse endings lost (`onbv`).** Closing sentences in their own paragraph after `<ve/>`: Gen 35:22, 35:26, 36:30; Num 3:20; 2 Sam 23:39; 1 Chr 3:4, 6:19, 24:6, 27:22; Neh 7:7. For example "Jacó teve doze filhos." after Gen 35:22.

**F7. Psalm superscriptions absent** from `kjv-ob`, `web-ob`, `webbe`, `bsb`, `oeb-cw`, `oeb-us`, `bungo`, `bdl`, `bpm`, `onbv`, `vbl` (about 110-139 each). Policy rather than bug, but it should be an explicit decision.

**F8. Trailing marks lost.** `danish` Rom 5:12, Rom 16:23, 1 Cor 7:10 (`(` or `[`); `bpm` John 8:58 (closing quote).

**F9. Opening marks moved to the previous word.** `vbl` 1,037 verses (Gen 1:3: `dijo: “¡Que` → `dijo:“¡ Que`); also `bes` 46, `bsb` 26, `webbe` 26, `rv1909` 3, `pddpt` 1.

**F10. Spacing changed.**
- Space before punctuation removed: `clementine` 21,202 verses (`abyssi : et` → `abyssi: et`), `synodal` 2,267, `oeb-cw`/`oeb-us` 1,195 each, `onbv` 746, `swedish` 646, `bdl` 577, `danish` 505, and others.
- Space inserted before a tagged word: `bsb` 837, `webbe` 181 (`morning—the` → `morning— the`); `rv1909` Deut 3:14 splits "Gessuri" into "Gessur i".

**F11. Omitted-verse markers lost.** `bbe` 35 verses that print `...` or `***` (Job 34:29-33, 1 Sam 13:1) are absent rather than shown as omitted. Also 6 footnote-only verses in `bdl` and 21 bracket-only verses in `pddpt`; in `pddpt` the `[[ ]]` brackets remain on the neighbouring verse (Job 20:28).

**F12. Treasury of David.** Prose typed inside a `<title>` is dropped as a heading: Psalm 2 and 16 hints, Psalm 70 exposition (120 words). Spurgeon's preface (436 words) is skipped. All other text is present.

**F13. Dictionary extraction.** Figueiredo's last entry, "Zythógala", swallows the book's appendix (22,000 characters). Calderón loses a few entries that follow a letter heading (for example "Ma").

**F14.** Torrey, "Atonement, the": `Le<br />17:11` becomes `Le17:11` in the label (the link is right).

**F16. Psalm 119 headings left in verses (`web`).** 21 verses end in the next stanza's letter: 119:8 "…forsake me. BEIT", 119:88 "…your mouth. LAMED".

**F17. Unreachable chapters.** Built but beyond the manifest's chapter count: Daniel 13-14 (`dra`, `clementine`, `synodal`), Esther 11-16 (`dra`, `clementine`), Baruch 6 (`dra`, `clementine`, `webbe`, `bpm`).

**F18. Headwords not reachable by typing them.** Radak 96 of 2,101 roots (the word-form table sends the spelling elsewhere); Webster 25 and Smith 1 (single letters); Figueiredo 6; RAE 2.

### 3.2 Suspected (need a person)

- **F15.** The Swedish module indexes 344 keys and holds 330 entries; the importer reports 14 unreadable. Probably damaged upstream.
- Words run together because the source has no space: `kjv-ob` Mark 11:24 "havethem", Mark 10:33 "Saying,Behold"; `pddpt` "holocaustoa".
- `web`/`webbe` put Rom 16:25-27 at 14:24-26, so Rom 16:25-27 is empty for them.
- `cleanup` removes a Swahili `*fc* …\ie` passage at Luke 17:35 that reads like verse 36; it looks like a footnote.
- ASV lacks the LAMED and MEM headings the other Ps 119 editions have; harmless, but the source differs.

### 3.3 Intended changes seen, and checks that passed

- Raw against content, verses present in both: non-space characters identical in 32 of the 36 XML Bibles (not `bungo`, `tftp`, `danish`, `bpm`), all 7 JSON Bibles, WLC, SBLGNT and Nestle 1904 (text only). This says nothing about whole verses or books that are absent (F5, F11) or text outside verses (F6, F7), which are counted separately.
- All 56 imported items regenerate identically.
- Content against site: only cp1252, Hungarian letters, footnotes and `<b>` removal, `[fn]`, Swahili captions, Riveduta `}`, backticks, psalm titles, renumbering and the faults above.
- Matthew Henry: 1,189 chapters, identical word sequence.
- Smith and Torrey: every entry identical word for word, apart from F14.
- Radak identical; Swedish stored entries identical; RAE has no run of 12 or more words missing (0.08% scattered differences, mostly sense marks).
- Cross references, commentary shards, word-dictionary shards and concordance equal their inputs.
- Legacy ASV matches `asv-ob` and `asv-fr` word for word; Darby matches `darby-ob`. KJV differs from `kjv-ob` in 723 verses, apparently edition spelling ("Cherubims"/"Cherubim").

## 4. Tasks, in priority order

Effort: **S** one function and its test; **M** one module or a new check; **L** several modules.

| P | Task | Effort | Done when |
|---|---|---|---|
| 1 | Fix `Collector` punctuation and word boundaries (F1, F8, F9, F10) | M | The S1 check reports no character or boundary difference for any XML Bible outside `exceptions.json`; TFTP Matt 2:22 and Bungo Gen 8:22 match the source |
| 2 | Fix `DAG` and unlisted split verses in renumbering (F2, F3) | M | No book outside the known list; order invariant passes; golden verses Dan 4:1 (synodal), Ps 16:11, 126:6, 136:26, Dan 13:1 (dra) are right |
| 3 | Read long zCom entries whole (F4) | S | Every block byte claimed; Job 1:1 and Isa 1:1 end in complete sentences |
| 4 | Import `DAG`; make an unknown book id stop the import (F5) | S | 530 verses present in `webbe` and `bpm`; a made-up book id fails |
| 5 | Keep `onbv`-style text after `<ve/>` (F6) | S | The 10 endings are present; no non-heading text outside verses |
| 6 | Verifier, part 1: S2, S3, S5 and the order invariant, in the build | M | Deploy fails on an injected dropped, duplicated, swapped or altered verse (one test each) |
| 7 | Verifier, part 2: independent readers and S1 for all formats, with `rules.json` and `exceptions.json` | L | Runs clean after tasks 1-5; each of F1-F6 fails it on the old data |
| 8 | Pull-request workflow: S0, S1, S4, regenerate-and-compare | S | A PR that edits `content/` by hand or changes an importer without regenerating is red |
| 9 | Vendor raw files for KJV, ASV, Darby, WEB, YLT, Strong's and Webster, or switch to the sourced editions; until then pin their hashes | M | Every displayed text has a raw file or a pinned hash and a note saying it cannot be checked |
| 10 | Chapter counts from the maximum over all texts (F17) | S | S4 finds no unreachable chapter |
| 11 | F12, F13, F16 and the dictionary key issues (F14, F18) | M | Each sample above is correct or listed as an exception |
| 12 | Owner decisions: psalm superscriptions (F7), omitted-verse markers (F11), Calderón's 12-line cap, Strong's notes | S | Written in `NOTICE.md` and `rules.json` |
| 13 | Change ledger and per-book digests (2.3) | M | A one-character change to any published verse appears in the diff of a PR |

## 5. Limits of what can be verified

- The check proves fidelity to the vendored files, not that those files match the printed editions. OCR (RAE), machine translations (free-bible) and upstream transcription errors pass it.
- KJV, ASV, Darby, WEB, YLT, Strong's, Webster and map places have no raw source here.
- Renumbering can be checked for order and completeness, not for meaning, except at golden verses.
- A verifier written from the same reading of a format can share a wrong assumption. Byte and character accounting reduces this but does not remove it.
- Not covered by the trial: morphology, lemma, Strong's and red-letter spans from raw to content (only regeneration, shard and bounds checks); manuscript image-to-verse mapping (much of it is an estimate by design); the map; DOM rendering, search and the service worker's cached copies.


## 15. Audit of the built data against the raw sources (2026-12-15)

Scripts: `scripts/verify/brenton.py`, `byz.py`, `apparatus.py` (all three run in every strict build through `checks.source_audits`), and, run by hand because they are slower, `kd.py`, `mhenry_links.py` and `quotes_compare.py`. Each reads the raw files with its own reader. Nothing here changes wording.

### 15.1 Brenton Septuagint (`content/bible/brenton`)

Finding 1: the committed text did not match what `import_brenton.py` makes. The importer looked up Greek Daniel as `DAG`, but `versify.table("lxx")` names it `DanGr`, so no Daniel verse was moved when the importer was run again (Dan 3 had 93 verses, Dan 4 to 6 were in the Greek numbering), and the committed `text.json` was made by an older version (Dan 4 had 35 verses, the king's greeting 4:1-3 was lost to other verses). Fixed in the importer; the content was regenerated.

Mapping errors found and fixed (evidence: word overlap of each verse with the KJV verse at the placed number against the table's number; scores in `config/verify/brenton.json`):

| Where | Fault | Now |
|---|---|---|
| Deuteronomy 5:17-18 | table swapped murder and adultery, but Brenton prints them in the KJV order (overlap 0.75 against 0.25) | as printed |
| Deuteronomy 29 | table shifted every verse by one (overlap 0.05 against 0.55) | as printed |
| Psalm 12 (English 13) | title is inside verse 1 in Brenton, the table counted it as a verse and merged two verses (5 verses, KJV 6) | 6 verses |
| Ezra 17 (English Neh 7) | table covers 1-72 and shifts the tail; 17:73 stayed in a chapter "Ezra 17" | Neh 7:69-73 verse for verse |
| Daniel 4:1-2 | a duplicate table entry sent the king's greeting to 4:7-8 | 4:1-2 |
| Daniel (all) | see Finding 1 | 3:24-30 = Greek 3:91-97, Prayer of Azariah and Song = `PrAzar` 1:1-68 (Greek 3:24-90, with the gaps of Brenton's own numbers), 6:1 = 5:31, 6:2-29 = 6:1-28 |
| Lamentations 1:1 | the sentence before verse 1 ("And it came to pass, after Israel was taken captive ...") was dropped | kept, in front of verse 1 as in the Greek |

Checks, all passing: 28,230 verses; every raw verse placed by the importer's `place()` is found in the built verse, and every built verse is exactly the raw verses placed in it; 746,525 words raw and built; 4,473 verses carry the Greek number as a label (`content/bible/brenton/labels.json`, shown through `native.json` like the other texts). A chapter-by-chapter overlap test against the KJV finds no chapter whose numbers sit shifted, except Exodus 38 (below).

Verse-by-verse close (QA-02, 2026-12-22; `python3 scripts/verify/brenton.py --table` prints every number below):

- **Raw file.** Brenton's USFM was compared with the publisher's `https://ebible.org/Scriptures/englxxup_usfm.zip` (SHA-256 `61d26a7a...e0057`, downloaded 2026-12-22): the 53 `.usfm` files in `sources/brenton` are byte-identical (`cmp`). So every numbering oddity below is the publisher's own, not a conversion fault.
- **Chapter table**, Psalms, Jeremiah, Daniel, Esther, Ezra, Nehemiah (mean word overlap of each verse with the KJV verse of the same number, against the verses 1 and 2 places either side). Own number beats every shift by more than the 1.3 factor in all 247 chapters of the six books (the Prayer of Azariah has no KJV text to compare): Psalms 150 of 150 chapters (lowest 0.20; Psalm 117 has two verses, so shifts are undefined; verse counts equal the KJV in all 150), Daniel 12 of 12 (lowest 0.45; counts equal), Ezra 10 of 10 (lowest 0.45; counts equal), Nehemiah 13 of 13 (lowest 0.43), Jeremiah 52 of 52 (lowest 0.29), Esther 10 of 10 (lowest 0.14: the Greek Esther is a free text, but no shifted number comes near; 0.25 to 0.42 in chapters 1 to 9). Chapters with fewer verses than the KJV (Jeremiah 18, Nehemiah 4, Esther 2) have gaps, not shifts: the verses that follow the gap keep their numbers and match the KJV verse of that number. The gaps are listed in the table output (for example Jeremiah 33:14-26 and 39:4-13, Nehemiah 7:68, Esther 4:6) and are verses the Greek does not have.
- **Verse by verse**, whole book list: 48 verses in 18 chapters hold the text of another KJV verse 1 to 3 places away (overlap at least 0.4 and 0.25 more than at their own number). All 18 are in `config/verify/brenton.json` under `reordered`, each with the verse numbers and the numbers they match; none is in Psalms, Daniel, Esther, Ezra or Nehemiah, one is in Jeremiah (31:35-37, Greek order of the three oracles). The check fails when a chapter outside that list gets a flagged verse, and when a listed chapter has none left.
- **Leviticus 8, Numbers 1 and Joshua 24**: the numbers are the source's (see above). Lev 8:21-29 hold KJV 22-30; Num 1:27, 31, 33 and 35 hold the text of KJV verses two on (the tribes are in another order: Gad is named at 36 in Brenton, at 24 in the KJV); Josh 24:29-30 are KJV 31 and 29. All three chapters end with as many verses as the KJV (36, 54, 33), so nothing after the reordered verses is displaced. Left as printed.
- **Verse joins and order (2026-12-23, both Brentons).** 50 verses held two passages (Exod 39, 1 Kgs 20, Jer 49:34) and Exod 20:13-15, 21:16-17, Jer 49 and Prayer of Azariah 32-33, 36-37 were out of the source's order. Fixed in `import_brenton.py`; each case is under `overrides` in `config/verify/brenton.json` and `tests/test_brenton_order.py` checks it. Exodus 36:9-38 now keeps its own numbers. Only three joins of two Greek verses remain (1 Chr 12:4, 1 Kgs 22:43, 1 Sam 20:42, each one verse in the KJV) besides Psalm titles in verse 1.
- **Exodus 36-39**: unresolved, kept in Brenton's numbers. `--table` prints the best KJV match of every verse of Exodus 36 to 39. Only 36:9-38 (table, English 39:2-30) is placed. Exodus 37 (curtains, veil, court) matches KJV 36:8-38:20 in order, Exodus 38 (ark, table, lampstand, altar, oil) matches KJV 37 and 38, Exodus 39 (ephod and robes) matches KJV 39 with a shift of one for verses 23 to 29; but 60 of the 89 verses have no KJV verse that matches above 0.4, so no verse-for-verse table can be read from the text. No source table covers 37-39 (`lxx.json` stops at 36:38). Nothing was moved; needs a published concordance of the Greek and Hebrew order (owner).
- **Sirach prologue** (owner decision 2026-12-22: chapter 0). The USFM prints the Prologue as verses 1, 1a ... 1g of chapter 1 and the first verse of the poem as 1h. The first pass joined all of them into Sirach 1:1 (9 raw verses plus 1h; label `1:1-1h`, 76 labels added, 4,473 to 4,549, by book Proverbs 33, 1 Kings 10, Joshua 7, Esther 7, Job 5, 2 Chronicles 4, Exodus 2, 2 Samuel 2, Jeremiah 2, Sirach 2, 1 Samuel 1, 2 Kings 1; Esther's Additions A to F, 88 raw lettered verses, are inside the numbered verses around them). Now `import_brenton.prologue()` (rule `PROLOGUE`: the verses of chapter 1 up to and including 1g) puts the eight raw verses in **chapter 0** of Sirach, as 0:1 to 0:8 in the source's own order, each labelled with its raw number (`1:1`, `1:1a` ... `1:1g`); the poem starts at Sirach 1:1 = raw 1h (label `1:1h`). No wording changed (746,525 words raw and built, as before). Numbers: 28,238 verses (28,230 + 8), 4,557 labels (4,549 + 8), Sirach 52 chapters in the file (0 to 51) and 51 on the site. `scripts/verify/brenton.py` reads the rule on its own (chapter 1 before the first `1h`) and fails unless chapter 0 equals raw 1 to 1g verse for verse with the right labels and Sirach 1:1 equals raw 1h alone; 0 failures. How the site holds it: a text's book shard has an optional `c0` (chapter 0; chapters 1 and up stay in `c`), `features.zero` lists the books of that text that have one, and the manifest marks the book (`zero: [text ids]`), so only Sirach in Brenton has a chapter 0. `config/verify/structure.json` records it for Brenton under `zero` (`{"Sir": 8}`; `checks.compare_baseline` fails if any text gains, loses or changes one). The reference `Sir 0:1`, the chapter picker (0 before 1), Previous and Next (Wisdom 19 to Sirach 0 to Sirach 1; a pane whose texts lack chapter 0 steps over it), links, notes, bookmarks, handouts and search accept chapter 0 for Sirach only; a text without it shows "does not include a chapter 0 of Sirach". Other loaded texts (not changed): Sirach is in `bpm`, `dra`, `kjv-ob`, `web-ob`, `webbe` and the Latin Clementine Vulgate (`clementine`); only the Clementine has the prologue, joined to the front of Sirach 1:1 ("Prologus Multorum nobis ..." followed by "Omnis sapientia a Domino Deo est", 1,697 characters in one verse); the others have no prologue (their chapter 1 begins "All wisdom ..."). No Greek Septuagint text is loaded. A chapter 0 in the Clementine is not made, since nothing separates the prologue from verse 1 there except the word "Prologus" (owner decision, if wanted).

### 15.2 Byzantine text, SBLGNT apparatus, Keil and Delitzsch

| Item | Raw | Built | Result |
|---|---|---|---|
| `byz` | 7,957 verses, 140,149 words in the accented files | same verses and words; 140,149 words tagged | Strong's numbers and morphology equal the raw file word by word, unaccented words equal; 4 verses (Luke 17:36, Acts 8:37, 15:34, 24:7) are empty in both raw files and kept empty. 0 failures |
| `sblgnt-apparatus` | 4,468 headings, 6,934 note lines | 4,468 entries, 6,934 paragraphs | text equal; 8 notes keep a leading verse range ("7-8 ") that the importer does not remove. 0 failures |
| `keil-delitzsch` | 8,804 verse entries after merging a comment filed under each verse of a span; 2,839 footnotes | same | footnote count equal per book, no letter lost (letter multiset compared), additions only the importer's titles. 0 failures. The "8,000 footnotes" in the code comment counts a span's note once per verse |

### 15.3 Verse numbering of Danish, Czech, Swedish and Hungarian

Per-text overrides are in `config/verify/versify_overrides.json` (applied by `versify.overrides_for`, one entry per run of verses, each with its evidence; delete an entry to undo it). `scripts/versify_align.py` aligns by verse length, numbers and names; it is a lead only (it was wrong about Danish John 1 and gives low scores in Job), so every entry below was set by reading the own verses against the KJV on either side of the change. QA-01 (2026-12-22) added the entries marked new.

Chapters that still differed from the KJV after `org+vul` (`python3 scripts/versify_check.py`), before and after QA-01:

| Text | Before | After |
|---|---|---|
| `danish` | 4 (Job 38, 39, 41, Prov 30) | 1 (Prov 30) |
| `danish1871` | 12 (Gen 43, Num 29, 1 Sam 23, Job 38, 41, Dan 5, 10, Hos 11, 13, Jonah 1, Nah 1, Zech 1) | 9 (see below) |
| `bkr` | 6 (Job 31, 36, 37, 39, 41, Acts 19) | 1 (Acts 19) |
| `swedish` | 6 (Ezra 7, Job 38, 39, 41, Prov 8, Acts 19) | 1 (Acts 19) |
| `karoli` | 27 | 1 (Acts 19) |

What the fixes are. The old count differs from the new for `danish1871` only because the same chapter count can hide a shift: Danish 1871 follows the Hebrew chapter ends in Num, 1 Sam, Dan, Hos, Jonah, Nah and Zech but merges the last KJV verses of a chapter into one verse, so after the shift the chapter is one or more verses short at the end (Num 30, 1 Sam 24, Dan 6, Hos 12 and 14, Jonah 2, Nah 2, Zech 2, Job 39). The numbering inside those chapters is now right; only the verses that share a text verse stay empty (`unresolved` in the file). Entries (own verse = KJV verse; `seq` shifts a run, `same` joins two text verses into one KJV verse):
- Danish 1931 (new): Job 39:1-41:25 from KJV 38:39 (the text has 38+28+25 = 91 verses for KJV 38:39-41:34).
- Danish 1871 (new): Gen 43:1-33 from 43:2 (the text lacks "the famine was sore"); Num 30:1-16 from 29:40; 1 Sam 24:1-22 from 23:29; Job 39:1-30 from 38:39, 40:1-24 from 40:6, 41:1-25 from 41:10; Dan 6:1-28 from 5:31; Dan 10:19-20 from 10:20; Hos 12:1-14 from 11:12 and 14:1-9 from 13:16; Jonah 2:1-10 from 1:17; Nah 2:1-13 from 1:15; Zech 2:1-13 from 1:18.
- Czech `bkr` (new): Job 31:40-41 as one KJV verse (the words "The words of Job are ended" printed as a verse); Job 36:34-37:23 from 37:1; Job 39:31-41:25 from 40:1 (so 40:1-5 are 39:31-35).
- Swedish (new): Ezra 7:28-29 as one KJV verse; Prov 8:36-37 as one KJV verse; Job 39:1-41:25 from 38:39.
- Hungarian `karoli` (new): Exod 35:36-36:37 from 36:1; Job 16:23-17:15 from 17:1; Job 36:34-37:23 from 37:1; Job 39:1-40:19 from 38:39; Prov 11:32-12:27 from 12:1; Eccl 2:1-27 from 1:18, 9:1-2 from 8:16, 9:3-20 from 9:1, 9:21-23 from 10:1, 10:1-17 from 10:4, 12:1-2 from 11:9, 12:3-16 from 12:1; Song 5:17-19 from 6:1 and 6:1-10 from 6:4; Isa 3:1-28 from 2:22 and 4:1-5 from 4:2; Hos 1:12-2:22 from 2:1; Luke 23:56-57 as one KJV verse.
- From before QA-01: Danish Gen 42:39 to 43:33 (= KJV 43:1-34), Danish John 1:38-39 and 40-52, Danish Isa 63:20 (= KJV 64:1), Czech Exod 2:11 and 12-24, Czech and Hungarian John 1:38-39 and 40-52, Swedish 1 Sam 3:22.

Left as the texts have them: Acts 19:40 in Czech, Swedish and Hungarian (one verse for KJV 40 and 41), Danish Prov 30:32 (one verse for KJV 32 and 33), and the Danish 1871 verses that carry the end of a chapter (listed above). The text has no mark where the second verse begins, so nothing is split. The Hebrew Job numbering of 38-41, the Hungarian Eccl 9-10 shift of three and Hos 1-2 are the texts' own divisions, not faults of the import. 1 Sam 20:42-43 does not show as differing. 2 Cor 13 still differs by one in the baselines (13:14 is empty because 13:12 holds the KJV 12 and 13 together); no evidence was gathered to split it.

Checks (all offline, from `content/`): `python3 -I scripts/verify/versify_overlap.py` prints, for each overridden chapter, the mean pair score (verse length in the text's own proportion, numbers and names) with the KJV before and after, and fails if a chapter drops by more than 0.05. Examples (before to after): Danish 1871 Dan 6 -0.36 to 0.54, 1 Sam 24 -0.07 to 0.51, Zech 2 -0.51 to -0.07; Hungarian Eccl 2 -0.51 to 0.05, Isa 3 -0.53 to 0.12, Hos 2 -0.49 to 0.40, Song 6 -0.42 to 0.17; Czech Job 40 -0.23 to 0.02; Swedish Job 40 -0.18 to 0.00. `tests/test_versify_overrides.py` checks the placements, the overlap and the list of chapters that still differ. 80 golden verses were added (`config/verify/golden.json`). Not checked: a native reader has not read the changed chapters (owner check C9); the quoted words in the evidence strings are written without accents.

### 15.4 Matthew Henry reference links

Text: the commentary was rebuilt from `sources/mhenry` with `link_refs` off and compared with `content/commentary/mhenry` after replacing each `{Book.c.v|label}` by its label: 1,189 chapters, 4,608 entries, 0 differences in words and in spacing. Links: 75,196 in all (was 75,173; see below). Every link checked: the chapter and verse exist in KJV numbering, a label naming a book and numbers names those of its target, a bare number follows a link of the same book. 1 link fails (`Ps 68:28, 80, 17, 18`: Henry's own list; the 17 follows an unlinked 80). Seeded sample of 300 (seed 1): 0 mechanical failures; 40 read with their context, all plausible. One real fault was found and fixed: "(Ro 14:34, 1Ti 2:12)" linked the "1" of "1Ti" as Romans 14:1; the pattern no longer takes a number followed by a letter, and the file was regenerated (23 more links, no other change). Whether a link points to the verse the author meant cannot be tested by machine; the error rate above is for what can.

### 15.5 Parallel passages (replaces the "probable quotation" guess)

The guess (shared wording in the KJV, `xrefs_index.py`) and `scripts/verify/quotes_compare.py` were removed on 2026-12-16. Its earlier score against the Bible Quotation Database (spookylukey, commit 4ef8a13) was: pair precision 63.3%, recall 13.3%.

In its place: the UBS Parallel Passage Database (github.com/ubsicap/ubs-open-license, commit b5ec693, `parallel passages/`, CC BY-SA 4.0), unchanged in `sources/ubs-open-license/`, converted by `scripts/parallels.py`: 2,193 groups, 5,266 references, of which 249 groups hold both Old and New Testament passages. The file gives a group no kind (parallel or quotation), so the site claims none.

**Removed list against the new data** (NT verse, OT verse; before removal): the guess had 215 pairs over 174 NT verses. The mixed UBS groups give 498 pairs over 365 NT verses. 120 pairs are in both (55.8% of the guess, 24.1% of UBS); 115 NT verses are in both. 95 guessed pairs are in no UBS group. This does not show that they are wrong: the two lists differ in scope.

**Numbering.** References are in Hebrew (BHS) and Greek NT numbering and go through `versify.org_to_english`. Checked:
- every verse exists in KJV numbering: 0 unmapped;
- word-mark length against the word count of the same verse in `sources/morphhb` (groups without Greek): 2,495 of 2,522 references agree to within one word as numbered, against about 800 when shifted one verse either way; for Greek references against Nestle 1904, 2,354 of 2,470 agree to within two words (about 500 when shifted);
- against `VerseMap.xml`: the only differences are 1 Kgs 22:21 (shown as 22:21-22, as for the Hebrew text) and the titles of Ps 18 and 53 (shown with verse 1, as everywhere on the site).

Not checked: whether each group's passages are really parallel, and the word counts of Old Testament references in mixed groups (the source's marks there may count Septuagint words; their numbering was checked only against the verse tables).

### 15.6 Strong's and Webster

Recomputed on 2026-12-15 from raw.githubusercontent.com at the recorded commits: `HebrewStrong.xml` (HebrewLexicon `21c9add`, SHA-256 `a628f4f8...`) and `strongsgreek.xml` (strongs `0acd2f2`, `df928f01...`) are byte-identical to the unpacked files in `sources/strongs`; `strongs-greek-dictionary.js` equals the upstream file plus one final newline (`3cff9824...`, as stated); `WebstersEnglishDictionary.txt` (commit `6fb9c92`, `bc9275cd...`) is byte-identical. Hashes equal those in `config/originals.json`. Only the files in `sources/` were compared; `content/lexicon` is a conversion of them.

## 16. Greek Septuagint from First1KGreek: not imported (2026-12-16)

Source: github.com/OpenGreekAndLatin/First1KGreek at `7e515cb79f2a`, `data/tlg0527/` (Swete). Licence: **CC BY-SA 4.0, not public domain**, stated in each of the 57 Greek files. Repeat with `python3 -I scripts/verify/swete.py <clone>`.

- Ecclesiastes has no text file.
- Words are lost: Exodus 20:13 reads `Οὐ σεῖς.`; the file's own footnote shows the commandment is `οὐ μοιχεύσεις`.
- Page apparatus is inside verse text (Judges 18:8, 1 Kingdoms 11:11).
- Of 28,121 verses read, 2,239 have a fault visible without a printed edition (Latin letters, digits, stray signs, missing breathings, words run together). Faults that look like Greek are not counted.
- Some verse numbers are wrong (2 Chronicles 4 has a verse "220"), and 281 words are still broken by line-end hyphens.

The text is not corrected by hand here. It needs a corrected upstream text, or another source.

## 17. Greek Septuagint from eBible `grcbrent` (LANG-02, 2026-12-22)

Item `grcbrent` (type `original`, language `grc`), registry fragment `config/sources.d/LANG-02.json`, importer `scripts/lxx_greek.py` (format `usfx-lxx` in `scripts/sources.py`), check `python3 scripts/verify/lxx_greek.py [--report]` (runs in every strict build through `checks.source_audits`). It replaces the rejected First1KGreek copy of section 16.

- **Source.** `https://ebible.org/Scriptures/grcbrent_usfx.zip`, 1,816,952 bytes, SHA-256 `275b0ab4b8069c59ae980ccc80f99fd25559d4a8a72d7ca6c2700326f335f042` (as downloaded 2026-12-22; the XML inside is `44d181af...80f1efa`). eBible's copyright page (dated 2026-12-19, kept as `sources/ebible-grcbrent/copr.htm`) and the file's metadata both say "Public Domain"; edition as the publisher words it: "The Greek Septuagint with Apocrypha, compiled by Sir Lancelot C. L. Brenton", completed 1851, file header "Brenton Greek Text". No other source for this text's rights was found, so no conflict to resolve. The text has a byte-order mark and is in NFC.
- **Counts.** 52 books (36 Old Testament, `GEN` to `MAL`, and 16 others), 22,561 `<v>` elements in the 36 Old Testament books (equal to the figure in BIBLES.md), 28,597 in all. Built: 28,170 verses (28,162 in chapters 1 and up and 8 in Sirach's chapter 0), 1,104 chapters, 577,381 words raw and built, 4,565 labels.
- **Book codes.** The file has no `NEH`, `EST` or `DAN`: `EZR` holds Ezra 1-10 and Nehemiah 1-13 as chapters 1-23, `ESG` is Greek Esther and `DAG` Greek Daniel with its additions. The USFX reader of IMP-02 reads all 52 ids without a warning.
- **Numbering (decision).** The `books` rename and split alone would give the raw Greek numbers (Psalms 9-147 one behind, Jeremiah in the Greek order, Daniel 3:24-90 inside Daniel 3), so Psalms and Jeremiah would not line up with any other text. Using the `lxx` table on raw ids is what the English Brenton import does, with three evidenced overrides (Deuteronomy 5:17-18 and 29, Psalm 12, Ezra 17) and the Prologue of Sirach as chapter 0 (section 15.1). Evidence that the Greek file can use the same placement: its raw verse labels equal eBible's English Brenton file (`sources/brenton`, byte-identical to `englxxup`, section 15.1) in 42 of 52 books; the other 10 differ only where the Greek prints lettered verses (Genesis 31:50a, 1 Chronicles 16:23a, Exodus 25:5a, Lamentations 3:21a-c, Psalm 115:4a, Sirach 6:2a-b, Tobit 4:7a-l, 4 Maccabees 10:3a and 11:6a-b, Ezra 13:6a) where the English file numbers on, and in Proverbs 30 (below). So `scripts/lxx_greek.py` places every Greek verse with `import_brenton.place()` (the table and the overrides, one copy; `import_brenton.assemble()` was split out of `convert()` and the English output is byte-identical), joins lettered verses into the numbered one and keeps the Greek number as a label. Exodus 20: raw 20:13 reads `Οὐ μοιχεύσεις` (the Vaticanus order, as the English Brenton prints it); it is built as Exodus 20:14, label `20:13`, so the commandments follow the KJV order on the site and the source's number is shown.
- **Checks, all passing (`lxx_greek.py`, 0 failures).** (1) publisher counts above; (2) every raw verse placed as the English one is placed is found in order inside the built verse and every built verse is exactly the raw verses placed in it, 0 differ in 28,170; the words of the file outside titles and the built words are 577,381 each (read with regular expressions, not the importer's XML reader); (3) labels recomputed from the raw file equal `labels.json` (4,565); (4) 0 verses with a Latin letter or a digit, 0 not in NFC; (5) Ecclesiastes (12 chapters), Nehemiah (13), Daniel (12), Esther (10), Psalms (150), Jeremiah (52) present; (6) against the English Brenton: all 1,104 Greek chapters are in the English text; 12 have other verse numbers (35 verses only in the English, none only in the Greek), each listed with its cause in `config/verify/lxx_greek.json`; 28,170 verses are in both, 28,158 with the same Greek label and 12 with the label of a lettered verse; Psalms: 150 chapters, 149 with the KJV verse count and 149 with the English Brenton's (Psalm 116 has 18 verses against 19 in both: the Greek prints 115:4 and 4a where the English file numbers 4 and 5); Jeremiah: 52 chapters, all 52 with the English Brenton's verse count and 34 with the KJV's (the 18 shorter chapters are the Greek's own shorter text, as in section 15.1: for example Jeremiah 33 has 13 verses and 39 has 8). Golden verses added for Exodus 20:14, Ecclesiastes 1:1, Nehemiah 1:1, Daniel 1:1, Esther 1:1, Psalm 23:1, Jeremiah 1:1, Sirach 0:1 and Lamentations 1:1.
- **`scripts/verify/duplicates.py`** (candidate `content/original/grcbrent/text.generated.json`, against every loaded Bible): 0 equal verses with any text, best match `arc1911` at 0.0%, verdict distinct. The script stopped on a chapter 0 (Sirach in the English Brenton); it now skips chapter 0 (the only change to it).
- **Source faults, kept as the file has them.** (a) Proverbs 30 and 31:1-9 are not in the file (empty `<c id="30">`; chapter 31 starts at verse 10): the Greek keeps those sayings inside Proverbs 24 (24:22a to 24:22n and the verses after, in the Greek order); the English file has them there and again in chapters 30 and 31:1-9 (the horse-leech verse is English raw 24:35 and 30:15). (b) Verses the Greek Jeremiah does not have are absent (for example 27:1), as in the English Brenton. (c) Esther 1:1 begins with an opening quotation mark (`“ἜΤΟΥΣ`), kept. (d) Nehemiah 1:1 reads `ἤμηνν`; not corrected, not checked against another edition. (e) Lamentations opens with a sentence outside any verse (`ΚΑΙ ἐγένετο μετὰ τὸ αἰχμαλωτισθῆναι ...`): kept in front of Lamentations 1:1 as the English importer does. Titles in `mt`, `is` and `s` elements ("ΣΟΦΙΑ ΣΕΙΡΑΧ", "ΠΡΟΛΟΓΟΣ.") are not verse text and are not kept.
- **Not checked.** The Greek wording against a printed edition of Brenton (no second digital copy with a licence we can use was found; the First1KGreek copy is rejected, and CrossWire's `LXX` is non-commercial); the meaning of each verse against the English (only the numbers and labels are compared, by the identical raw structure); Sirach's chapter 0 on the site (the build holds it as for the English Brenton; a real-browser check). The Greek is not tagged with Strong's numbers or morphology (`tagging: none`).
