# Content plan

This plan combines four reviews dated 2026-12-16: [content sources](reviews/2026-12-16-content.md), [professor](reviews/2026-12-16-professor.md), [pastor](reviews/2026-12-16-pastor.md) (sermon preparation), and [layperson](reviews/2026-12-16-layperson.md). The tasks are in the [to-do list](TODO.md#content-phases).

The reviews are advice from AI agents. They didn't use a browser, and most licenses aren't verified. Verify each source and license before you import anything.

## Constraints

- **Accuracy:** import only from a named source. Label what the site derives or what one tradition holds.
- **Rights:** publish only what you may lawfully republish.
- **File limit:** a site can have 20,000 files. About 13,700 are used. One whole-Bible commentary needs about 1,500, so bundle small files (hosting task C2) before you add large works.
- **No AI-written content:** import published resources. Only short summaries and warnings may be our own.

## Order of work

### 1. Fix what's live

| Problem | Source |
|---|---|
| The compare view says the SBLGNT apparatus isn't on the site, but it is | Professor, confirmed in code |
| Variant notes cite NA28, UBS, and Metzger without a second check | Professor, pastor |
| The "probable quotation" list is 63% precise | All three scholarly and preaching reviews |
| Topics, Daily Light, sermons, and maps are hard to find from the start screen and help | Layperson |

### 2. Add small, high-value data

These need few files, so they don't wait for bundling.

| Add | Why | Source and license |
|---|---|---|
| Parallel passages and quotations | Replaces the guessed list | UBS Parallel Passages, CC BY-SA 4.0 |
| All identifications for each place, with scores | Shows how certain a location is | OpenBible, already in `sources/places`, CC BY 4.0 |
| Textus Receptus and other Greek editions | Explains KJV readings | `byztxt` and others; public domain or CC BY 4.0 |
| Greek Septuagint | What New Testament writers read | Brenton or Swete; verify edition and license |
| French and other missing-language Bibles | Reaches more readers | eBible.org; its "public domain" labels need checking |

### 3. Find published guides

The site aggregates public-domain Bible study resources. It doesn't publish content written by AI, apart from short summaries of a resource and warnings. For each gap, find a published public-domain work and verify its license:

- Book introductions
- Introductions to reading the Bible
- Indexes of well-known stories and passages
- Tables of money, measures, time, and feasts
- Glossaries of Bible words

### 4. Add large works (after bundling)

| Add | Source and license |
|---|---|
| Translators' notes and study notes | unfoldingWord and Tyndale Open Study Notes; CC BY-SA 4.0 |
| Bible dictionaries: ISBE, Easton | CrossWire; confirm the printing and US status |
| Lexicons and names | UBS dictionaries (CC BY-SA 4.0); STEPBible (CC BY 4.0, ask first; don't publish its AI-derived descriptions) |
| Commentaries from more traditions | Calvin, Ryle, Catena Aurea; verify each digital copy |
| Background texts | Josephus, Apostolic Fathers; verify each digital copy |

### 5. Items that need your decision

- **Bible routes:** UBS has 178 routes, including the Exodus, under CC BY-SA 4.0. They're one scholar's reconstructions with no verse references.
- **Non-commercial licenses:** decides the Dead Sea Scrolls, Peshitta, and Samaritan Pentateuch.
- **CCEL permission:** affects Jamieson-Fausset-Brown, Wesley, Easton, Nave, and Josephus.
- **Archaeology:** scope, reviewer, stance on disputed claims, sources, format, and sign-off.

### Later: pastoral care

Visit and service sheets, prayers, more topics (such as miscarriage, dementia, and divorce), a new-believer course, crisis pages in other languages, and matching crisis phrases in topic search. The site is a Bible study tool; pastoral care isn't a core function now.

## Don't add

In-copyright editions, AI-written descriptions, hand-drawn or generated maps, and sources whose license contradicts their contents. See the list in the [content review](reviews/2026-12-16-content.md).
