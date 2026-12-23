# Commentary candidates

Research only, done 2026-12-14. Nothing was added to the site. The site has one commentary today: Matthew Henry (complete), from `lyteword/mhenry-complete` (CC0 edition, about 35 MB built).

**Since then:** JFB, Wesley, Barnes (New Testament), the People's New Testament and Calvin (Calvin Translation Society) were imported from CCEL with its permission; see [CCEL.md](CCEL.md#what-was-imported-ccel-03-to-ccel-07). The research below is as it stood.

## Summary

- **Best source: CrossWire SWORD modules**, taken from `https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/<Name>.zip`. They are keyed to KJV verses and can be read with the Python standard library. TDavid, JFB, Wesley and Keil & Delitzsch are all there.
- **Two cleaner sources outside CrossWire:** Text Creation Partnership (TCP) transcriptions under CC0 (Matthew Poole, Geneva 1560 notes), and `lemtom/catena` under CC0 (Catena Aurea).
- **CCEL:** several CrossWire modules (JFB, Wesley, Calvin, Henry) were made from CCEL text. CrossWire labels them "Public Domain", but CCEL asks permission to republish. They are kept out of the first batch until you decide.
- **Recommended first batch:** Keil & Delitzsch, Treasury of David, Catena Aurea, Geneva 1560 notes, Matthew Poole. About 63 MB per environment.
- **Right after, if CCEL is cleared:** JFB and Wesley, about 17 MB per environment.

## Size budget

A build of this branch is 353.6 MB (5,551 files), so production plus staging is about 707 MB. Against a 1,000 MB limit that leaves about 293 MB, or about **146 MB per environment** with no safety margin.

"Built MB" below is the size of the per-chapter JSON the site would publish, counted once. Double it for production plus staging. Except where marked "estimate", the figures come from converting the real files with a throwaway reader. The final converter will differ by a little.

Each work also adds its vendored source (mostly 2 to 11 MB zipped; the TCP XML is about 33 MB for Poole) and its generated JSON to the git repository. That does not count against the Pages limit.

## Licences of the sources

| Source | What its terms say | Assessment |
|---|---|---|
| CrossWire modules | Each module's `.conf` has `DistributionLicense`. Those listed below say "Public Domain". The [FAQ](https://crosswire.org/faq/) says modules *licensed to CrossWire* may not be converted; public-domain ones are not in that class. | Usable. The PD label is CrossWire's claim, not an independent check. |
| CCEL ([policy](https://ccel.org/about/copyright.html)) | "These books may be used for personal, educational, or non-profit purposes. Contact us for permission to republish CCEL works or to use them commercially." | Needs permission to republish. Non-commercial status alone does not cover it. |
| TCP (EEBO-TCP Phase I) | CC0 1.0, stated in the file header: copy, modify and distribute "without asking permission". | Clear. |
| `lemtom/catena` | CC0 1.0. Its README says it was compiled from public-domain sources "including the CCEL rawtext". | Clear CC0 dedication, with some CCEL ancestry. |
| Wikisource (upstream of Clarke, K&D, Scofield modules) | Public-domain work; Wikisource contributions are normally CC BY-SA. | Usable. Credit Wikisource. Its terms were not read from here (blocked). |
| `archive.spurgeon.org` (upstream of TDavid) | Not read (blocked). | Check before release. |

## Candidates

### Overview

| Work | Tradition | Coverage | Built MB | Source chain uses CCEL? | Parsing |
|---|---|---|---|---|---|
| Keil & Delitzsch | Lutheran | OT, all 39 books | 24 (25.5 with footnotes) | No (Wikisource) | Low to medium |
| Spurgeon, Treasury of David | Baptist (Calvinist) | Psalms, all 150 | 11.9 | No (spurgeon.org) | Low to medium |
| Catena Aurea | Patristic, compiled by a Catholic | Four Gospels | 6.0 | Partly | Low |
| Geneva 1560 notes | Reformed | Whole Bible, brief | about 3 (estimate) | No (TCP) | Low to medium |
| Matthew Poole, Annotations | English Presbyterian | Whole Bible | about 18 (estimate) | No (TCP) | Medium to high |
| Jamieson, Fausset & Brown | Presbyterian and Anglican | Whole Bible, all 1,189 chapters | 10.7 | **Yes** | Low |
| Wesley, Explanatory Notes | Methodist / Arminian | All 66 books (see note) | 6.1 | **Yes** | Low |
| Adam Clarke | Methodist | Whole Bible | 20.8 | No (Wikisource) | Low |
| Barnes, Notes | American Presbyterian | **NT only** in this module | 15.3 | Unstated | Low |
| Calvin | Reformed | 48 books, with gaps | 30.6 (35 with tables) | **Yes** | Medium to high |
| John Gill | Particular Baptist | Whole Bible | 46.6 | Unknown | Low, but no good source yet |
| Henry, Concise | Presbyterian | Whole Bible | 4.1 | **Yes** (CrossWire) | Low |

"Low" means the generic SWORD reader plus a little markup cleanup. All sizes and coverage for CrossWire rows are from the files at crosswire.org.

### Keil & Delitzsch, Commentary on the Old Testament

- **Authors and date:** C. F. Keil (1807-1888) and Franz Delitzsch (1813-1890). German from the 1860s; English by T&T Clark from the 1860s on.
- **Style:** Detailed, scholarly, works from the Hebrew. The hardest reading here.
- **Source:** `https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/KD.zip`, version 2.0, 11.2 MB, zCom4 with OSIS markup. SHA-256 `ca3bdb6a04c0b717ee2faed71b432d58195db96f217f490ce6f7d9c36a2876f7`.
- **Quality:** Good. Hebrew and Greek are intact. Sample, Isaiah 53:5: "true state of the case as contrasted with their false judgment. 'Whereas He was pierced for our sins, bruised for our iniquities: the punishment was laid upon Him for our peace...'". About 8,200 footnotes to strip or keep. Comments cover passages (Joel 2:28-30, Malachi 4:4-6), and the longest chapter is 250 KB.
- **Doctrine:** Orthodox Lutheran. Delitzsch moved somewhat toward critical views late in life (from general knowledge, not checked).

### C. H. Spurgeon, The Treasury of David

- **Dates:** Spurgeon 1834-1892; seven volumes, 1869-1885.
- **Style:** Very full: exposition, then quotations from many other writers, then preaching hints.
- **Source:** `.../rawzip/TDavid.zip`, version 2.1, 5.0 MB, zCom4 OSIS. SHA-256 `d0081cba094f399ceb95f372e13068a4d76814de4529bc6794eab0f2ed6e89cc`.
- **Quality:** Good. Sample, Psalm 23: "There is no inspired title to this psalm, and none is needed, for it records no special event..." 
- **Layout:** One entry per psalm, not per verse. Psalm 23 is 97,000 characters and Psalm 119 is 1.4 million (about 1.45 MB of JSON, under the build's 2,500 KB warning). The converter should split on the "Verse N." headings.
- **Do not use** `lyteword/chspurgeon-tod` (CC0, same author as our Henry source): **Psalm 119 is missing** (149 of 150 files).
- **Doctrine:** Orthodox. The quoted writers come from many backgrounds and were not checked one by one.

### Catena Aurea

- **Compiler and date:** Thomas Aquinas (about 1225-1274), 1260s. English translation published at Oxford, 1841-1845, under J. H. Newman.
- **Style:** A verse-by-verse chain of quotations from the church fathers. The only patristic and Catholic voice that is ready to use.
- **Source:** `https://github.com/lemtom/catena` (commit `aebb0f6b2b313fd3732dab9b7f28714fbe967f40`), `catena.xml`, 6.6 MB OSIS, CC0. CrossWire's `Catena.zip` is built from it; the measurements and samples here are from that module.
- **Quality:** Good in samples; no replacement characters or mojibake. Sample, Mark 16:9: "Pseudo-Jerome: Again, He is shewn to her, out of whom He had cast seven devils..." The upstream translated the missing preface to John himself. The Bible text is repeated inside entries and could be stripped.
- **Flags:** (1) About 590 quotations are labelled "Pseudo-Chrysostom". On Matthew this is largely the *Opus Imperfectum*, a work wrongly attributed to Chrysostom whose author is generally held to be [Arian](https://en.wikipedia.org/wiki/Opus_Imperfectum). (2) About 660 are from Origen, some of whose teachings were later condemned. Aquinas used both within an orthodox argument. Consider a short note in the item description.

### Geneva Bible notes (1560)

- **Authors:** English exiles in Geneva (William Whittingham and others).
- **Style:** Short marginal notes and book summaries. Sharply anti-papal in places.
- **Source:** `https://github.com/Tyborgz/geneva-bible-1560-modern-spelling` (commit `d97d6959e239b1782fcd960852cd7f0aca4f580f`), `text/geneva-1560-modern.json`, CC0, made from TCP transcription A10675. About 26,000 marginal notes (study notes, cross-references and glosses).
- **Quality:** Spelling is modernised and words are unchanged. Illegible words show as `[…]`. It is a small third-party project, so spot-check it against TCP before release. It includes the Apocrypha, which should be left out or labelled.
- **Alternatives:** CrossWire `Geneva.zip` (notes only, 4.8 MB built, but no notes for Judges, Jonah or Philemon, and no stated licence). `Geneva1599.zip` is the 1599 Bible text with notes (PD label, NRSV numbering).

### Matthew Poole, Annotations upon the Holy Bible

- **Dates:** Poole 1624-1679; two volumes, 1683 and 1685. Volume 2 (Isaiah onward) was completed by other ministers.
- **Style:** Concise, careful verse notes. Very good value for reference.
- **Source:** TCP on GitHub: `textcreationpartnership/A55363` (commit `41a5d66565a933814dd6a5486595f6a2ae45e29f`) and `A55368` (commit `eadd8a9fdb03365d0d54aa36287b7defb034cc8c`), TEI XML, 16 and 17 MB, CC0.
- **Quality:** Original 17th-century spelling and italics. Sample, on 2 Samuel: "Who in his name and stead might treat with David concerning his Reconciliation with him." About 4 to 5 words per 1,000 in the notes are marked illegible, and far more in the margin references, which should probably be dropped.
- **Parsing:** Verses are marked (`<p n="2">`), with notes placed inside them, so mapping is direct. The two volumes are structured differently (volume 2 has no book-level divisions). KJV text is inline and should be removed.
- **Doctrine:** English Nonconformist (Presbyterian), orthodox.

### Jamieson, Fausset & Brown (needs the CCEL decision)

- **Authors and date:** Robert Jamieson (1802-1880), A. R. Fausset (1821-1910), David Brown (1803-1897); 1871.
- **Style:** Compact and phrase by phrase. The best size-to-usefulness ratio here.
- **Source:** `.../rawzip/JFB.zip`, version 3.0, 5.7 MB, SHA-256 `3d691a949bb56a1c92c5da1d0d2df68d463503b14761a2038dda74ce6ee70537`. `TextSource` is `ccel.org/.../jfb.txt`.
- **Quality:** Good. Sample, Isaiah 53:5: "wounded--a bodily wound; not mere mental sorrow; literally, 'pierced'..." Uses abbreviations such as "Joh", "Psa".
- **Without CCEL:** the only other source found is page scans with OCR on archive.org, which would need much cleanup.

### John Wesley, Explanatory Notes (needs the CCEL decision)

- **Dates:** Wesley 1703-1791; NT 1755, OT 1765-1766.
- **Style:** Very brief; many verses have no note.
- **Source:** `.../rawzip/Wesley.zip`, version 2.0 (2026-11-09), 2.8 MB, SHA-256 `c2af0c65f7da2019f711923808efeb487747baf2b3150147d7c990098bb3e9fb`. Based on an older electronic edition, with some books and introductions from CCEL.
- **Quality:** Good. Sample, John 3:16: "God so loved the world - That is, all men under heaven..." Use 2.0: version 1.1 has no 1 Kings or Philemon, among other gaps.
- **Doctrine:** Orthodox; Arminian, with Wesley's teaching on Christian perfection.

### Adam Clarke (your decision, because of one doctrine)

- **Dates:** Clarke about 1762-1832; 1810-1826.
- **Source:** `.../rawzip/Clarke.zip`, version 2.0, 8.6 MB, from Wikisource.
- **Quality:** Good; Greek and Hebrew intact.
- **Flag:** Clarke **rejected the eternal Sonship of Christ** while affirming his full deity. Verified in the module at Luke 1:35: "the doctrine of the eternal Sonship of Christ is, in my opinion, anti-scriptural, and highly dangerous." Methodist contemporaries, notably Richard Watson (1818), opposed him. The Nicene Creed confesses the Son "begotten of the Father before all worlds", so this is a real departure on a point inside your test, though not a denial of the Trinity.

### Albert Barnes, Notes on the New Testament

- **Dates:** 1798-1870; notes from 1832 onward.
- **Source:** `.../rawzip/Barnes.zip`, 5.8 MB, ThML. No `TextSource` is given. His Job, Psalms, Isaiah and Daniel are not in it.
- **Quality:** Readable and clear. Sample, John 3:16: "This does not mean that God approved the conduct of men, but that he had benevolent feelings toward them..." A few stray control characters (98) and replacement characters (68) to clean.
- **Flag:** Tried for heresy (1835-1836) over original sin, imputation and the atonement (governmental theory); accounts agree he was finally cleared by the General Assembly, but differ on the steps. Orthodox on the Trinity and deity of Christ.

### John Calvin

- **Dates:** 1509-1564; Calvin Translation Society English, 1840s-1850s.
- **Source:** `.../rawzip/CalvinCommentaries.zip`, version 1.1, 20.9 MB, `TextSource` CCEL.
- **Coverage:** Calvin did not write on Judges, Ruth, 1-2 Samuel, 1-2 Kings, 1-2 Chronicles, Ezra, Nehemiah, Esther, Job (only sermons), Proverbs, Ecclesiastes, Song of Songs, 2-3 John or Revelation. Ezekiel stops after chapter 20 and Jeremiah after 51.
- **Module defect:** **Isaiah 49-66 is missing.** The module ends at Isaiah 48, though CCEL lists a fourth Isaiah volume.
- **Quality:** Text is good. It carries title pages, translator prefaces, parallel Latin columns and 23,000 editorial footnotes (some French) that need stripping.

### John Gill

- **Dates:** 1697-1771; 1746-1766.
- **Source problem:** CrossWire has no Gill. The HelloAO API has it (`bible.helloao.org`, blocked here). I sampled a copy in `SOTW-Historical-Commentaries/historical-commentary-resources`, which has **no licence** and should not be used as the source.
- **Quality of that copy: poor in one important way.** It contains no Hebrew or Greek at all, leaving holes such as "frequent mention is made of  , \"Nicodemon ben Gorion\"". There are about 1,000 such signs.
- **Flags:** Strongly Trinitarian. His teaching of eternal justification is disputed, and many historians class him as a hyper-Calvinist (also disputed).
- **Verdict:** Wait for a better source. At 47 MB it is also the largest.

### Smaller or lower-priority items (all CrossWire, PD label)

| Module | What it is | Note |
|---|---|---|
| MHCC | Henry's concise commentary, 4.1 MB | Duplicates our Henry. `lyteword/mhenry-concise` (CC0) is another source. From CCEL. |
| Burkitt | Anglican, NT, 1700-1703, 6.4 MB | Source unstated. |
| Lightfoot | Gospels, from Talmudic background, 1.8 MB | Specialist. Matthew 28 and John 21 absent. |
| Scofield | 1917 notes, 0.9 MB | **Dispensational** (also the gap theory). Orthodox on the Trinity and Christ. Your call. |
| PNT | B. W. Johnson, NT, 1889-1891, 2.3 MB | Stone-Campbell (Restoration) tradition, which holds baptism to be for the remission of sins and avoids creeds. Affiliation from general knowledge. |
| TFG | McGarvey & Pendleton, Gospels and Acts, 2.7 MB | Same tradition and flag as PNT. |
| Abbott | J. S. C. and Jacob Abbott, NT, 1878, 0.8 MB | Congregational, popular level. Not assessed closely. |

### Worth having, but no ready source found

- **J. C. Ryle, Expository Thoughts on the Gospels** (Anglican evangelical): only a scan of Mark turned up in one archive.org title search.
- **Haydock's Catholic Bible Commentary**: an archive.org upload has readable text (8.8 MB, `haydock-catholic-bible-comment-haydock-george-leo-3948`). It looks compiled from a web transcription, states no licence, and follows Douay numbering. Do not use without knowing its origin.
- **Pulpit Commentary** (mostly Anglican): many scans on archive.org, OCR only, and far too large.
- **Chrysostom's homilies** (Orthodox / patristic, NPNF translation): good Eastern balance, but needs a source and verse anchoring work. No Orthodox-tradition commentary is in the ready list.
- **Luther** on Galatians and Genesis: Project Gutenberg copies are mirrored in the `GITenberg` GitHub organisation. Not sampled.
- **Expositor's Bible**: also on `GITenberg`, per book. Authors vary and some accept higher-critical views, so check each one.
- **Bengel, Vincent** and others: not checked.

### Licensed, not public domain

Tyndale Open Study Notes (modern evangelical, CC BY-SA 4.0 as far as I know) would be allowed by your licence rule and are in HelloAO. I did not verify the licence or see the text.

## Verse numbering

The CrossWire modules use KJV numbering (declared or by default). I checked that the verse label at the start of each comment matches the verse it is filed under:

| Module | Match | Mismatch |
|---|---|---|
| Clarke | 19,948 | 0 |
| JFB | 15,378 | 0 |
| Calvin | 6,880 | 6 |
| Wesley (2.0) | 1,133 | 1 |
| Barnes | 7,187 | 77 |
| K&D | 8,336 | 114 |

The mismatches I looked at are mostly range headings ("Verses 8-12"). A few Calvin and Wesley ones look like typos. Treasury of David uses English psalm numbers. Catena is keyed to KJV Gospel references. Poole and Geneva follow the KJV-era English numbering, but this was not checked verse by verse. Haydock would need the `vul` conversion.

## Ranked first batch

No step here depends on CCEL's answer, except as noted for Catena.

| Rank | Work | MB | Why |
|---|---|---|---|
| 1 | Keil & Delitzsch | 24 | Fills the OT scholarly gap; Lutheran. |
| 2 | Treasury of David | 12 | The classic Psalms work; Baptist. Confirm spurgeon.org terms. |
| 3 | Catena Aurea | 6 | Patristic and Catholic voice on the Gospels; CC0. |
| 4 | Geneva 1560 notes | 3 | Small, CC0, Reformation-era. |
| 5 | Matthew Poole | 18 | Whole Bible, CC0; more conversion work, so it can follow. |

Total about 63 MB per environment, about 834 MB for both.

**Then, if CCEL says yes (or you decide CrossWire's PD label is enough): JFB (11) and Wesley (6).** This brings the total to about 80 MB per environment, about 867 MB for both. If you accept that now, JFB would be my first pick of all. It is worth naming these modules in the pending CCEL request, along with Calvin.

With Henry, the batch covers Presbyterian, Lutheran, Baptist, Reformed, and patristic or Catholic; JFB and Wesley add Anglican and Methodist. It still leans Protestant and has nothing from the Orthodox tradition.

## Rejected

| Candidate | Reason |
|---|---|
| CrossWire Luther | Only selected passages (524 distinct entries); every other verse is filled with "No Commentary on these verses" or repeated prefaces. It also lists a 1949 translation and 1930s volumes whose rights I did not confirm. |
| Robertson, Word Pictures (RWP) | Module says "Copyrighted; Free non-commercial distribution". Volumes 5 (1932) and 6 (1933) were renewed. |
| NET notes, KingComments | Copyrighted. |
| Darby Translation Notes | Exclusive Brethren and dispensational (a sectarian view); translation notes rather than commentary. |
| Family Bible Notes | Author and licence not stated. |
| Treasury of Scripture Knowledge | Cross-references, not commentary; the site's cross references already draw largely on it. |
| `HistoricalChristianFaith/Commentaries-Database` as a whole | Includes heretical writers (Arius, Pelagius, Valentinus and others) and "fair use" excerpts from copyrighted authors. A hand-filtered list of fathers could be a later project. |
| `darrelwright/UniqueBible_Commentaries`, `batanus/bible-resources` | No licence; include copyrighted works. |
| `SOTW-Historical-Commentaries` repository | No licence; a repackaging of other sources. |
| E. W. Bullinger (Companion Bible) | Ultra-dispensationalism and soul sleep. |
| William Barclay | In copyright; universalism. |

No Jehovah's Witness, LDS, Christian Science, Unitarian, Swedenborgian, Oneness or Armstrong author is among the candidates.

## What building it would take

- A SWORD reader in `scripts/commentary.py`. The formats are simple: a block index, a verse index and zlib blocks (`zCom`, `zCom4`, `RawCom`). A working throwaway version was about 60 lines.
- A new source kind in `scripts/sources.py`. It only knows git repositories at a pinned commit, but CrossWire serves zips that **change in place** (JFB, MHCC and Wesley differ between crosswire.org and a July 2026 mirror). Commit each zip under `sources/crosswire/` with its SHA-256.
- Per-module cleanup: strip footnotes (Calvin, K&D), title pages and tables (Calvin), split psalms (TDavid).
- A TEI converter for Poole and a JSON converter for Geneva.
- Check the viewer with several commentaries and with a very long chapter.

## Domains to whitelist

Blocked from here:

- `archive.spurgeon.org`: read the terms for the Treasury of David text.
- `en.wikisource.org`: confirm terms and compare samples for K&D and Clarke.
- `bible.helloao.org`: only if you want Gill or the Tyndale notes.
- `www.gutenberg.org`: only if Luther or Expositor's Bible are wanted from the original.

Reachable and needed to build: `crosswire.org` (without `www`), `github.com`, `raw.githubusercontent.com`, and `archive.org` if scans are used.

## How much of this was checked

**Verified here:**

- Built size of the current site.
- CrossWire module list, licence and source fields; coverage, converted size and samples for the modules quoted above; the verse-label check; checksums.
- CCEL's copyright policy, CrossWire's FAQ, and the CC0 statements for Catena, Geneva and both Poole volumes.
- Clarke's eternal Sonship passage; the Pseudo-Chrysostom and Origen counts.
- Psalm 119 missing from the lyteword Treasury; Hebrew and Greek missing from the Gill copy; Isaiah 49-66 missing from the Calvin module.

**Not verified:**

- Author and edition dates, traditions and most affiliations come from general knowledge. Web searches covered only Clarke, Barnes, Gill, the *Opus Imperfectum* and Johnson (the last did not confirm his affiliation). No author's whole text was reviewed for doctrine.
- That any "Public Domain" module faithfully matches its printed edition. Only short samples were read, and none was compared with a page scan.
- The Geneva and Poole built sizes are estimates, and no converter for them was written.
- Wikisource and spurgeon.org terms.
- Calvin's coverage outside the module is from general knowledge.
- How the site's viewer behaves with any of this: nothing was run in a browser.

Early on, `crosswire.org` did not respond, so I first read the modules from a GitHub mirror (`andresmessina-SDG/scriptura-sword-mirror`). It did respond later, and the sizes, coverage and samples were redone from crosswire.org files, except those for Burkitt, PNT, TFG, Abbott and Scofield, which are byte-identical in both places.

## Terms checked after this report (2026-12-14, main session)

- **Wikisource (Clarke):** the work is tagged public domain; the site's text is otherwise CC BY-SA. The page says "The source document of this text is not known", so the transcription has not been checked against a printed edition.
- **bf.org (Torrey):** the site answers over HTTPS. No licence or terms page was found from its front page. Torrey rests on the book's age and CrossWire's "Public Domain" label.
- **archive.spurgeon.org:** still not read. The site answers automated requests with 403. Open it in a browser before adding the Treasury of David.
- **Added to the site:** Clarke (commentary), Torrey and Smith, by `scripts/sword.py`.

## Added 2026-12-16

- **Calvin**, from Text Creation Partnership transcriptions (CC0) of the English translations of his time, not the CrossWire module (made from CCEL). Joshua, Isaiah, Jeremiah 1-5, Daniel 1-6 (abridged by its translator), Jonah, the Gospels, Acts, Romans, Galatians, Philippians, Colossians, 1 John, Jude. **Hebrews is left out:** TCP's copy (A17650) lacks about 85 pages. Isaiah lacks about 40 pages and Joshua 2, marked in the text. Calvin's sermons in TCP are not commentaries and were not imported.
- **Rashi**, the whole Hebrew Bible, from Sefaria (CC-BY versions only).

### Looked for and not added

| Work | Why |
|---|---|
| Ryle, Expository Thoughts | Public domain, but no proofread transcription found (CrossWire, Gutenberg, Wikisource, GitHub). archive.org has scans with OCR text only, which has visible errors. |
| Catena Aurea (`lemtom/catena`) | CC0, but its README says it was compiled partly from "the CCEL rawtext". Needs the owner's decision. Otherwise only OCR scans were found. |
| Calvin, Calvin Translation Society English | CrossWire's module is from CCEL. Wikisource's copy is incomplete and names no scan. |
| Ibn Ezra (Strickman and Silver), on Sefaria | CC-BY-NC. |
| Haydock (Catholic) | No copy with a stated origin and licence. |
| Chrysostom's homilies, Wesley | Ready copies found earlier come from CCEL. |

Candidates still open: Matthew Poole (TCP, CC0, whole Bible, about 1,200 files), the Geneva 1560 notes, Luther on Genesis 1-9 and on Peter and Jude (Project Gutenberg), and Ramban on the Torah (Sefaria, marked CC-BY).
