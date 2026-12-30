# Tap any word: evaluation and plan

## Phase 1: built 2026-12-16

Press and hold a word in any text (or select it and press Alt+L). A plain tap does what it did before. Settings can turn it off.

- **Order:** the printed dictionaries of the language come first. If they don't list a form, Wiktionary supplies its root and the root is looked up in them. Wiktionary's own definitions appear only when the printed dictionaries have nothing.
- **Definitions:** English, Spanish, Portuguese, German, Russian, Italian, Dutch, Polish, Czech, Japanese, Korean, and Vietnamese use their own Wiktionary. Hebrew, Hungarian, Swedish, Danish, Norwegian, Swahili, Cherokee, Tagalog, and Latin use the English Wiktionary, so their Wiktionary definitions are in English.
- **Code:** `scripts/wiktionary.py` (`fetch`, then `import`), `site/js/core/wordlookup.js`, `site/js/ui/holdlookup.js`.
- **Sources:** the complete Wiktextract lines used are in `sources/wiktionary/` (354 MB). They're too large for git, so only Filebase and the machine that imported them hold them. Don't run `stage.py lock` without that folder, or it drops out of the lock file.

Share of words answered in one Bible chapter per language (up to 250 words):

| Coverage | Languages |
|---|---|
| 95% or more | English, Spanish, Portuguese, German, Russian, Italian, Dutch, Polish, Swedish, Vietnamese, Latin, Tagalog, Norwegian Nynorsk |
| 82% to 93% | Korean, Hungarian, Danish, Norwegian Bokmål, Czech, Japanese |
| 75% | Swahili |
| 32% | Cherokee |

Hebrew and Greek Bible words are answered by Strong's data. Greek outside the Bible: see Phase 2 below. Not yet tried in a real browser.

## 27 more languages: built 2026-12-24

Wiktionary word lists for 27 more languages. French and modern Greek use their own Wiktionary; the other 25 come from the English Wiktionary (pin `english-more` in `config/wiktionary.json`), so their definitions are in English. Croatian and Serbian are read from the Serbo-Croatian entries. Printed dictionaries weren't added.

Share of the first 400 words of John 3 (Luke 3 for Lithuanian) that lead to an entry. It doesn't check that the sense is right.

| Coverage | Languages |
|---|---|
| 85% or more | French, Esperanto, Hindi, Croatian, Ukrainian, Finnish, Serbian, Icelandic, Haitian Creole, Estonian, Chinese, Yoruba, Punjabi, Arabic, Persian, Burmese, Bengali |
| 60% to 84% | Middle English, Greek, Hawaiian, Lithuanian, Slovak, Lingala, Urdu, Cebuano, Twi, Gujarati |

The raw lines are in `sources/wiktionary/` (359 MB for these 27, of which Finnish is 205 MB, mostly inflection tables). Their SHA-256 sums are in `config/wiktionary-raw.sha256` (check with `sha256sum -c`). They aren't in git, so they must be on the machine that runs `stage.py lock`. The app side (letters kept in `fold.js`, Chinese and Burmese word joining) goes into `word_lookup`.

## Phase 2, Greek: built 2026-12-22 (LOOK-01)

Two additions, so that Greek words in Josephus and the Apostolic Fathers have an answer:

- **LSJ.** Liddell-Scott-Jones, *A Greek-English Lexicon* (9th ed., 1940), Perseus digital edition: 116,497 entries (all of the source's `entryFree` elements), its own entry `lsj` in the Word Study group for Greek. `scripts/lsj.py fetch` pins the 27 XML files at one commit of `PerseusDL/lexica` in `sources/lsj/` (SHA-256 in `config/lsj.json`); `scripts/lsj.py import` writes `content/lexicon/lsj/`. The source writes Greek in beta code and the importer converts it to Unicode; the English, the citations and the abbreviations are left as written. The citation links to the Perseus texts are not kept. The words in italics are marked as emphasis.
- **Form to lemma.** The Perseus lexica repository has no morphology data, so the lemma table comes from Wiktionary's Ancient Greek entries (`wiktionary.py fetch grc`, `import grc`): a word list `wiktionary-grc` with 20,437 headwords and 37,871 inflected forms that lead to a headword, for the words that occur in the site's Greek texts. A form is traced to its lemma through this table and the lemma is looked up in LSJ, as for every other language.
- **Folding.** Greek keys lose accents, breathings and capitals, and the three sigmas (σ, ς, ϲ) are one letter (`fold` in `scripts/lang_rules.py` and `site/js/core/fold.js`).
- **Licenses.** LSJ: CC BY-SA 4.0 (the repository's `license.md`, its README and the TEI header of each file agree); credit to the Perseus Digital Library with a link to http://www.perseus.tufts.edu/ and to the repository, `share_alike` set. Wiktionary: CC BY-SA 4.0.
- **Not wired yet.** The tap on Greek text outside the Bible is LOOK-02. These data are ready for it: the word list answers by `wiktionary-grc`, and its lemmas lead into `lsj`.

Share of the Greek words of Josephus (473,559 running words, 55,556 distinct) and the Apostolic Fathers (65,206 running, 12,460 distinct) that lead to an answer, measured by `python3 scripts/verify/lsj.py` (only words written in Greek letters count):

| | Running words | Distinct words |
|---|---|---|
| Before: forms that also occur in the Greek New Testament | 74.7% | 16.4% |
| After: LSJ, directly or through the Wiktionary lemma | 87.3% | 52.2% |
| After: LSJ or an entry of Wiktionary's own | 91.5% | 58.5% |

The rest are mostly inflected forms of names and rare words that Wiktionary has no form entry for. No guessing by suffix was added: the site shows only what a source says.

## Old words of the King James Version

A tap on an old word in the King James Version shows its row of "Words Obsolete or Ambiguous" in the Oxford Helps. The build (`scripts/oldwords.py`) places each row at the verses it names, only where the word stands in the verse: 220 of the 231 rows, at 292 verses. `python3 scripts/oldwords.py` lists the other 11: most are for books outside this text, or name no verse. The table is not changed; four references that the digital copy misread are read correctly for the look-up only (`MISREAD`).

## The evaluation this came from

Request (2026-12-16): in every text, a tapped word opens a dictionary in the text's language, and in works with a Greek or Hebrew side, the reader can also reach the original-language lexicon. This document is a plan only. Nothing here is built.

## Verdict

The tap itself is a small job. The work is in the dictionaries: several languages have none, and word-to-word links between English and Greek exist only for Scripture.

| Part | Effort | Depends on |
|---|---|---|
| Tap a word anywhere | Small | Nothing |
| Good English results | Small | Nothing |
| Spanish, Portuguese, Swedish, Tagalog | Small | Nothing |
| Greek in Josephus and the Apostolic Fathers | Medium to large | A classical Greek lexicon and lemma data |
| French, Italian, German, and other languages | Medium per language | A licensed source |
| English word to Greek word outside Scripture | Not possible from the current sources | A published word alignment |

## What exists today

- Tapping works in Bible texts only. Elsewhere (commentaries, books, sermons, notes, background texts), words are plain text.
- Word dictionaries: English (Webster, Smith, Torrey), Spanish, Portuguese, Swedish, Tagalog, and Hebrew. Greek and Hebrew also have Strong's and the UBS, BDB, Abbott-Smith, and Dodson lexicons.
- No word dictionary for French, Italian, German, Latin, Dutch, Danish, Norwegian, Russian, Polish, Czech, Hungarian, Vietnamese, Swahili, Cherokee, Japanese, or Korean. The site has no French Bible.
- The build traces word forms to headwords only for words that occur in the Bible texts (`scripts/build.py`, `text_forms`). Words that occur only in books would often miss.

## Measured coverage

A rough count on the Josephus and Apostolic Fathers files:

| Text | Dictionary | Running words found | Distinct words found |
|---|---|---|---|
| English | Webster (crude suffix matching) | 96% | 68% |
| Greek | Forms that also occur in the New Testament | 73% | 19% |

Most English misses are likely names, which Smith and ISBE cover in part. The Greek figure shows that New Testament data isn't enough for Josephus.

## Design

- **One tap handler for all text.** Find the word under the pointer (`caretPositionFromPoint`) instead of wrapping every word in an element. Read the language from the nearest `lang` attribute, so each viewer only has to set it.
- **Segmentation.** Use `Intl.Segmenter`, which also handles Japanese and Chinese.
- **The popup.** Show a short definition, the dictionary's name, and a button to open the full entry in Word Study. If no dictionary covers the language, say so.
- **Avoid surprises.** Ignore taps on links and buttons, and drag selections. Add a setting to turn lookup off, and a keyboard equivalent.
- **Offline.** A dictionary works offline only for the pieces already read, unless "Make available offline" is extended to include it.

## English and Greek together

Josephus and the Apostolic Fathers align English and Greek by section, not by word. No source on the site says which Greek word an English word translates, and guessing it would show readers wrong information.

Recommended: offer **Show the Greek** for the current section, side by side. The reader taps a Greek word and gets its lemma and an English definition. In Bible texts with Strong's tagging, the existing popup already makes the direct link.

## Sources to check

None of these licenses or contents are verified yet.

| Need | Candidate |
|---|---|
| Classical Greek definitions | Liddell-Scott-Jones (Perseus) |
| Greek form to lemma | Perseus morphology data, or a lemmatized corpus |
| French | Littré (XMLittré) |
| Latin | Lewis and Short (Perseus) |
| Many modern languages, with inflected forms | Wiktionary extracts (CC BY-SA) |

Wiktionary would solve both definitions and inflected forms for most languages. It's edited by volunteers, not a published reference work, and may include machine-written entries, so whether to use it is your decision.

## Phases

| Phase | Work | Estimate of Claude's working time |
|---|---|---|
| 1 | Tap handler and popup in all viewers; English, Spanish, Portuguese, Swedish, Tagalog, Hebrew; word forms from all texts | 1 to 2 hours |
| 2 | Show the Greek in background texts; LSJ and lemma data | 2 to 3 hours, if sources check out |
| 3 | French, Italian, German, Latin, and others | About 1 hour for each language with a clean source |

Testing on real phones and computers is extra, and only you can do it. Phase 1 needs it most, because tapping behaves differently between browsers.

## Decisions for you

1. Is Wiktionary acceptable as a source?
2. Should a tap look up a word, or a press and hold? A tap is faster but can fire while scrolling.
3. Which languages come first after English?
