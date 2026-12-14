# Lay reader review, round 2 (2026-12-14)

Reviewed: the working tree, including the uncommitted Torrey, Smith and Clarke additions. `build.py --strict` passes. A `content/commentary/treasury-of-david/` folder appeared while I was working; it is not covered here.

**How checked.** I ran the site's real JavaScript in Node with a home-made stand-in for the browser page, set to "phone". "Confirmed" means I saw it that way or in the built data. "Read" means inferred from the code.

**Not seen.** No browser was used, so layout, touch, scroll position, zoom, images, offline use and copying to a real clipboard are unchecked. Of `/staging/` I checked only that it answers and that its `main.js` handles closing the Library.

## Most important

1. "Commentary" in a verse's menu often shows a different verse from the one you chose.
2. On a phone, tapping a Bible reference in Torrey or Smith appears to do nothing.
3. The warning about Clarke's teaching on Christ cannot be seen on a phone.
4. "The verse about not worrying" still cannot be found by typing "worry" into the main box or the KJV search.

## 1. Earlier findings

| Earlier finding | Status | Notes |
|---|---|---|
| P1 Library stays over the opened pane | **Fixed** | Confirmed in code; needs a phone check. |
| P1 Second word tap does nothing | **Fixed** | Confirmed: the Word Study pane is scrolled to. |
| P2 Ways of typing a passage | **Fixed** | Confirmed. "john316" and "John 99" now show a message. |
| P1 Words not reachable by keyboard | Open | `bible.js` still makes plain spans. Read. |
| P1 Keyboard focus invisible | Open | `app.css:31,62,96,97,107,112` unchanged. Read. |
| P1 One visit does not make it work offline | Open | `sw.js` unchanged. Read. |
| P2 Popups and redraws strand keyboard users | Open | Read. |
| P2 Shared link replaces your place and panes | Open | Confirmed: a saved BSB at Psalm 119 became the sender's four panes at Matthew 6 (`main.js:319-327`). |
| P2 "A+" does not enlarge most text | Open, matters more | The new commentaries and dictionaries ignore it too (`app.css:99,116`). Read. |
| P2 Load failure says "run python3" | Open | `main.js:351-353`. Read. |
| P3 Import by keyboard; Reset without asking; phone zoom and small targets | Open | Read. |
| Start screen for a first visit | Open | Confirmed: opens KJV John 1, no welcome. |
| Book and chapter picker; reading plans; bookmarks and "My places" | Open | Confirmed absent. |
| Continue where you left off (verse) | Open | `main.js:44` still saves no verse. Read. |
| Recommended plain version, duplicates hidden | Open | Confirmed: King James first; "(open-bibles)" and "(Fordham JSON)" copies still listed. |
| Short definition popup | Open | Confirmed: a tap opens a full Strong's card. |
| Plain wording and help page | Partly | Commentary group now filled. "Strong's", "Lexicon", "pane" and the rest unchanged. |
| Offline download and home-screen install | Open | No manifest in `index.html`. |
| Bottom sheet and "Back to reading" | Open | Read. |
| Share this verse | Partly | A verse menu has "Copy link" and "Copy verse" (confirmed), but no phone share sheet, the copied text has no link, and the link carries your whole layout. |

## 2. New problems, most serious first

### High

**N1. "Commentary" shows the wrong verse.** Confirmed. `bible.js:259`, `commentary.js:31-39`, `main.js:200-203`.
- After reading to Matthew 6 and choosing verse 34, then "Commentary: Clarke", I got the whole chapter from verse 1 (about 67,000 characters).
- After going to Matthew 6:25 and then asking about verse 34, I got the comment on verse 25.
- The commentary follows the reference box, not the verse you tapped. This affects Henry and Clarke alike, whether or not the pane was already open.

**N2. References in the dictionaries seem dead on a phone.** Confirmed. `wordstudy.js:126-135`, `main.js:26-39`.
- Tapping "Heb 13:5" in Torrey changed the Bible pane above but did not scroll to it.
- The same path serves Strong's "Where else is this word used?", cross references and map references (read).
- There is no Back button, so the place you were reading is lost.

**N3. Clarke's caveat is invisible.** Confirmed. `scripts/sword.py:41-45`, `library.js:34`, `commentary.js:44`, `sources.js:13`.
- The note that Clarke rejected the eternal Sonship of Christ is only a hover tooltip on the Library row. Phones have no hover.
- The commentary pane shows only the name, "Public domain" and a source link.
- "Sources and licenses" lists no commentary or dictionary at all.
- A churchgoer would read Clarke as simply trustworthy. The project asks for Nicene alignment, and on this point he departs from it.

### Medium

**N4. Tapping any word wipes the dictionary entry you were reading.** Confirmed. `wordstudy.js:168`, `main.js:283-286`.
- With Torrey open at "Care, Overmuch", tapping "body" in the text replaced it with "No entry for “body”".
- The page scrolls to Strong's, not to the dictionary that changed.

**N5. Everyday words find nothing.** Confirmed. `bible.js:312` and the Torrey headings.
- Main box: "worry", "do not worry" and "be anxious for nothing" give "Could not find… Try a form like John 3:16".
- KJV search: "worry" and "anxious" give no matches. BSB does say "worry", but a newcomer will not know to switch.
- Search still starts at "This book".
- Torrey has the right topic, "Care, Overmuch", but "worry", "anxiety" and "grief" give "No entry".
- Torrey is filed under "Word Study", where nobody looking for comfort will go.

**N6. Commentary is overwhelming for one verse.** Confirmed in data.
- Matthew Henry on John 3:16 is one section on verses 1-21: about 10,000 words, opening at the top.
- On Matthew 6:34 it is about 5,400 words.
- Clarke is verse by verse but full of untranslated Greek and Hebrew.
- Clarke on Matthew 6:23 shows nothing at all.

**N7. Word study can lead with the wrong word.** Confirmed. `wordstudy.js:80-97`.
- John 1:1 "Word" lists the Greek for "say", "announce", "saying" and "logical" before *logos*.
- Philippians 4:6 "careful" still offers only *phrontizo*, not the word that is in the verse.

**N8. The study card is hard to read.** Confirmed.
- At its head is a list of every Bible by code (KJV, ASV… KJV, ASV…), about 47 entries, with repeats (`wordstudy.js:70`).
- Then come "All KJV renderings (alphabetical, not by frequency)", "(be, have) care(-ful)" and "Origin: from G3308".
- Webster's "thought" begins "imp. & p. p. of Think".

### Low

**N9. Torrey's sub-points look broken.** Confirmed. In 583 of 628 topics some lines start with a stray ". " (for example ". The mercy of God"). "See PRAYER" is not a link. `scripts/sword.py`, `entry_text`.

**N10. Smith has stray spaces** such as "perishin , the Aramaic form" (706 entries have a space before punctuation). Confirmed. Some of this may be in the source.

**N11. Phone toolbar crowding.** Read. The Bible pane has a title bar, version chips, a layout list, three tick boxes and Search. Opening search results adds up to 14rem more that does not scroll away (`app.css:77,86`), leaving little Bible on screen.

**Size.** The build is 378.7 MB, so staging plus production is about 757 MB of the 1 GB limit. Confirmed for one build.

## 3. Improvements, in plain words

In order of value for an ordinary reader:

1. When I tap a verse and ask for commentary, show that verse. If the section covers many verses, say "This section covers verses 25-34" and jump as near to mine as you can. Offer a short summary first.
2. When I tap a reference anywhere, take me to the verse, highlight it, and give me a "Back" button. The phone's own Back button should work too.
3. Put a plain notice at the top of Clarke, not in a tooltip. List every commentary and dictionary under Sources. If the notice is not enough for the Nicene rule, leave Clarke out.
4. Make one search box. A reference goes to the passage; anything else searches the whole Bible and topics. Treat "worry", "anxious" and "take no thought" as the same idea, and say "Did you mean the topic Care, Overmuch?"
5. Do not replace what I am reading in a dictionary because I tapped a word. Offer "Look up 'body' in Torrey" instead.
6. On a word tap, show one short sentence in plain English first, with "More" for the Greek and Hebrew. Keep the version list short.
7. Rename "Word Study" to something like "Look things up", or give Topics its own group.
8. Add "Share" to the verse menu using the phone's share sheet: the words, the reference, the version and a link to just that verse. A friend opening it should keep their own layout.
9. A first screen with four big buttons: Read, Find a verse, Today's reading, Bigger text. "Bigger text" should enlarge everything.
10. "Read aloud" using the phone's built-in voice. It needs no download.

## 4. Resources to add

| Resource | Why a lay reader wants it | Where | Licence, and how far checked |
|---|---|---|---|
| OpenBible.info topic votes | Answers "verses about worry". 6,714 topics; "worry" gives Phil 4:6-7, 1 Pet 5:7, Prov 12:25, Matt 6:25-34. About 2 MB unpacked, references only. | https://a.openbible.info/data/topic-scores.zip | CC BY 4.0: stated in the file header and linked from the topics page. Downloaded and sampled. Topics are crowd-voted, so keep a reviewed list. |
| Bagster, *Daily Light on the Daily Path* | A short morning and evening reading made only of Bible verses. About 300 KB. | https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/Daily.zip | "Public Domain" per the module's own settings file; source bf.org. Uses the same format `sword.py` already reads for Torrey. Text not inspected. |
| Spurgeon, *Morning and Evening* | Plain daily devotion. | same folder, `SME.zip` | "Public Domain" per settings file, but sourced from CCEL, which the project treats as needing a decision. Text not inspected. |
| Easton's Bible Dictionary | Shorter and plainer than Smith. | same folder, `Easton.zip` | Same: "Public Domain", CCEL source. Text not inspected. |
| M'Cheyne reading plan (1842), plus a simple "Gospels in 90 days" | Today's reading with ticks. | The chapter lists can be typed into the repository. | Public domain by age; no source file checked. |
| Tyndale Open Study Notes | Modern, plain, short notes on hard verses. The best answer to "what does this mean?". | Publisher's open release; see https://freely-given.org/OBD/TOSN/details.htm | CC BY-SA 4.0 according to a web search summary of that page. I could not open the page or find the original download, so verify first. Check size and doctrine too. |

Heretical or cult sources: none of the above, as far as I know their authors and publishers. I did not review their full text.
