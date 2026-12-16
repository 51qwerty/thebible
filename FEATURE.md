# Features

The original request, followed by findings from three role reviews of https://51qwerty.github.io/thebible (2026-12-14). The work plan is in [docs/TODO.md](docs/TODO.md).

**Status checked on 2026-12-15** against the code and a strict build of the merged branch (commit b9f5ec1; see "Where things stand" in [docs/TODO.md](docs/TODO.md)). A ticked item is built, but has not been confirmed in a browser or on a phone. Apart from continuous scrolling, ticked items are not on production yet.

## Original request

- [x] Scroll between chapters and books. **Done**, and live on production.
- [x] Cross references. **Done:** the OpenBible.info set, 341,403 links.
- [x] Commentaries. **Done:** Matthew Henry, Clarke, Spurgeon's *Treasury of David* and Keil & Delitzsch (Old Testament). Whole-commentary search and clickable references are built. Jamieson-Fausset-Brown is **not added**: its source terms need the owner's permission to republish.
  - [x] Matthew Henry, complete (the request said "William Henry")
  - [x] Charles Spurgeon (*Treasury of David*) and others (Clarke, Keil & Delitzsch)
- [x] Sermons. **Done:** all 3,534 Spurgeon sermons from the CC0 repository `lyteword/chspurgeon-sermons`, kept byte for byte in `sources/spurgeon/` and checked against it; 3,518 are indexed by passage, 16 are in the list but unindexed (`content/sermon/spurgeon/unindexed.json`, ambiguous or missing references); search by title, number or passage; "Sermons on this verse" in the verse menu. The source edition is lightly modernised and has no dates or places of preaching; it has not been compared with an original printing.
- [ ] Archaeological evidence. **Waiting on the owner:** scope, a named reviewer, the stance on disputed claims, allowed sources and licences, the entry format, and the sign-off rule (see the questions in the conversation of 2026-12-15).
- [ ] Maps with references back to every passage. **Mostly built, from sourced data only:** 1,311 places (OpenBible geocoding plus Theographic, CC BY-SA 4.0, accepted by the owner), each linked to its verses; the verse menu offers "Places in this verse/chapter" and "Map of this chapter/book"; 356 located Theographic events give Jesus 74 journey segments and Paul's four routes, each tied to its passage; outbound Google Maps and OpenStreetMap links; optional OpenBible region outlines. What we derived is labelled on the map (event-to-event pairing, straight lines, and an order-of-mention path marked "not a verified itinerary"). The 13 hand-drawn tribal areas and the Exodus route were **removed**: no source exists. Records that could not be mapped are listed in `docs/MAPS_UNMAPPED.md`. Not yet seen in a browser.
  - [x] Public-domain base map
  - [x] References for every passage
  - [x] Static route or movement maps (Jesus's movements by event and Paul's four routes, from Theographic; the Exodus has no source)
  - [ ] Google Maps style view of places and areas (for example Naphtali). **Partly done:** outbound links to Google Maps and OpenStreetMap, and OpenBible region outlines; no embedded online map and no sourced tribal territories.
- [ ] Expanded Greek, Hebrew and Aramaic source materials. **Partly done and verified against the raw sources:** the Hebrew was re-imported with morphology and the Greek codes were fixed; the Byzantine Majority Text (7,957 verses, 140,149 words, Strong's and morphology equal word by word); the Brenton Septuagint in English with the Apocrypha (28,230 verses and 746,525 words checked; six mapping errors fixed; Greek verse numbers kept as labels); the SBLGNT apparatus (6,934 notes, a commentary item). Aramaic passages are labelled in the Hebrew. Not done: Textus Receptus, Aramaic word tagging. Brenton unresolved: Exod 36-39 order, the Sirach prologue, and Lev 8, Num 1 and Josh 24 verse divisions.
- [x] View copies of the original source texts. **Done:** page images for every chapter of the Old Testament (Kennicott Bible, Hebrew, estimated matching) and New Testament (Codex Sinaiticus, Greek), plus earlier partial witnesses. The Apocrypha is not covered.
- [ ] Make licensing and provenance easy to understand for each version. **Mostly built:** one rights schema checked by the build, a "What may I do with this?" line per item in the Sources pane, source records for KJV, ASV, WEB, YLT and Darby verified against the upstream files, Strong's credited (Hebrew CC BY 4.0, Greek CC BY-SA). Still open: six items have no `source_url` (the dictionaries calderon, figueiredo, radak, rae1914, swe1917 and manuscripts-elsewhere), `NOTICE.md` has not been regenerated, and how the Strong's credit displays has not been checked.

## About the reviews

The reviewers read the site's files and code; none of them used it in a browser, and the live site could not be reached, so items describe the code as of commit 77c745f. "Confirmed" means run in Node or checked in the data; "read" or "inferred" means from reading the code.

## Lay reader

Traced from the code, not tried in a browser. The live site could not be fetched (DNS failure), so "both" assumes live matches the local `prod` tag (77c745f, same commit as `stage`); "confirmed" means it follows directly from the code, "inferred" means it needs a check on a device.

### Corrections

- [x] P1. On a phone, choosing anything in the Library appears to do nothing: the full-screen Library stays open over the new pane because `open()`, `flash()` and `addToBible()` in `main.js` never remove `lib-open` (only the Library button or Escape does). (both, confirmed) **Done:** opening an item closes the Library and scrolls to the pane.
- [x] P1. Tapping a second word seems to do nothing once Word Study is open, because the `bus.on('word')` handler only opens a missing pane and never scrolls to or expands the existing one, which on a phone sits below a screen-high Bible pane. (both, confirmed; scroll distance inferred) **Done:** the open Word Study pane is scrolled into view.
- [x] P1. Words can only be looked up with a mouse or finger: each is a plain `<span class="w">` with no tabindex or role (`bible.js` `words()`), so keyboard and screen-reader users cannot reach Word Study from the text. (both, confirmed) **Done: one tab stop per chapter, arrow keys, and "Look up a word" in the verse menu.** Not yet tried in a real browser.
- [x] P1. Keyboard focus is invisible on verse numbers, pane icons, Library entries, word-by-word cells and menu items other than by background: their `all: unset` rules in `app.css` come after `:focus-visible` with equal specificity and erase the outline. (both, confirmed from CSS cascade) **Done.** Not yet tried in a real browser.
- [x] P1. A single online visit does not make the site work offline: `sw.js` has no precache and is registered after the page, scripts, data and first chapter have already loaded, so they are not stored until a later load. (both, inferred) **Done: one visit stores the app and the chapter read.** Not yet tried in a real browser.
- [x] P2. Keyboard and screen-reader users get stranded by popups and redraws: the verse menu is appended to the end of `body` without taking focus or closing on Escape, the Library comes after the whole chapter in tab order, and every `lib.draw()` rebuilds the list so focus is lost after opening or collapsing anything. (both, confirmed) **Done.** Not yet tried in a real browser.
- [x] P2. Common ways of typing a passage fail or go wrong: "John 3 16", "1st Corinthians 13", "First John 4", "Revelations 3" and "Song of Songs 2" are rejected, "john316" opens John 21, "Jud 1" opens Judges, and "John 99" silently becomes chapter 21 (`parseRef` run under node). A rejected entry only turns the box border red, with no message or suggestion. (both, confirmed) **Done:** these forms are read, and one that cannot be shows a message. "john316" and "John 99" are now rejected.
- [x] P2. Opening someone's shared link replaces your saved place and pane layout for good, and a browser bookmark of the site freezes the passage in its `#` part, which overrides the saved position on every visit (`main.js` start-up, `persist()`). (both, confirmed) **Done.**
- [x] P2. "A+" does not enlarge Hebrew verse lines (`.line:lang(he){font-size:1.15em}` overrides the `--size` rule) and leaves Word Study, notes, cross references, search results, the Library and verse numbers at the same size, because only a few rules use `--size`. (both, confirmed) **Done.** Not yet tried in a real browser.
- [x] P2. If the data fails to load (for example offline), readers are told to run `python3 scripts/build.py`; show "Could not load, check your connection" with a Retry button instead. (both, confirmed) **Done.** Not yet tried in a real browser.
- [x] P3. "Import" notes is unreachable by keyboard (a `label` around a `hidden` file input), and Settings and Library buttons do not expose `aria-expanded`. (both, confirmed) **Done.**
- [x] P3. "Reset workspace" acts at once with no confirmation or explanation that notes are kept, and Settings shows ordinary visitors build details and an "open stage" link. (both, confirmed) **Done.**
- [x] P3. On phones, form text under 16px is likely to make iOS zoom on focus, verse numbers and cross-reference arrows are very small tap targets, and the pane toolbar probably takes much of the reading screen. (both, inferred) **Built:** 16px fields, larger targets, compact toolbar. Needs a phone check.

### Desired features

- [x] P1. A first-visit start screen with plain choices (read a Gospel, find a passage, follow a plan, make text bigger); today KJV John 1 opens automatically, so the Welcome panel only appears if every pane is closed. (both, confirmed) **Done.**
- [x] P1. A book and chapter picker grouped by Old Testament, New Testament and Apocrypha, with a sentence about each book; now the only ways in are typing (with a flat 86-name suggestion list) or stepping chapter by chapter. (both, confirmed) **Done.**
- [x] P1. Reading plans (whole Bible in a year, Gospels, Psalms, beginner plan) with today's reading, ticks and progress that work offline; nothing exists in the code and `docs/PLAN.md` does not mention plans. (both, confirmed) **Done.** Year, Gospels, Psalms and beginner plans.
- [x] P1. Bookmarks and a "My places" list showing every bookmark, highlight and note with links; highlights and notes can now be seen only by already being in that chapter (`store.notesIn` is unused), and verses with notes carry no mark. (both, confirmed) **Done.**
- [x] P1. "Continue where you left off" that remembers the verse at the top of the screen and recent passages; scrolling currently saves only the chapter (`readTo` sets `v: null`), so long chapters such as Psalm 119 reopen at the top. (both, confirmed) **Done.**
- [x] P2. A recommended plain-English version up front with a one-line reading level for each, and near-duplicates such as "(open-bibles)" and "(Fordham JSON)" hidden; the default is 1611 KJV among many versions named by their file source. (both, confirmed from manifest) **Done.** KJV is the default, changeable in Settings.
- [x] P2. A short plain definition in a small popup at the tapped word, with "Study the Hebrew or Greek" as a second step. (both, confirmed) **Built** (`ui/wordpop.js`, pointer taps only). Needs a phone check.
- [ ] P2. Plain wording and a short help page: replace or explain "pane", "workspace", "layer", "Following the shared passage", "Strong's", "Lexicon", "interlinear" tools, and hide groups that are empty. (both, confirmed) **Mostly built:** help page (now with "Study tools on a phone" and "Without internet") and plainer labels; some screens may still say "pane" (not re-checked).
- [x] P2. "Make available offline" for a chosen version, with download progress, plus a web app manifest and icons. (both, confirmed absent) **Built** (`ui/offline.js`, Settings). Whether the service worker stores the files on a first visit is unverified; needs a phone check.
- [x] P3. A phone layout for study tools as a bottom sheet with a "Back to reading" button, in place of panes stacked under the text. (both, inferred) **Built** (`ui/tools.js`). The phone's own Back button does not close the sheet. Needs a phone check.
- [x] P3. A "Share this verse" button using the phone's share sheet; "Copy link" in the header is hidden on narrow screens and copies the whole workspace rather than a verse. (both, confirmed) **Done.**

## Pastor

All items are against the local source at 77c745f and its built data. The live site and /staging/ could not be fetched (DNS failure), so none is verified live. "Confirmed" means run in Node or checked in the data; "read" means inferred from the code, with no browser.

### Corrections

- [x] On a phone, tapping an item in the Library leaves the full-screen overlay open, so the text or tool opens unseen behind it: nothing removes `lib-open` except the Library button and Escape (main.js:271-276, app.css:132). (Local; read.) **Done:** opening an item closes the Library.
- [x] "Copy verse" in Word by word view copies the Hebrew or Greek when the original was added automatically to an English pane, because `rows.unshift(tokenRow)` makes it `rows[0]` (viewers/bible.js, `buildChapter` and `verseMenu`). (Local; read.) **Done:** it copies the pane's own text.
- [x] Douay-Rheims and both Vulgates keep their own Psalm numbering, so comparing Psalm 23 with KJV shows "The earth is the Lord's" (KJV Psalm 24); Luther 1912 verses are also offset (its 34:18 is not KJV 34:18). Map versification or warn, since a wrong psalm could be read at a bedside. (Local; confirmed in built data.) **Done:** every text is shown under KJV numbers, with its own number beside the verse; the duplicate Vulgate is gone.
- [x] "Add a note" on a verse from a chapter other than the current reference (the next chapter visible while scrolling, or an unlinked pane) opens Notes with no box for that verse, because notes.js shows one only when the verse's chapter equals the shared passage. (Local; read.) **Done.** Not yet tried in a real browser.
- [x] Word study on an untagged text can offer the wrong Greek word: "careful" in KJV Philippians 4:6 yields only phrontizo (G5431), though the verse has merimnao (G3309), and "anxious" there or in Matthew 6:34 yields nothing. When no match is found, list the verse's own original words, and for John 21:15 say which of agapao or phileo stands behind the clicked word. (Local; confirmed by running the matching code.) **Done:** only words in that verse are offered. Not yet tried in a real browser.
- [x] WEB, ASV and YLT show backticks for apostrophes ("Don`t let your heart be troubled", "his wife`s name"), and these go into copied verses; `web-ob` has the correct character. (Local; confirmed in content/bible/web and asv.) **Done:** converted to quote marks during the build.
- [x] Side by side view hides the translation tags and has no column headings (`.mode-cols .tag { display: none }`), so on a small screen or a printout you cannot tell which wording is which. (Local; read.) **Done.**
- [x] Search defaults to "This book" and reports "No matches in KJV." without naming the scope, so a pastor searching "forgive" from John can think the passage is elsewhere or absent. Default to Whole Bible, or state the scope and offer to widen it. (Local; read.) **Done:** whole Bible by default, scope stated. Not yet tried in a real browser.
- [x] Search matches fragments and stops at 300 in canonical order: KJV "war" hits 1,225 verses (toward, reward) and "anger" stops in Jeremiah, never reaching the New Testament. Offer whole-word matching, per-book counts and "show more". (Local; confirmed.) **Done:** "Whole words" option, per-book counts, no 300 cap. Not yet tried in a real browser.
- [x] Search does not normalise apostrophes, so "don't be afraid" finds nothing in BSB (which uses a curly apostrophe) or WEB (backtick). (Local; confirmed.) **Done:** straight and curly apostrophes now match.
- [x] Go to passage silently mishandles common forms: "Jude 5" opens the whole of Jude 1, and "Song of Songs 2", "I Corinthians 13", "First John 4", "Revelations 21", "Matt 5:3-7:29" and "John 3:16, 18" only turn the box red with no message (core/refs.js). (Local; confirmed by running `parseRef`.) **Done:** these forms are read. A list goes to its first reference, and a range into another chapter goes to its start.
- [x] "Copy passage and notes" always uses the first library Bible (KJV), not the translation on screen, and always the whole chapter (viewers/notes.js, `markdown`). (Local; read.) **Done: translation picker and verse range.** Not yet tried in a real browser.
- [x] "Reset workspace" leaves all notes and highlights in the browser and there is no way to erase them, which matters for counseling notes on a shared or church computer. Add "Erase my notes" with a confirmation, and say what Reset keeps. (Local; confirmed in main.js and store.js.) **Done: "Erase my notes".** Not yet tried in a real browser.
- [x] Notes can be lost silently: storage write errors are swallowed (core/store.js) and Import overwrites a newer note for the same verse without asking. Warn on a failed save and merge or prompt on conflicts. (Local; read.) **Done: warns on a failed save; imports merge.** Not yet tried in a real browser.
- [x] Printing has no print stylesheet, so fixed-size scrolling panes would print only their visible part, with the header and library (no `@media print` in app.css). (Local; read.) **Done.**
- [x] If a study pane is already open, tapping another word, "Cross references" or "Add a note" may update it off screen; word taps do not scroll to it at all (main.js, `bus.on('word')`), which on a phone looks like nothing happened. (Local; read.) **Done:** the open pane is scrolled into view.

### Desired features

- [x] Topical "find help" index (grief, anxiety, marriage, forgiveness, fear, despair, illness, death) with curated passages, for example from public-domain Nave's Topical Bible plus the pastor's own lists. Typing "anxiety" or "grief" in the top box does nothing today, and KJV search finds 0 verses for "anxiety", "anxious" or "worry". (Local; confirmed.) **Done.** 30 topics. **Awaiting pastoral review.**
- [x] A sermon and handout builder: collect verses and ranges from any chapter and translation, reorder them, add headings and comments, then print or export to PDF, Word or plain text with attribution. Today only single verses or one whole chapter can be copied. (Local; read.) **Done.** The Word file is HTML saved as .doc.
- [x] Full cross references: the set covers only 6 verses, yet every verse menu offers "Cross references"; the OpenBible.info import is already planned in docs/PLAN.md and should come early. (Local; confirmed.) **Done:** the OpenBible.info set is imported.
- [x] A "My notes" list of every note and highlight, searchable, with a marker on verses that have notes. Now a note is found only by returning to its chapter. (Local; read.) **Done: "My notes" tab; verses with notes are marked.** Not yet tried in a real browser.
- [ ] Privacy for counseling notes: optional passcode encryption, a private category excluded from export and copy, and a plain warning not to record names. (Local; read.) **Partly done:** private notes (left out of copy and export), the warning, and passcode-encrypted backups, with a round-trip test (`scripts/tests/notes_roundtrip.mjs`). Notes in the browser stay unencrypted **by design**, so a forgotten passcode never loses notes; the owner should confirm that choice.
- [x] Offline "download for visits" for chosen translations, with an installable app manifest. (Local; read.) **Built:** per-version download with progress; installable. Needs a phone check.
- [x] Select a verse range and copy or share it (phone share sheet) with its reference and translation, and keep a Share button on phones, where "Copy link" is hidden. (Local; read.) **Done.**
- [x] Automatic backup reminder or dated export files, since notes live in one browser only and some phone browsers clear site storage after long disuse. (Local; read.) **Done.**
- [x] A history or Back control after following a search hit or cross reference; the app uses `history.replaceState`, so the phone's Back button leaves the site. (Local; read.) **Done.**

## Professor / researcher

The live site and /staging/ could not be reached from the review machine (DNS failure), so every item below is about the local code only. "Confirmed" means seen in data built with `scripts/build.py` in a scratch copy, or by running the code; "inferred" means from reading the code.

### Corrections

- [x] P1. Hebrew and English verses are paired by number with no versification map, so re-importing the damaged WLC is not enough: `wlc` Ps 51:1-2 (the title) sits beside KJV 51:1-2, Dan 6:1 is English 5:31, and Joel 3:1 is English 2:28. Interlinear glosses, concordance verse text, word matching and highlights then use the wrong verse; the Vulgate has the same problem with psalm numbers (`vulgate` Ps 22 is "Dominus regit me", English Ps 23). (local, confirmed) **Done:** all texts are converted to KJV numbering during the build.
- [x] P1. Source-tagged English Strong's numbers are badly wrong and the Word Study pane calls them "exact": in `bsb` Gen 1:1 "God" and "earth" are tagged H8064 (heaven) and "In" likewise; `webbe` tags "In" and "and" as H430. `viewers/wordstudy.js` `sourceNote.tagged` should not apply when `tagging` is `source`. (local, confirmed) **Done:** the fault is in the source files. The build now drops tags the original verse does not support, and "exact" is gone. Coverage is much lower (BSB 89% to 35% of words). Owner's decision (2026-12-14): partial tags are acceptable for BSB, BES, PDDPT and VBL, so the filtered ones are kept.
- [x] P1. "Compare original editions" is unusable for Nestle 1904 against SBLGNT: it flags 7,894 of 7,926 shared verses, but only 1,380 differ once punctuation and SBL apparatus signs are removed (`viewers/manuscripts.js` `diff` strips only accents and case). (local, confirmed) **Done:** punctuation, apparatus signs and accents ignored. Not yet tried in a real browser.
- [x] P1. The legacy `vulgate` text has lost many ae/oe ligatures (Gen 1:1 "Deus clum et terram", "hc", "qu"); `clementine` is intact, so replace or remove the duplicate. (local, confirmed) **Done:** removed; `clementine` is the Vulgate.
- [x] P1. The Hebrew text has no qere (Dan 2:4 shows only the unpointed ketiv לעבדיך), no morphology or lemmas, and counts the פ and ס paragraph marks as words; some tokens also keep "/" separators. `sources/morphhb/` has the qere and morphology, so the planned re-import should carry them. (local, confirmed) **Done:** re-imported with morphology and qere, without paragraph marks or "/". The qere shows only on hover, and lemmas are Strong's numbers, not Hebrew words.
- [x] P1. In Nestle 1904 the tense codes are stored as Strong's numbers (John 1:1 ἦν is "G1510 G5707") on 27,898 of 137,779 words, and `G5707` has no lexicon entry, so those words show a number that resolves to "No lexicon entry found". (local, confirmed data; card inferred) **Done:** the codes are no longer stored as Strong's numbers.
- [x] P2. SBLGNT has 2,316 words with no Strong's number, including τις, οὕτως and ἰδού, and shows apparatus signs (⸀ ⸂ ⸃) with no apparatus or legend. In `nestle1904` the shorter ending of Mark appears as "Mark 16:99". (local, confirmed) **Done.** 2,246 of 2,316 filled; signs have a legend.
- [x] P2. Reference entry (`core/refs.js`): "Jude 5", "Obad 3" and "3 John 4" open the whole chapter because the verse is read as a chapter; "Ezk 1", "Jdg 5", "Mrk 1", "I Cor 13", "Song of Songs 2", "Gen 1:1-2:3" and "John 3:16; Rom 5:8" are rejected; "Jud 1" opens Judges. (local, confirmed) **Done:** these forms are read; lists and cross-chapter ranges open at their first verse.
- [x] P2. Licensing display: `wlc` is labeled "Public domain" without the OSHB CC BY 4.0 attribution its tagging requires (`sources/morphhb/LICENSE.md`), and `nestle1904` publishes "verify the license ... before publishing" while `viewers/sources.js` files it under Public domain. That pane omits Strong's, Webster, cross references and places, and says every text comes from a pinned commit although `kjv`, `asv`, `web`, `ylt`, `darby`, `vulgate`, `wlc` and `nestle1904` have no source link or commit. (local, confirmed) **Done.** SBLGNT licence still to be checked by the owner.
- [x] P2. Quoting is unreliable: "Copy link" drops the end of a range (John 3:16-18), "Copy verse" takes one verse of the first row only (Hebrew or Greek when that row was added automatically), and the Notes Markdown export always uses the first Bible in the manifest, not the version being read (`viewers/bible.js`, `viewers/notes.js`, `core/state.js`). (local, inferred) **Partly done:** "Copy verse" takes the pane's own text. "Copy link" still drops the end of a range, copying is one verse at a time, and the notes export uses the first Bible. **Done:** ranges in links and copy. Choosing a range by tapping verses is still open. Not yet tried in a real browser.
- [x] P3. Search covers only the first text in the pane (a Greek word fails when English is listed first), matches substrings with no whole-word option, and stops at 300 hits with no way to see the rest (`viewers/bible.js` `runSearch`). (local, inferred) **Done:** every text in the pane. Not yet tried in a real browser.

### Desired features

- [ ] P1. A versification layer that aligns Hebrew, Greek, Latin and English verses and shows both numbers (e.g. Ps 51:3 [ET 51:1]), used by panes, search, concordance, cross references, notes and links. (local) **Partly done:** panes, search, copy and citations show both numbers; cross-reference lists, notes and links do not. Chapters still differing from the KJV: Danish 4, Czech 6, Swedish 6, Hungarian 27 (`scripts/versify_check.py`). Overrides in `config/verify/versify_overrides.json` each carry their evidence; the Czech and Hungarian ones were spot-checked against the KJV by a model, not by a native reader. Unresolved: most of Job, 2 Cor 13, about 14 Hungarian chapters.
- [x] P1. Parsing in readable words for every original token, with lemma, shown on click or tap rather than raw codes in a hover title (`viewers/bible.js` `.cell`); include Hebrew and Aramaic morphology and mark Aramaic passages. (local) **Done.**
- [ ] P1. Search and concordance by lemma, inflected form and morphology, with proximity and boolean operators. (local) **Mostly built:** lemma, form and morphology search, a second-word condition and proximity, and now `a | b` / `a OR b`. Not done: search across more than one text at once.
- [x] P1. A concordance built for study: total occurrences as well as verses, counts by book and by English rendering, the matched word highlighted in Hebrew/Greek beside the translation, and export to CSV. (local) **Done.** English renderings are estimated.
- [x] P1. Scholarly lexica beside Strong's: BDB, Abbott-Smith or Thayer, and LSJ. Strong's alone is thin and can mislead, e.g. G2316 θεός shows "Definition: figuratively, a magistrate" with "deity" only under "Origin". (local, confirmed) **Done.** BDB (unfinished digitisation), Abbott-Smith and Dodson. No Thayer or LSJ.
- [x] P1. Replace the six-verse cross-reference sample with the full OpenBible set and show incoming links and OT quotations in the NT. (local, confirmed) **Built:** full set, "Cited by" from a per-book index, and probable OT quotations (174 NT verses guessed from shared KJV wording). Measured against the public-domain Bible Quotation Database the guess is 63.3% precise and finds 13.3% of the pairs (74.1% and 24.3% by NT verse); the pane labels it "probable only". The owner may prefer to hide it. The compressed index files are unverified in a browser.
- [ ] P2. Variant information: the SBLGNT apparatus behind the ⸀ ⸂ signs, notes on major variants, and a word-level comparison of any two or more texts over a range of verses. (local) **Partly done:** the SBLGNT apparatus is built as a commentary item (6,934 notes, CC BY 4.0, per verse, not tied to each sign); notes on Mark 16:9-20, John 7:53-8:11, John 5:3b-4 and 1 John 5:7-8 are in the verse menu, in our own wording, **not yet checked by a second reader**. Not done: word-level comparison.
- [x] P2. A citation tool: copy a passage or lexicon entry in SBL or Chicago style with edition, editor, year, license, data version and stable URL, for single verses or ranges, in any or all open texts. (local) **Done.** Not checked against the style manuals.
- [ ] P2. A list of all notes and highlights with search and Markdown or Word export, plus notes on a verse range or single word and tags. (local, confirmed by reading) **Mostly built:** "My places" lists and searches everything; #tags with a filter; "Export shown notes" as Markdown or Word-openable .doc, both leaving out private notes. Not done: notes stored against a verse range or a single word (needs a change to the note key in `store.js`).
- [ ] P2. Keep what the converter drops and scholars need: translators' footnotes, KJV italics, psalm superscriptions (KJV Ps 3:1 has none), headings and paragraphing. (local, confirmed) **Partly done:** footnotes, headings, titles and italics for USFX and OSIS sources.
- [x] P3. Copy or export the interlinear (original, transliteration, parsing, gloss) as a table for handouts and papers. (local) **Done.**

## Second review round (2026-12-14)

Full reports: [professor](docs/reviews/professor.md), [pastor](docs/reviews/pastor.md), [lay reader](docs/reviews/layman.md). No reviewer used a real browser, so layout, touch and printing are unchecked. They reviewed before the fixes marked done below.

### 1. Wrong text on screen (affects the live site)

- [x] "dummy verses inserted by amos" showed as Scripture in WEB and all three ASVs. **Done:** the three WEB verses are omitted as in the other WEB edition; ASV 1 Sam 17:20 is restored from CrossWire; the build now rejects the phrase.
- [x] `darby` was shifted (six stray gaps, blank verses, and a wrong numbering setting). **Done:** it now matches `darby-ob` verse for verse.
- [x] The converter chose numbering per book and moved verses that were right. **Done:** it now decides per group of linked chapters.
- [x] Greek 2 Cor 13:14 was missing and 13:13 mispaired. **Done**, also for translations with 13 verses (their 13:13 shows a dash; the greeting is in verse 12).
- [x] Broken Riveduta apostrophes, Swedish `<b>` tags, stray codes in `osen`, `oses`, `swahili`, and Károli `õ`/`û`. **Done.**
- [x] Text check in the build: placeholder, markup and control characters are rejected.
- [x] Psalm headings stuck to the previous psalm in the ASVs and WEB. **Done:** moved to their own psalm, as are the Psalm 119 letter headings.

### 2. Doctrine and pastoral care (owner's decisions)

- [x] Clarke's caveat on the eternal Sonship was only a hover tooltip. **Done:** printed at the top of his pane. (All three)
- [x] Spanish `vbl`: **owner decided to keep it** (2026-12-14). Background in [the review](docs/reviews/adventist.md).
- [x] A "Find help" page (anxiety, grief, despair, guilt, fear, illness) with reviewed passages; Torrey's lists are study lists, not pastoral care. (Pastor, lay reader) **Done.** **Awaiting pastoral review.**
- [x] Say in the pane that Torrey states one position on some disputed matters (for example divorce). (Pastor) **Done.**

### 3. Using the study tools

- [x] A word tap replaced the open Torrey or Smith entry. **Done.**
- [x] Verse ranges in topics went to the first verse only. **Done** for ranges within a chapter.
- [x] Topic entries and Clarke showed no credit. **Done.**
- [x] Clarke's manuscript symbols were read as italics; one Smith reference pointed to the wrong book; Torrey lines broke mid-sentence. **Done.**
- [x] "Commentary" on a verse opens that verse's comment. **Done:** inside a long section it starts at the first paragraph citing the verse (72% of such verses in Henry); otherwise it says which section holds it.
- [x] A reference tapped in Word Study, Cross references or the map shows the Bible pane, with a "Back to …" button. **Done.** Not yet tried on a real phone. The phone's own Back button still leaves the site.
- [x] "worry", "anxiety" and "grief" find nothing in the top box, KJV search or Torrey. OpenBible.info topic votes (CC BY 4.0) would help; review the lists first. (All three) **Done.** Through Find Help.
- [x] Give topics and dictionaries their own Library group; list them in Sources. (Pastor, lay reader) **Done.**
- [x] "Webster's 1828" is a later Webster: rename it or replace it. (Professor, pastor) **Done.** Renamed "Webster's Dictionary".
- [x] Kennicott captions are more precise than the estimate: one Psalms page was a psalm out. Add reference points for every Psalms page. (Professor) **Done.** No Hebrew reader has checked the readings.
- [x] Copied citations of renumbered editions use KJV numbers. (Professor) **Done.**
- [x] Smith: separate same-named entries; some references are wrong in the source (Gen 14:13 given as 4:13, and others). (Professor) **Done.** 73 references corrected; others may remain.
- [x] Make Clarke's coded references clickable. (Professor) **Done.**
- [x] Still open from round one: verse sharing and handouts, search scope and limits, notes safety, printing, keyboard access, offline use, a first-visit screen. **Done.** See the items above.

### 4. Resources suggested

Check each licence before adding. Staging and production together are already near 780 MB of the 1 GB limit.

| Resource | Suggested by | Note |
|---|---|---|
| Nicene and Athanasian creeds, then Westminster or 1689 confessions | Pastor | Small; the site's own doctrinal yardstick |
| SBLGNT apparatus; Byzantine Majority Text | Professor | Gives meaning to the signs on screen and a second Greek text |
| Abbott-Smith, Brown-Driver-Briggs, Dodson lexicons | Professor | Better than Strong's glosses; small |
| OpenBible.info topic votes and place data | Lay reader, professor | CC BY 4.0 |
| Daily Light; a reading plan | Pastor, lay reader | Daily Light is Scripture only |
| Tyndale Open Study Notes | Lay reader | Plain modern notes; CC BY-SA, unverified |
