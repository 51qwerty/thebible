# Pastor review, round 2

2026-12-14, branch `add_commentaries` with its uncommitted work (Torrey, Smith, Clarke).

**What was checked.** `build.py --strict` passed (378.7 MB, 7,102 files; about 757 MB of the 1,000 MB limit for staging plus production). Built data was read directly, and the core modules, the commentary viewer and the topic viewer were run in Node with a stubbed DOM. Staging loads but does not yet have Torrey, Smith or Clarke.

**The tree changed during the review.** Spurgeon's *Treasury of David* was added at 19:45. A second build (391.1 MB, about 782 MB for both environments) and its data were checked; see section 6. Items 1-12 were found before it arrived.

**What I could not see.** No browser was used. Layout, phones, touch, printing, the clipboard and offline behaviour are unseen.

"Confirmed" means run or checked in built data. "Read" means inferred from code.

## The three tasks

**Sermon on John 3.** Reading, adding a second translation, cross references and both commentaries are there. The weak point is getting to one verse. "Commentary" in the verse 16 menu opens the whole chapter (about 92,000 characters of Henry, 41,000 of Clarke). Typing "John 3:16" first narrows Clarke to 2,296 characters, but Henry still shows its 56,000-character section on verses 1-21.

**Help for anxiety or grief.** This still fails at the first step. "anxiety" and "grief" in the top box are rejected, KJV search finds nothing for "anxiety", "anxious" or "worry", and Torrey and Smith say "No entry" for both. What works: Torrey "Care, Overmuch" or "Affliction, Consolation under" (if you know those old headings), and the cross references on Philippians 4:6, which are very good (1 Peter 5:7, Psalm 55:22, Matthew 6:25-33).

**Handout.** Still one verse at a time, or a whole KJV chapter through Notes. Commentary and topic entries have no copy button.

## 1. Earlier findings

| Finding | Status |
|---|---|
| Library stays open on phone | Fixed (read) |
| "Copy verse" copies the original language | Fixed (read) |
| Psalm numbering | Fixed (confirmed: Douay and Vulgate Ps 23, Luther 34:18) |
| Note on a verse from another chapter has no box | Open (read, `viewers/notes.js:35`) |
| Wrong Greek word on untagged text | Partly. "anxious" now offers G3309 as "possible"; "careful" at Phil 4:6 still offers only G5431 (confirmed) |
| Backticks for apostrophes | Fixed (confirmed) |
| Side by side hides translation tags | Open (`site/css/app.css:103`) |
| Search defaults to "This book" | Open (read, `viewers/bible.js:77`) |
| Search fragments and 300 cap | Open (confirmed: KJV "war" 1,225 verses; "anger" 443, the 300th in Jeremiah) |
| Apostrophes in search | Fixed (read) |
| Reference entry | Fixed (confirmed). Lists and cross-chapter ranges silently keep only the start |
| Notes export uses KJV, whole chapter | Open (read, `viewers/notes.js:17`) |
| No way to erase notes | Open (read, `main.js:259`) |
| Notes lost silently, Import overwrites | Open (read, `core/store.js:9,33`) |
| No print stylesheet | Open (confirmed: no `@media print`) |
| Study pane updates off screen | Fixed for study panes; the reverse case is new (item 6) |
| Wanted: topical help | Partly: Torrey added, but nothing for anxiety, grief, depression, loneliness or suicide |
| Wanted: full cross references | Fixed (confirmed) |
| Wanted: handout builder, "My notes" list, private notes, offline download, range copy and share, backup reminder, Back button | All open (read) |

From the other roles, and it matters for doctrine handouts: "Webster's (1828)" is still a later text (its "anxiety" entry has a medical sense and cites J. D. Forbes).

## 2. New problems, most severe first

1. **P1. The Clarke warning is practically invisible.** Confirmed. It exists only in `description`, used as the Library hover tooltip and filter text (`ui/library.js:34`). Phones have no hover. The commentary pane shows only name, licence and source (`viewers/commentary.js:44`), and the Sources pane omits commentaries. A member opening Luke 1:35 reads that the eternal Sonship is "anti-scriptural, and highly dangerous" and "an awful heresy, and mere sheer Arianism", with nothing from us.
2. **P1. Tapping a word in the Bible wipes the open topic.** Confirmed: with Torrey on an entry, tapping "comfort" replaced it with `No entry for "comfort"` (`viewers/wordstudy.js:168`). The topic list is then not redrawn (`:171` draws it once), and clearing the search box does not bring it back (read). This breaks the normal flow of reading a topic and looking at its verses.
3. **P1. "Commentary" on a verse does not open that verse.** Confirmed. The menu item (`viewers/bible.js:259`) emits `focusVerse`, which the commentary viewer does not listen for. `docs/TODO.md` step 4 ("choosing a verse opens Matthew Henry's comment on it") is not met. Henry also needs headings or anchors inside its long sections.
4. **P1. Torrey can hurt someone in crisis, and nothing says where to turn.** Confirmed in data. "Despair" opens with "Produced in the wicked by divine judgments", and its examples are Cain, Ahithophel and Judas, two of whom took their own lives. "Sickness" early on says "Often sent as a punishment of sin". These are honest 1897 study lists, not pastoral care. Do not present Torrey as "find help".
5. **P1. One Spanish translation punctuates Luke 23:43 against the usual reading.** Confirmed: `vbl` reads "Te prometo hoy que estarás conmigo en el paraíso" ("I promise you today that you will be with me"), the reading used to deny that the thief was with Christ that day. It is the only such text I saw (`oses`, `pddpt`, `bbe`, `web`, `oeb-us`, `osen` are normal). Other verses I sampled in `vbl` (Matt 25:46, Rev 20:10, Heb 1:8, John 8:58) are orthodox. I believe the translator, Jonathan Gallagher, is Seventh-day Adventist, but I could **not** verify it. Check that before deciding; at least add a note.
6. **P2. On a phone, a reference tapped in a topic moves a Bible pane you cannot see.** Read. `setPassage` (`main.js:26`) updates the pane but never scrolls to it or says anything; with no Bible pane open, nothing visible happens.
7. **P2. Passage ranges are cut to the first verse.** Confirmed: Torrey "Ps 41:9-12" goes to verse 9 only (`viewers/wordstudy.js:133`; `scripts/sword.py:133` puts the range only in the label). A pastor building a handout from a topic cannot see or copy the verses in the pane itself.
8. **P2. Credits are thin for the new works.** Confirmed: a topic entry ends with the title only, no licence, source or attribution (`wordstudy.js:152`); the Clarke footer omits the Wikisource attribution; the Sources pane lists Bible texts only (`sources.js:13,40`).
9. **P2. Topics are hard to find.** Read. Torrey and Smith sit under "Word Study" (`library.js:10`). A pastor looks for "Topics" and "Dictionaries".
10. **P2. Torrey states one position on divorce.** Confirmed: "Forbidden by Christ except for adultery", with no 1 Corinthians 7:15 (desertion), which many Protestant churches also allow, and nothing on abuse. Label it as Torrey's summary.
11. **P3. Enter opens a surprising heading.** Confirmed: "death" opens "Death of Christ", "fear" opens "Fear, Godly", "comfort" opens "Holy Spirit, the Comforter"; in Smith "care" opens "Careah" and "anger" opens "Manger". "suffering" finds only "Long-suffering of God". With several matches, show the list and let the reader choose.
12. **P3. Text quality.** Confirmed: Smith merges same-named entries into one block without separators (the city Cain precedes the man) and has scan errors ("The term first makes it appearance" repeated under "Jew"). Torrey sub-points show as ". Faith".

## 3. Improvements, in order

1. Show a `notice` from `meta.json` at the top of the commentary pane, and repeat it above Clarke's notes on Ps 2:7, Ps 89:27, Prov 8, Luke 1:35, Acts 8:33, Acts 13:33 and Heb 1:5.
2. Do not let a word tap replace a dictionary entry the reader opened; add "Back to topics".
3. Make "Commentary" in the verse menu open at that verse.
4. Add a "Find help" page: about a dozen plain headings, a few passages each with the text shown, a short prayer, "talk to your pastor", and a line on emergencies and crisis lines (verify the numbers for your country). Make "anxiety", "grief" and the like in the top box open it. Suggested starting lists, for review by your elders or pastor:
   - Anxiety: Matt 6:25-34; Phil 4:4-9; 1 Pet 5:6-11; Ps 55:22
   - Grief: John 11:17-44; Ps 34:18; 1 Thess 4:13-18; Rev 21:1-7
   - Despair: Ps 42; Ps 88; 1 Kgs 19:1-18; Lam 3:19-33; Rom 8:26-39
   - Guilt: Ps 51; Ps 103:8-14; Luke 15:11-32; 1 John 1:5-2:2
   - Fear: Ps 23; Ps 27; Ps 46; Isa 41:10; John 14:1-27
   - Illness and dying: Ps 71; Ps 90; John 14:1-6; 2 Cor 4:7-5:10
5. Scroll to the Bible pane (or show the verses in a popover) when a reference is tapped, and keep ranges whole.
6. Copy a verse range, a topic point with its verse texts, or a commentary note, each with attribution. Add print CSS.
7. Retitle the Library groups "Topics and Dictionaries"; show licence and source under each entry and list these works in Sources.
8. Recommend one or two plain translations for the congregation (BSB first), and move machine translations into their own marked group.

## 4. Resources to add

The first three rows I checked today. The rest rely on the repository's research notes or were only partly checked.

| Resource | Where | Licence as far as verified | Advice |
|---|---|---|---|
| Nicene and Athanasian creeds | [Creeds.json](https://github.com/NonlinearFruit/Creeds.json) `creeds/` | README: Unlicense except listed copyrighted files; these two are not listed and are marked "Public Domain". Original translation source not checked | Add first. Small, and the site's own doctrinal yardstick. The same repo's Apostles' Creed (sourced to crcna.org) and Heidelberg files look like modern wording despite the label; take those from an old printed translation |
| Westminster Confession and catechisms; 1689 Baptist Confession | CrossWire `rawzip/Westminster.zip`, `rawzip/BaptistConfession1689.zip` | Module says Public Domain; text from reformed.org | Good; label the tradition |
| *Daily Light on the Daily Path* (Bagster) | CrossWire `rawzip/Daily.zip` | Module says Public Domain; text from bf.org, as Torrey | Scripture only, so safe to recommend for daily comfort |
| Book of Concord (1921 Triglot) | CrossWire `rawzip/Concord.zip` | Module says Public Domain, but cites CCEL among its sources | Check the CCEL part first |
| Keil and Delitzsch, Geneva notes, Matthew Poole | See [COMMENTARIES.md](../COMMENTARIES.md) | Not rechecked | Worth adding after the fixes above |
| Nave, Easton, JFB, Wesley, *Morning and Evening* | CrossWire | Module says Public Domain, but the text comes from CCEL, which asks permission (seen in the Nave, Easton and *Morning and Evening* module files) | Exclude under your "nothing that needs permission" rule. Nave can come from the page scans ([TOPICAL.md](../TOPICAL.md)). The `neuu-org` dictionary repo declares CC BY 4.0, but has the same CCEL ancestry |
| OpenBible.info topic votes | openbible.info/topics | Could not reach the site; CC BY for topic data unconfirmed | Only with every list reviewed by hand |

## 5. Doctrinal and pastoral concerns

**Adam Clarke.** Clarke confesses Christ's full deity but denies that he is the Son from eternity. The Nicene Creed says "begotten of his Father before all worlds". That is a real error on the person of Christ, argued at length and repeated at several key texts; it is not a passing remark. His commentary is otherwise useful, especially on anxiety and on the Greek.

What I would do: keep it for study **only if** the notice in improvement 1 ships with it, listed after Henry and never the default. If that cannot be done now, leave Clarke out of this release. I would not recommend it to my congregation without that notice. Suggested wording: "Adam Clarke rejected the eternal Sonship of Christ. The church confesses in the Nicene Creed that the Son is eternally begotten of the Father. Read his notes on this subject with that in view."

Also in Clarke, worth knowing though not creedal: he argues that Judas may have been saved (end of Acts 1), and proposes that the tempter in Genesis 3 was an ape-like creature.

**Machine translations** (`osen`, `oses`, `osnb`, `osnn`). They are flagged, and the few English verses I sampled are orthodox, but no church body has reviewed them. I would not recommend them or use them in handouts.

**Open English Bible.** John 8:58 reads "before Abraham existed I was", which loses the "I am". It is also incomplete. Fine for comparison, not for teaching.

**Smith and Torrey.** Both are broadly safe evangelical works of their time. Smith's dates (Ham, "B.C. 2448") and Torrey's proof-text lists need a sentence saying how old they are.

**Catena Aurea**, if added later: it quotes the Arian *Opus Imperfectum* as "Pseudo-Chrysostom" (noted in COMMENTARIES.md). It needs the same visible notice.

## 6. Treasury of David (added during the review)

A very welcome addition for preaching and for the sick and sorrowing. The Psalm 23, 51 and 88 data look right, with exposition first and the notes and hints marked to fold away. Its pane was not run.

- **P2, confirmed: verse 1 exposition is missing in some psalms.** Psalms 71, 110 and 119 begin their exposition at verse 2. I checked those three in the CrossWire module itself, so the gap is upstream. In all, 22 psalms have at least one verse (36 verses) with no "Exposition" entry; some may simply be grouped with a neighbour, and I did not check the other 19. Psalm 110:1 matters greatly for preaching Christ. Compare with a printed copy, and say so in the pane until fixed.
- **P2, read: the source's terms are still unread.** [COMMENTARIES.md](../COMMENTARIES.md) says to open `archive.spurgeon.org` in a browser before adding this work. The book is public domain and CrossWire labels the module so, but someone should read those terms before release, given your "nothing that needs permission" rule.
- **P3, confirmed: size.** Psalm 119 is one file of 1.4 MB, slow on a weak phone connection. Items 3 and 8 (opening at the verse, showing credits) apply here too.
- **Doctrine.** Spurgeon is orthodox. The "quaint sayings" quote many other writers whom I did not check one by one.
