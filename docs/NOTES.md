# Translators' notes and study notes

`scripts/studynotes.py` fetches the pinned upstream files into `sources/` and converts them into `content/notes/`. The pins are in `config/notes.json`. Wording is never changed.

```bash
python3 scripts/studynotes.py fetch    # download the pinned commits
python3 scripts/studynotes.py import   # convert, no network
python3 scripts/verify/notes.py        # compare content/ with sources/ (also run by every build)
```

## What is included

| Work | Licence, and where it was read | Source and pin | Size |
|---|---|---|---|
| unfoldingWord® Translation Notes, version 83 | CC BY-SA 4.0: `LICENSE.md` and `manifest.yaml` of the repository | `richmahn/en_tn` at `916ee909` (tag `v83.1`, 2024-08-05) | 97,037 notes, 66 books |
| unfoldingWord® Translation Academy, version 14 | CC BY-SA 4.0: `LICENSE.md` and `manifest.yaml` | `richmahn/en_ta` at `5a714ee1` (2020-10-15) | 233 articles |
| Biblica Study Notes, Book Introductions and Key Terms (English), version 1.1.2 | CC BY-SA 4.0, © 2023 Biblica Inc.: `eng/metadata.json` and the README of each repository | `BibleAquifer/BiblicaStudyNotes` at `1a4501d9`, `…BookIntros` at `f1e56e24`, `…KeyTerms` at `0252088a` | 751 notes, 66 introductions, 551 terms |
| Tyndale Open Study Notes, release 1.25 | CC BY-SA 4.0: the publisher's `_README.txt`, kept in `sources/tyndale-notes-xml/` | Text: `Proskomma/en-x-bcvnotes-New_testament_tyndale_study-notes` at `036393fc` (all 66 books despite the name) | 16,923 notes |

The unfoldingWord licence lets you redistribute the unmodified work with the trademark. If you change the wording, remove the trademark and say what you changed.

## Why these copies

- **No AI-written notes.** unfoldingWord's current `master` has AI-generated notes for many chapters (commit messages such as "AI TN for EZK 46"). The first such commit found is dated 2025-01-18, so the last tagged release before it is used. Don't move the pin past that date without the owner's decision.
- **Which mirror.** `git.door43.org` couldn't be reached from the build environment. The pinned commit is in two GitHub copies (`richmahn/en_tn` and `ding0t/en_tn`); it wasn't compared with door43.org.
- **Tyndale.** `tyndaleopenresources.com` couldn't be reached either. Proskomma's table has the text unchanged but no verse ranges or licence file. The publisher's XML is taken from `Freely-Given-org/OET_TyndaleOpenResources`, which inserted names into it (such as "Israel/Yisrael"). The importer uses the XML only for verse ranges and link targets, and requires every note to equal the XML's text apart from the insertions listed in that project's `adaptation_log.tsv`. All 16,923 match.

## Biblica (OB-02, OB-03)

The files are read from the pinned commits, not the release zips. The introductions show at chapter 1 with the notes; the key terms are the **Biblica Bible Dictionary** in Word Study, and a term named in a note opens in the notes pane. Every one of the 751, 66 and 551 items has the same words as its source (`scripts/verify/notes.py`). Terms named inside a term's own text show as plain words. The other languages aren't included: they say they were "adapted" by Mission Mutual, not how.

## How it is shown

- **Library:** the section *Study and Translation Notes*.
- **Verse menu:** *Translators' notes* and *Study notes*.
- A note that points to an Academy article has a **More on this** link.
- Verse numbers are the site's English (KJV) ones. Notes on 3 John 15 show at verse 14, and on Revelation 12:18 at 13:1.
- Links to works that aren't on the site (unfoldingWord Translation Words) show as plain words. A few broken links in the source do too.

- **A tapped word:** the note on the phrase that the word belongs to shows with the word (`site/js/ui/phrasenotes.js`): folded in the small popup, open in Word Study. `site/js/core/phrases.js` looks for the words a note quotes in the open Hebrew or Greek text, and picks the kinds of note that are shown there (figures of speech, idioms, links between clauses, pronouns). An English word is first matched to the original by computer, and the note says so. A note that quotes English instead of Hebrew is offered for the whole verse only.

## Faults in the source, kept as they are

- One row of Genesis lacks a tab; its occurrence number and note are split apart.
- One row of Leviticus has no reference. It is listed with the book introduction as a note with no verse.
- Some support-article names are misspelled, so those notes have no **More on this** link.
- The Academy is older than the notes (2020 against 2024), so a few articles the notes name aren't in it.

## Not included

| Work | Reason |
|---|---|
| Aquifer Open Study Notes (Mission Mutual) | A reworded adaptation of Tyndale's notes, not Tyndale's text; how it was reworded isn't stated. |
| Bible Aquifer's copy of the unfoldingWord notes | Built on release 93, after AI-generated notes began. |
| unfoldingWord Translation Questions and Translation Words | No copy from before the AI-generated work was reached. |
| SIL Open Translator's Notes (36 books) | CC BY-SA 4.0 according to Bible Aquifer's metadata only; SIL's own statement (opentn.bible) wasn't reachable. |

## Tyndale's official downloads (2026-12-24)

`scripts/tyndale.py` reads the two zips from tyndaleopenresources.com, kept unchanged in `sources/tyndale/` and pinned by SHA-256. License: CC BY-SA 4.0 (the download page and the `_README.txt` in the dictionary zip).

| Item | What | Count |
|---|---|---|
| `tyndale-dictionary` (Word Study) | Tyndale Open Bible Dictionary, with its text boxes and charts inside the articles | 6,010 articles, 131 boxes and charts |
| `tyndale-articles` (Study and Translation Notes) | book introductions and summaries, themes, profiles | 66 + 66, 299, 124 |

`scripts/verify/tyndale.py` compares each entry's characters, in order, with the source (white space, letter case and the site's marks aside). Left out: the maps (PDF drawings), the picture captions (Tyndale cannot share the pictures), the letter pages that only list headwords, and the preface. Changes of layout: a chart's rows are lines with cells set apart by " | "; small-capital Bible version names are in capitals; superscripts and subscripts are Unicode characters. Links to study notes, maps and parts of an article show as plain words.

The study notes (`tyndale-notes`) still come from the earlier pinned copies.

