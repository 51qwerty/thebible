# Review: professor / researcher

2026-12-14. Reviewed the working tree on `add_commentaries`, including the uncommitted Torrey, Smith and Clarke work. `python3 scripts/build.py --strict` passes (7,063 files, 375.5 MB). `content/commentary/treasury-of-david/` appeared while I was reviewing; it is **not** covered here or in the size figure.

**Method and limits.** I read the code, searched the built data, ran some site modules in Node, viewed 6 Kennicott and 2 Sinaiticus page images, and fetched a few files from staging and production. No browser was used, so layout, rendering, popups and phone behaviour are unseen. "Confirmed" means run or seen in data; "read" means inferred from code.

## 1. Earlier findings

### Corrections

| Earlier finding | Status now |
|---|---|
| P1 versification: Hebrew and English paired by number | **Partly fixed.** WLC and the Vulgate line up in the cases tried (Ps 51, Dan 5:31, Joel 2:28, Mal 4:6). The converter now breaks other texts that were already right (new problem 3). |
| P1 source Strong's tags called "exact" | **Open** (confirmed). BSB Gen 1:1 "God" = H8064 ("heaven"); WEBBE "In" and "and" = H430. `wordstudy.js:8` still says the link is exact. In BSB only 82% of tagged "God" words carry a God or Lord number (WEBBE 97%, DRA 89%, BES 99%). |
| P1 compare editions unusable | **Open** (confirmed): 7,892 of 7,924 shared verses flagged; 1,379 differ once punctuation and signs are removed (`manuscripts.js:7`). |
| P1 damaged `vulgate` | **Fixed.** |
| P1 no qere or morphology in Hebrew | **Fixed**; qere and parsing still only as raw codes in a hover title (`bible.js:205`). |
| P1 tense codes stored as Strong's numbers | **Fixed** (the strict build checks it). |
| P2 SBLGNT numbers, signs, Mark 16:99 | **Open** (confirmed): 2,316 words with no number; ⸀ ⸂ signs with no legend; Nestle's shorter ending is still "Mark 16:99". |
| P2 reference entry | **Fixed** (confirmed by running `parseRef`). |
| P2 licensing display | **Partly fixed.** `wlc` and `nestle1904` are right. `kjv`, `asv`, `web`, `ylt`, `darby` still have no source link while `sources.js:53` says every text comes from a pinned commit; the pane lists only Bible texts (`sources.js:13`); the Greek Strong's file says CC BY-SA but `meta.json` says public domain. |
| P2 quoting | **Partly fixed.** Range end is still dropped from links (`state.js:18`), copy is one verse, notes export uses the first Bible (`notes.js:17`). |
| P3 search | **Open** (read, `bible.js:303`). |

### Desired features

- **Partly:** versification layer (see problem 3); full cross references (no incoming links, no OT-quotation marking).
- **Open:** readable parsing on tap and Aramaic marking; lemma and morphology search; study concordance; scholarly lexica (G2316 θεός still opens with "figuratively, a magistrate"; Smith and Torrey are not lexica); variant information and apparatus; citation tool; notes list; footnotes, KJV italics and psalm superscriptions; interlinear export.

## 2. New problems, most severe first

### Critical: the Bible text on screen is wrong

**1. Placeholder text shown as Scripture** (confirmed in data, on staging and on production).
The words `dummy verses inserted by amos` appear as:
- WEB: Luke 17:36, Acts 8:37, Acts 15:34 (`content/bible/web/text.json:133612`, `:141432`).
- ASV, all three editions (`asv`, `asv-ob`, `asv-fr`): **1 Samuel 17:20**. This is a real verse ("And David rose up early in the morning..."), so Scripture is missing, not just an omitted variant.

**2. `darby` (the main "Darby Bible") is shifted** (confirmed). Its text is already in English numbering, but `content/bible/darby/meta.json` says `"versification":"org"`.
- 1 Chronicles 6:1-15 show nothing, "The sons of Levi: Gershom..." appears at 6:16 labelled 6:1, and the last verses are merged into earlier ones.
- In 56 psalms the title heuristic (`versify.py:134`) is set off by an empty trailing verse. Ps 3:2 shows the KJV 3:3 text ("But thou, Jehovah, art a shield"), and Ps 51:2 shows KJV 51:4. Seen on staging and production for Ps 3.
- `darby-ob` and `darby-fr` are right.

**3. The versification converter moves verses that were already correct** (confirmed). `versify.py:183-187` picks one scheme per **book** by comparing only the highest verse number per chapter (`_mismatches`, line 156), then applies it to every chapter.

| Text | Seen |
|---|---|
| Károli | Isa 9:1 empty; 9:6 shows KJV 9:5, so "For unto us a child is born" is on the wrong verse |
| Statenvertaling | Isa 64:1 empty; 64:2 shows KJV 64:1 |
| Luther 1912 (both) | 1 Chr 12 shifted by one from about verse 5; 12:40 absent |
| Danish | Dan 4:1-3 empty; 4:4 holds KJV 4:1 |

A script (chapters whose source verse count already equals the KJV count but had verses moved) also flags `karoli`, `bkr`, `danish`, `swedish` in 1 Sam 21, Dan 6, Isa 9, Hos 2, Josh 21 or Song 7. Some flagged Greek and Vulgate cases are legitimate (omitted verses, psalm titles), so each needs a look. Highlights, notes, cross references and commentary attach to the wrong words in affected places.

**4. 2 Corinthians 13:14 is missing and 13:13 is mispaired in the Greek** (confirmed). Nestle and SBLGNT show the grace benediction at 13:13, beside KJV "All the saints salute you", and 13:14 is empty. Many translations also lack 13:14; it needs an explicit split and mapping.

**5. Markup and encoding damage** (confirmed in built data; staging checked for the first two).
- `riveduta`: 18,639 verses contain the control character U+0092 where an apostrophe belongs (`re d\x92Israele`), a cp1252 decoding error. 26 psalm titles also keep a stray `}`.
- `swedish`: 61 verses show literal `<b>Eva</b>` tags.
- `osen` (11), `oses` (1): literal `<f>`, `<note>`, `ᵃ`. `swahili` (6): USFM codes such as `\ior`.
- NOTICE.md says texts are converted "without changing its wording (markup ... dropped)".

`build.py --strict` passes all of problems 1-5.

### High: claims that cannot be trusted

**6. "Webster's Dictionary (1828)" is a much later Webster** (confirmed): it defines telephone, photography, dynamo, aeroplane and bacteria. The description "close to the English of the KJV" is wrong with it. This was on the to-do list and is still live.

**7. Clarke's textual sigla are eaten by the italics rule** (confirmed by running the expression). `commentary.js:6` treats `*...*` as emphasis, but Clarke uses `*` for a manuscript's first hand. At 1 Cor 6:20 "ABC\*D\*EFG" displays as "ABC", italic D, "EFG". Also Gal 4:14, Col 3:15, 2 Thess 3:16, Heb 9:14, Gen 9:6. Commentary from SWORD has no italic markers at all, so emphasis should be parsed only where the importer put it.

**8. Clarke's doctrinal caveat is effectively invisible** (read). The note that he rejected the eternal Sonship is in `meta.json`, but `description` is shown only as a hover tooltip in the Library (`library.js:34`). There is no hover on phones, and `commentary.js` never prints it. The attribution (Wikisource, CrossWire) is not shown in the pane either. Show both at the top of the pane. Whether Clarke belongs under the Nicene constraint at all is the owner's decision; if he stays, the notice must be visible. CrossWire's own note says the module's source text is lost and Wikisource says its source document is unknown, so label the transcription "unverified".

**9. Dictionary panes give no license or attribution** (read, `wordstudy.js:152`): only the work's name. Smith and Torrey also need a date and edition line.

**10. Smith has wrong references** (confirmed in the module, so upstream errors; check against a page scan).

| Entry | Given | Should be |
|---|---|---|
| Hebrew | Gen 4:13 | Gen 14:13 |
| Shinar | Gen 11:3 | Gen 11:2 |
| Husks | Luke 16:16 | Luke 15:16 |
| Tabbath | Judg 7:25 | Judg 7:22 |
| Rephah | 1 Chr 7:26 | 1 Chr 7:25 |

I found these in a sample of 25 from 282 name entries (of 3,409) where no linked verse mentions the headword. That is not an error rate, but a systematic check is warranted. All links are now clickable, which makes them look verified.

**11. Converter bug** (confirmed): Smith "Syntyche" says "Philemon 4:2,3" (source typo for Philippians) and `sword.py:188` links it to **Philemon 1:3**, because `_ref` takes the first part that happens to resolve. An out-of-range first part should leave the whole reference unlinked. "Macedonia" has a similar case.

### Medium

**12. Smith entry presentation** (confirmed). 72 headwords have several articles (Adam 3, Baal 3, Jesus 2) that run together with no numbering or divider. Title-casing gives "Alexander Iii", "Seleucus Iv". Smith's Ussher-style dates ("B.C. 1573") and 19th-century site identifications appear with no caveat.

**13. Torrey layout** (confirmed). 269 headings or points break mid-sentence because source line wraps are kept (`sword.py:185`: "Father, Son, and Holy / Spirit"). The list markers show literally as `- ` and `. `. Range references link only to the first verse.

**14. Clarke's 32,490 coded references are discarded** (confirmed). The module tags them `<reference osisRef="Gen.12.6">`; `sword.py:209` strips the tag. Keeping them is cheap and makes them clickable.

**15. Kennicott captions state verses more precisely than they are known** (confirmed, 6 non-anchor pages; my reading of the Hebrew, not a specialist's).

| Folio | Caption ("about") | Page actually has |
|---|---|---|
| 403r | Ruth 1:1 to 2:3 | Ruth 1:1 to 2:3 |
| 11r | Gen 3:23 to 5:3 | Gen 3:22 to 5:1 |
| 239v | Isa 52:9 to 54:10 | Isa 52:8 to 54:10 |
| 304v | Amos 9:1 to Obad 1:10 | Amos 9:1 to Obad 1:8 |
| 378r | Ps 119:145 to 122:2 | Ps 119:145 to 121:8 |
| 356v | Ps 23:3 to 27:1 | **Ps 24:1 to 26:12** |

The chapter sought was still offered in each case tried, which is the good news. Say "about Psalms 23-27", or add read anchors for every Psalms page (the marginal psalm numbers make this quick). The Sinaiticus captions checked (folios 248r, 291r) were exact.

**16. Copied citations use KJV numbers for renumbered editions** (read, `bible.js:263`). Copying Vulgate Psalm 22:1 yields "Psalm 23:1 (VUL)", and Hebrew Joel 3:1 yields "Joel 2:28 (WLC)". A scholar would cite these wrongly. Add the native number: "Ps 23:1 (VUL 22:1)".

**What checked out.** Cross references are vote-ordered and sensible in the samples (Gen 1:1, Isa 53:5, John 1:1, 3:16, 10:30, Matt 1:23). Clarke covers all 66 books and the sampled verses sit under the right references; 1 John 5:7 and Luke 1:35 are intact, with Greek and Hebrew preserved. Torrey has no missing targets. Washington still lacks John 15 and 17, as documented.

## 3. Improvements

1. **Add a text integrity gate to `build.py --strict`:** reject placeholder strings, `<...>`, `\` codes, C0/C1 characters and empty strings; compare each text's missing verses with an explicit per-text allow-list of textual omissions; test anchor verses in every versified text (Ps 3:2, Ps 51:4, Isa 9:6, Isa 64:1, Dan 4:1, 1 Chr 6:1, 2 Cor 13:14, John 3:16).
2. **Choose versification per chapter**, leave a chapter alone when it already matches, ignore trailing empty verses, and record explicit per-text overrides. Remove `"versification":"org"` from `darby`.
3. **Fix the data:** WEB omissions as `null`; restore ASV 1 Sam 17:20; decode Riveduta as cp1252; strip tags. Consider dropping the duplicate editions (`web` in favour of `web-ob`; one ASV, one Darby): fewer errors and less space.
4. **Errata layer:** `content/.../errata.json` applied at build and listed in the Sources pane, so upstream errors (Smith) are corrected openly.
5. **One provenance record per item,** shown on every pane: edition, year, digital transcription, licence, and "verified against print: yes/no". Include dictionaries, commentaries, cross references, maps and manuscripts.
6. Downgrade the Word Study wording for `tagging: "source"` texts to the "strong hint" text, and check each tag against the original verse before presenting it.
7. A short legend for ⸀ ⸂ ⸃, or hide them until the apparatus is added.
8. **Size:** 375.5 MB becomes about 751 MB for production plus staging, leaving about 125 MB per environment. Re-check the COMMENTARIES.md first batch (63 MB) against this.

## 4. Resources to add

Licences below were read from the repository's own README or licence file today, unless marked otherwise. I did not audit the data itself.

| Resource | Why | Where | Licence |
|---|---|---|---|
| SBLGNT apparatus | Gives meaning to the signs already on screen | github.com/Faithlife/SBLGNT, `data/sblgntapp` | CC BY 4.0 |
| Abbott-Smith Greek lexicon | A real NT lexicon beside Strong's; small | github.com/translatable-exegetical-tools/Abbott-Smith | Public domain |
| Brown-Driver-Briggs | Standard older Hebrew and Aramaic lexicon | github.com/openscriptures/HebrewLexicon, `BrownDriverBriggs.xml`, `LexicalIndex.xml` | Text public domain; markup CC BY 4.0 |
| Dodson Greek lexicon | Short, clear glosses | github.com/biblicalhumanities/Dodson-Greek-Lexicon | Public domain |
| STEPBible TBESG, TBESH, LSJ | Corrected brief glosses; LSJ for classical usage | github.com/STEPBible/STEPBible-Data, `Lexicons/` | CC BY 4.0 (LSJ is large: check size) |
| Byzantine Majority Text | A second Greek text, so comparison shows real variants | github.com/byztxt/byzantine-majority-text | Public domain |
| OpenBible geocoding | Places for every passage, with confidence | github.com/openbibleinfo/Bible-Geocoding-Data | CC BY 4.0; it includes some OpenStreetMap data (ODbL) and per-image licences, so take only what is needed |
| MACULA Greek and Hebrew | Lemma, syntax and morphology search | github.com/Clear-Bible/macula-greek (and macula-hebrew) | CC BY 4.0 for Greek, with listed component datasets; Hebrew not checked |
| Corrected ASV; Brenton Septuagint | Replace the damaged ASV; give the OT a Greek witness | ebible.org (`eng-asv`, `eng-Brenton`) | Public domain per general knowledge. **Not verified:** ebible.org was unreachable |

All of these are compatible with the Nicene constraint as data or older reference works. LSJ and BDB are critical scholarship, not confessional works, which is worth one sentence in their descriptions.

## Suggested order

Problems 1-5 first (1 and 2 are confirmed on production), with the integrity gate so they cannot return; then 6-9 (labels and notices, all small); then 10-16.
