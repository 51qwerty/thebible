# Lay reader review: content to add (2026-12-16)

## Scope

I read the repository as someone who reads the Bible at home on a phone. I did not use a browser or open the live site, so layout, touch, and offline use are unchecked. The checkout was `phasec_hostingandcontent`; `git diff --stat` showed no `content/` or `site/` differences from `dictionaries_and_supportingdocs`.

Much of my earlier review (`layman.md`) is now marked done, such as topics, reading plans, Daily Light, and a book picker. I did not retest those fixes.

**I checked no licences online.** Every licence claim for a new source is unverified.

## Content to add, most valuable first

| # | What to add | When I would open it | Candidate source (unverified) | What could confuse or mislead |
|---|---|---|---|---|
| 1 | **A one-screen introduction to each book**: who, when, to whom, what kind of writing, main points, where it fits in the story. Now each book has one sentence. | "I'm starting Leviticus. What is this?" | Write our own. Or Tyndale Open Study Notes book introductions (CC BY-SA 4.0). | Disputed authors and dates stated as fact. Say "traditionally" and "scholars differ". |
| 2 | **Short plain notes on hard verses.** Henry is very long, and Clarke and Keil & Delitzsch are technical. | "What does 'camel through the eye of a needle' mean?" | Tyndale Open Study Notes; unfoldingWord Translation Notes (CC BY-SA 4.0, written for translators). | Readers may treat notes as Scripture. Label them and check them against the Nicene creed. |
| 3 | **A plain glossary of Bible words**: atonement, grace, justification, covenant, Pharisee, Selah. Smith has no entry headed "atonement", "grace", "justification", or "gospel". | I meet the word while reading and tap it. | unfoldingWord Translation Words (CC BY-SA 4.0); Easton's Bible Dictionary (public domain; check the digital copy's terms). | A modern dictionary sense differs from the Bible sense. Some definitions take a side between churches. |
| 4 | **"New to the Bible?" guide**: Old and New Testament, chapter and verse numbers, why translations differ, italics, the Apocrypha, where to start. | My first visit, or a friend asks where to begin. | Write our own, about six short pages. | Apocrypha: say plainly that Catholic, Orthodox, and Protestant churches differ. |
| 5 | **Where to find well-known passages and stories**, including parables and miracles: Good Samaritan, Prodigal Son, Ten Commandments, Lord's Prayer, Christmas. Find Help covers feelings and needs, not stories. | "Where's the bit about the prodigal son?" | Our own list in the guide format. | Accounts differ between Gospels. List all of them without merging. |
| 6 | **The story of the whole Bible** in about 12 steps with a simple timeline and links. | "Did David come before or after Moses?" | Our own text; dates from Theographic (CC BY-SA 4.0, already used). | Ancient dates are estimates and some are disputed. Smith prints old dates such as "B.C. 1573" for Aaron. |
| 7 | **Money, weights, distances, time, and feasts** on one page. Smith has some entries, but I have to know the word. | "How much is a talent?" "What is the sixth hour?" | Our own table, checked against two references. | Modern money equivalents go out of date. Give days' wages. |
| 8 | **Christian year readings**: Advent, Christmas, Holy Week, Easter, Pentecost. | In December, or in the week before Easter. | Our own passage lists. | Churches keep different calendars and Easter dates. Holy Week order is partly reconstructed. |
| 9 | **More reading plans**: chronological, M'Cheyne, New Testament in 90 days, Proverbs in a month. | After I finish the first month. | M'Cheyne (1842, public domain by age); type in chapter lists. | "Chronological" order is an opinion. Say so. |
| 10 | **Who's who and family trees**, telling apart people who share a name. | "Which Mary, James, or Herod is this?" | Theographic people data (CC BY-SA 4.0). | Some identifications are debated, and the two genealogies of Jesus differ. |
| 11 | **Spurgeon, _Morning and Evening_**: a short devotional with commentary. Daily Light is verses only; the sermons are long. | Five quiet minutes before work. | CrossWire `SME` module (public domain; CCEL-derived, check terms). | Old language; one preacher's view. |
| 12 | **Heidelberg Catechism** beside the existing confessions. It is warm and personal. | "What do Christians believe about comfort?" | Creeds.json (already used; check this text's terms). | It is Reformed, and like the other confessions, not what every church teaches. |
| 13 | **Audio Bible** in one plain version. | While driving, or with tired eyes. | World English Bible recordings (claimed public domain). | Audio may not match the text on screen. Large files and mobile data use. |
| 14 | **A few reviewed pictures and diagrams**: tabernacle, temple, a first-century house. | "What did this look like?" | Openly licensed images, each checked separately. | Artists' guesses look like evidence. Label reconstructions. |

## Existing content that is hard to find or understand

These come from reading the code.

1. **Find Help is hidden.** The start screen (`ui/start.js`) has no button for it or for Daily Light. The top box says "Go to a passage", so I would not type "worry" there.
2. **Topic words must match exactly.** "worry" opens a topic, but "worry about money" shows "Could not find". Bible search does not suggest a topic.
3. **The help page omits** topics, Daily Light, reading plans, sermons, and maps.
4. **Two similar Library groups**, "Topics, Creeds and Reading" and "Topics and Dictionaries", and two things called topics (Bible Topics and Torrey). Both sit below the Bible versions list.
5. **"Needs the owner's pastoral review"** appears on every topic page. I do not know who the owner is. Try "These lists have not been checked by a pastor."
6. **The verse menu is long**, with up to five commentaries and no hint which is short or plain. "SBLGNT notes" is Greek variant notes, listed as a commentary. Put Henry first, say "(long)", and file the Greek notes under study tools.
7. **Names that mean nothing to me**: Keil & Delitzsch, Torrey, SBLGNT, Byz, Strong's, apparatus. Add a few plain words under each, as Bible versions already have.
8. **Daily Light** uses older wording with ". . ." gaps and dashes between verses, with references only at the end of each reading. Say this on its first screen.

## Suggested order

Ideas 1, 4, 5, 7, and 8 are small, need no new licence if we write them ourselves, and fit the existing guide format. They need a named person to review them. Fix finding items 1 and 2 first, or new guides stay hidden too.
