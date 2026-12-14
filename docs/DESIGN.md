# Redesign: evaluation and decisions

## Where we started

The first static draft was a single reader with two lookups. The database version was better in three ways: a word-study pane, verses laid out in line with other material, and widgets that could be opened and closed. The sketch asks for a library of content grouped by type, where choosing an item opens a viewer with its own search and navigation. A Bible viewer should accept another version dragged in, so the two read as an interlinear. A clicked word should show its definition, the Hebrew or Greek Strong's number and its meaning. Some versions carry red-letter text and cross references. Everything must stay static, and an admin must be able to add content easily.

The sketch puts the library on the left, but the written request says right. The default is **right**, with a Settings switch to move it left.

## Three readers walked through the same tasks

Each reader tried the same five tasks: read a passage, understand a key word, see where else a word or verse is used, compare translations, and take something away.

### The biblical studies professor

*Tasks: prepare a lecture on the Hebrew word behind "created" in Genesis 1:1, check a disputed reading, cite precisely.*

| Finding | Design response |
|---|---|
| Needs the Hebrew and Greek text itself, with a Strong's number on every word, not an English gloss. | `original` content type: word-tagged Hebrew (WLC/OSMHB) and Greek (Nestle 1904), shown **word by word** with the original, a short gloss and the Strong's number. |
| Needs to know how often and where a lemma occurs. | A concordance built at build time from the tagged originals. "Where else is this word used?" lists every verse, with text from any chosen version. |
| Needs to compare editions and see variants. | **Compare original editions** marks the words that differ between two editions in the same language. It needs a second edition to be installed. |
| Distrusts anything inferred. | Every link from an English word to an original word is labeled by how it was obtained: *exact* (the text is word-tagged), *matched* (inferred from this verse's original words) or *possible* (from KJV usage only). |
| Needs reproducible references. | OSIS ids everywhere, a shareable link for the whole workspace, and every dataset showing its source and license. |
| Needs searching by lemma. | Search accepts `H430` or `G26` and finds verses by Strong's number. |

### The pastor writing a sermon

*Tasks: set up a passage with three translations, find the key word, trace the theme through Scripture, carry notes away.*

| Finding | Design response |
|---|---|
| Wants several translations visible at once, and a layout that stays put. | Drag versions onto a Bible pane to stack them line by line, or choose side by side. The workspace (open panes, layers, passage) is saved and can be shared as one link. |
| Wants to follow a theme. | A **Cross references** pane walks references with a Back button. Verses with references show a marker in the text. |
| Wants words of Jesus identifiable at a glance. | Red-letter display, switched on per pane. |
| Needs to take material out. | The verse menu copies a verse with its reference. The Notes pane copies the passage together with notes and highlights as Markdown. |
| Works under time pressure. | `/` jumps to the passage box. The passage box understands "John 3:16", "1 Cor 13" and "Gen.1.1". |
| Wants to project or print later. | Text size control. Print styling and large-text presentation mode are not built yet (see Roadmap). |

### The layperson

*Tasks: read a chapter, find out what a word means, see what a verse connects to, without any jargon.*

| Finding | Design response |
|---|---|
| The first screen must not be a toolbox. | The app opens to one Bible pane. Everything else is in the library, named in plain words. A welcome card appears only when no pane is open. |
| "Strong's", "OSIS", "lemma" mean nothing. | The first thing shown for a word is its plain meaning. The technical number is secondary. |
| Does not know what is certain and what is guessed. | Plain-language notes say how a link was found ("matched by looking at the original words in this verse"). |
| Phones. | On narrow screens the library becomes a drawer, panes stack, and word taps still work. |
| Needs forgiving navigation. | Prev/next chapter buttons in every Bible pane, and a passage box that accepts common spellings. |

## What all three share, and where they pull apart

- **Everyone needs word study one click from the text.** Clicking any word opens a word-study pane automatically.
- **Power must not cost simplicity.** Panes open only on request. Original-language views, comparison and the concordance are opt-in. Defaults suit the layperson, and the professor's tools are one library click away.
- **Honesty about certainty matters most to scholars and is least visible to laypeople.** It appears as a short, plain note under each word result.

## Architecture (all static)

```
content/<type>/<id>/meta.json + data files   ← the only thing an admin edits
scripts/build.py                               ← validates and writes site/data/ (sharded JSON)
site/                                          ← plain HTML, CSS and ES modules; no framework, no build step for JS
```

- **Library** groups: Bible Versions, Word Study, Original Languages, Translations, Geography, Original Manuscripts (the sketch's order), then Cross References, Commentary and My Study.
- **Panes** are free-form: drag a pane by its header, resize it from its corner, fit it to the full width, collapse it, or use Settings > Arrange panes to tidy them. Sizes and positions are remembered. On narrow screens panes stack.
- **Viewers** are modules registered by content type. Each viewer has a toolbar with its own search and navigation and responds to a shared passage. A pane can be unlinked from the shared passage to browse separately.
- **Loading:** `manifest.json` lists the library. A chapter is one file per book. A Strong's entry is one of ~100-entry shards. Webster's is sharded by first two letters (three for very common prefixes). The concordance is sharded by number. Files carry a content hash in the query string, so browsers and the service worker cache them for good.
- **Client-side merge:** versions are joined by verse number; commentary entries are matched by verse-range overlap; the collation diff and the verse-constrained word matching are computed in the browser. The server never sees a query.
- **Search** scans the book files in the browser (one version, scoped to book, testament or Bible), so adding a version needs no index.

## Interlinear and word study, and what is honest about them

True word-for-word alignment between English and Hebrew or Greek needs a text that carries it. The old project's position-based alignment was found to be unreliable, so this design does not guess.

1. **Word by word** uses the tagged Hebrew or Greek text directly: original word, gloss, Strong's number. Switching to "Word by word" picks the right original (Hebrew for the Old Testament, Greek for the New) automatically. The gloss under each word is the English word *of the version you are reading* that renders it, found by comparing the KJV renderings in the lexicon with that verse's words ("God" under H430, "created" under H1254). When no English word of the verse matches, the dictionary meaning is shown in italics, and words with no English counterpart (such as the Hebrew object marker) are labeled as such.
2. **Clicking an English word** in an untagged version is matched to the original words *of that verse* whose KJV renderings include the English word. Renderings that appear only in parentheses in Strong's ("God (gods)") rank below main renderings, and long parenthetical notes are ignored so that words such as "the" do not attach to unrelated entries. This is usually decisive (God in Genesis 1:1 resolves to H430) but is labeled as inferred.
3. **If an English text is word-tagged** (import a Strong's-tagged KJV; see ADMIN.md), clicks become exact and the labels say so.

## Verse numbering

References are English (KJV) everywhere: passages, highlights, notes, cross references and the concordance. Texts keep their own numbering in `content/`, and the build converts it (`scripts/versify.py`), labelling each verse whose number changed.

## Third-party texts and stage/production

**Texts from other projects are described and kept.** `config/sources.json` pins each repository to a commit and records license, credit and notes per text; the files used are committed under `sources/`, and `sources.py` converts them into the same tagged format everything else uses; the converted output is committed too. A reader can see where every text came from and under what license (the Sources and Licenses pane, the credit line under the verses), and a scholar can rely on a text not changing silently. Texts are grouped by language in the library, and only languages and scripts the site has been checked with are rendered with word lookups: plain, non-English text is not made clickable, because the Strong's lookup there would be wrong.

**Production and stage share one Pages site** (`/` and `/staging/`) because Pages cannot hold two independent deployments. Each deploy rebuilds both from git, production from the `prod` tag and stage from the `stage` tag. Stage has its own storage keys and cache name.

## What is not finished

- The KJV you already have is not word-tagged. Several of the added English texts (BSB, WEB British, Douay-Rheims) carry Strong's tags from their sources, but those are noisy and are labeled so (SOURCES.md).
- Red-letter data ships only for a few demonstration verses. Full data must be supplied.
- Cross references ship as a six-verse sample. Importing the OpenBible.info set is a one-line command.
- The map's base image shows modern coastlines, rivers and lakes (Natural Earth, drawn by `scripts/basemap.py`). About twenty well-known places are included as a starter.
- Greek words in the Nestle data carry no punctuation, because the source has none.
- Manuscript images are supported as links only; there is no zoomable image viewer.
- Words in the text can be clicked but not tabbed to; the lookup box is the keyboard path.

## Roadmap

1. Import a Strong's-tagged KJV and full red-letter data.
2. Import the full cross-reference set.
3. Add a Byzantine/Textus Receptus Greek edition to activate comparison.
4. Add a print-friendly view and a large-text presentation mode.
5. Add more places.
6. Add commentary (the viewer is ready; data is needed).
