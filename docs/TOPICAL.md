# Topical Bible studies: research

Researched 2026-12-14 by a research agent. Its license and data findings have not been independently checked, and this is not legal advice.

## Recommendation

1. **Nave's Topical Bible (1896) and Torrey's New Topical Textbook (1897)**, after asking CCEL. The works are public domain, but CCEL's files claim copyright and its [terms](https://ccel.org/about/copyright.html) ask for permission to republish. One parser covers both, and references are already coded.
2. **OpenBible.info topic scores** (CC BY), curated and labelled "reader-voted". Sensitive topics need review by hand: "suicide" and "abuse" surface verses that could hurt someone in crisis.
3. **Easton's** (1897), then **Smith's** (1863) Bible dictionaries, for background.
4. Short guides of our own on prayer, grief, anxiety, marriage and forgiveness, reviewed by a pastor. No openly licensed guided study of solid reputation was found.

## Gaps and cautions

- Nave's and Torrey's have no headings for depression, worry, loneliness, addiction, stress or abuse; "Anxiety" only points to "Care".
- Sampling CCEL's coded references against KJV numbering: Nave 13 out of range of 77,934; Torrey 2 of 38,572.
- *Daily Light on the Daily Path* is public domain and works as a devotional, but is arranged by date, not topic.
- Do not bundle commercial studies, YouVersion plans, GPL repositories that embed ESV text, or a repository's open-license label on scraped or CCEL-derived data.

## Where the data is

| Resource | Source |
|---|---|
| Nave, Torrey | `https://ccel.org/ccel/n/nave/bible.xml`, `https://ccel.org/ccel/torrey/ttt.xml` (ThML) |
| Easton, Smith | [neuu-org/bible-dictionary-dataset](https://github.com/neuu-org/bible-dictionary-dataset) at `b8e82aa7ca84`, `data/00_raw/ccel/xml/` |
| OpenBible topics | openbible.info/topics (blocked here); mirror [lawwu/bible-apps](https://github.com/lawwu/bible-apps) at `ddc1d221e443` |

## Building our own Nave and Torrey edition

Proposed by a second research agent, 2026-12-14. **Not legal advice.** It could not reach primary legal sources, so its legal quotations are from memory and need checking.

**Law.** The 1896/1897 books are public domain, and in the US facts such as headings and verse references cannot be owned (*Feist v. Rural*, 1991). Whether CCEL's coded markup is protected, whether its terms of use bind, and the UK position are arguable. Building from page scans avoids relying on any of them.

**Sources.** No transcription independent of CCEL was found; the GitHub datasets share its typos and entry counts, whatever license they declare. No CC0 dataset exists. Possible scans, not yet seen: [Nave on archive.org](https://archive.org/details/navestopicalbibl00nave) (confirm the printing is before 1931) and [Torrey at Princeton](https://commons.ptsem.edu/id/newtopicaltextbo00torr).

**Plan**
1. Ask CCEL for written permission to release the topics and references under CC0. If granted, converting their files is enough.
2. Otherwise download the scans and their OCR text, and keep them in `sources/` with hashes.
3. Run a second OCR, and parse headings, sub-entries, "See" links and references.
4. Compare the two OCR texts and CCEL, using CCEL only to find errors. A person checks each disagreement against the page image (estimated 2 to 5% of lines, tens of hours).
5. Accept when every reference is in KJV range or confirmed against the scan, every "See" target exists, and a random 3,000 references checked against scans show at most 2 errors.
6. Release our edition as CC0 1.0, crediting the scans.

**Proof of concept.** A reference parser agreed with CCEL's coding on 99.68% of Nave and 99.65% of Torrey; most differences sampled were CCEL's own mistakes. OCR accuracy is untested because no scan could be reached.

### First look at the scans (2026-12-14)

The text of both archive.org scans is downloadable ([Nave, 1903](https://archive.org/details/navestopicalbibl00nave); [Torrey, 1897](https://archive.org/details/newtopicaltextbo00torr)).

- The 1903 Nave reads "See Affliction" where CCEL's lineage has the typo "AFFILICTION", so the scan is independent evidence.
- A crude parser put about 89% of references in KJV range in both books (Nave 57,202 candidates, Torrey 12,108). This mixes parser limits (unknown abbreviations such as "Jno.", book names carried forward wrongly) with recognition errors, so it is **not** an error rate.
- Recognition errors are real: letters for digits ("32:ll", "Gen.l6:3") and damaged book names ("Nmn.", "Eom.", "Jvidg.").
- Next: a parser built for the printed abbreviations and two-column layout (the hOCR files give positions), then a second OCR pass to compare.
