# Content review: professor of biblical studies

2026-12-16. Reviewed the working tree (`phasec_hostingandcontent`, which contains `dictionaries_and_supportingdocs`).

**Limits.** The staging site did not resolve, and I used no browser or external source. Layout and behaviour are unseen. "Repo" licences are as recorded in this repository; I did not check them upstream. All others are **unverified** and come from general knowledge.

## Fix before adding more

1. **False statement in compare view.** The sign legend says the apparatus "is not included on this site" (`site/js/viewers/manuscripts.js:139`), but the SBLGNT apparatus is built as a commentary. Link to it. Line 70 also suggests adding a Byzantine text, which is installed.
2. **Variant notes claim more authority than shown.** `variants.json` says its facts are those in NA28, UBS, and Metzger, and that no second reader has checked them. Confirm each fact against the books, or remove the attribution. For 1 John 5:7-8, "from which the KJV was translated" should say which printed Greek texts.
3. **Probable OT quotations are unreliable.** The repo's own measure is 63% pair precision and 13% recall (`DATA_VERIFICATION.md` 15.5). Replace the list (idea 1) or hide it.
4. **Maps look more certain than the data.** 493 of 1,311 places are marked uncertain, yet each shows one proposal. The Jesus "route" draws lines between events in text order, which readers can take for travel. See idea 3.
5. **KJV provenance contradicts itself:** "the 1611 English Bible in its standard 1769 form" beside "Which printed edition it follows is not stated". Collate sample verses against a 1769 witness, or say "edition not verified".
6. **Known gaps to show in the pane, not only in documents:** BDB is unfinished (stated); Brenton Exodus 36-39 keeps Greek numbering, so side-by-side verses can mismatch; some Hungarian and Job numbering is unresolved; Kennicott page readings have had no Hebrew reader.
7. **English Strong's tags are partial and source-supplied** (BSB about 35% of words). Keep the warning, and never present counts from them as a concordance of the original.

## Content ideas, ranked

| # | Add | Question it answers | Candidate source and licence | Accuracy caveat |
|---|---|---|---|---|
| 1 | Curated OT-in-NT quotation list, with quotation and allusion kept apart | What does the NT author cite, and in which form? | `spookylukey/bible-quotation-database`; public domain (repo audit, 15.5) | Compilers disagree on allusions. English numbering differs from LXX numbering. |
| 2 | Variant notes for about 40 major places, OT included (Matt 6:13, Luke 22:43-44, Acts 8:37, 1 Tim 3:16, Deut 32:8, 1 Sam 10:27, Ps 22:16, Isa 53:11) | Why do Bibles differ here? | Own summaries from the installed SBLGNT apparatus (CC BY 4.0, repo), BHS-class apparatuses, and facsimiles | Needs a named second reader. The SBLGNT apparatus compares printed editions, not manuscripts. |
| 3 | All proposed identifications for each place, with scores | How sure is this site, and what are the alternatives? | OpenBible geocoding, already in `sources/places` (CC BY 4.0, repo). 748 of 1,342 records have more than one. | A score summarises published opinion; it is not archaeological proof. |
| 4 | Ancient inscriptions and texts linked to passages: Merneptah, Mesha, Tel Dan, Siloam, Kurkh, Taylor Prism, Cyrus Cylinder, Pilate stone | What outside evidence touches this passage? | Own entries citing the first publication; older public-domain translations; museum images (terms unverified, often non-commercial) | Waits for the owner's archaeology decisions. State what each item does **not** show and where scholars disagree. Never copy ANET. |
| 5 | Greek Septuagint (Swete) beside Brenton | What Greek did the NT writers and early church read? | First1KGreek or another Swete transcription (CC BY-SA, unverified). Avoid Rahlfs-Hanhart. | Swete follows mainly Codex Vaticanus. Check OCR quality; Brenton's base text differs. |
| 6 | Parallel passages in columns (Synoptics; Samuel-Kings and Chronicles) | What does each account add, omit, or reword? | A public-domain harmony such as Robertson (1922), transcribed and checked (unverified) | A harmony makes editorial decisions. Name it, and do not merge the accounts. |
| 7 | Second Temple and early Christian background: Josephus, 1 Enoch, Apostolic Fathers, linked by passage | What did Jude quote? Who else mentions Herod, John, or James? | Whiston's Josephus, Charles's Enoch (1913), Lightfoot's Fathers: public domain (unverified for the digital files) | Label as not Scripture. Flag interpolation in Josephus, *Antiquities* 18.63-64. Whiston is dated. |
| 8 | Proper-name disambiguation | Which Mary, James, or Herod is this? | STEPBible TIPNR (CC BY 4.0, unverified) | Some identifications are disputed (James the brother of Jesus, the Marys). |
| 9 | Textus Receptus (Scrivener or Stephanus) | Why does the KJV read this? | `byztxt` organisation (public domain, unverified) | Printed TR editions differ. Name the edition. |
| 10 | Book introductions: date, authorship, setting, outline | Who wrote this, when, and how is that known? | Own short entries; Easton (1897, CrossWire, public domain per `DICTIONARIES.md`) as a labelled older view | Show traditional and critical positions with their reasons. A 1897 work alone would mislead. |
| 11 | Reference grammars linked from parsing: Gesenius-Kautzsch-Cowley and Robertson | What does this stem or tense mean? | Wikisource or scans (public domain works; digital quality unverified) | Both predate major advances (Ugaritic, verbal aspect). Say so. |
| 12 | Aramaic witness: Targum Onkelos and Jonathan | How was the Hebrew read in synagogues? | Sefaria (licence differs by version; check each) | Targums paraphrase; dates are debated. |
| 13 | Dead Sea Scrolls biblical readings, as notes first | How old is the Hebrew text behind our Bibles? | ETCBC `dss` (believed non-commercial, unverified) | Fragmentary. Mark reconstructed letters. Licence may rule it out. |
| 14 | Measures, money, and calendar with verse links | How much is a talent? When is the month Nisan? | Own tables with citations | Modern equivalents are approximate; give ranges. |
| 15 | Versification and canon guide | Why do numbers and book lists differ? | Own text from the installed mapping tables | State each tradition's canon neutrally. |

**Suggested order:** fixes 1-5, then ideas 1-3 (data mostly in hand and small), then the owner's archaeology answers for idea 4.
