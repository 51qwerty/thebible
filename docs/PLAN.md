# Implementation plan for FEATURE.md

> **Historical document.** This plan predates the move to Cloudflare. Its hosting and size figures are out of date. For current work, see the [to-do list](TODO.md).

Written 2026-12-14 from a review of branch `enhance_scroll` and five planning passes. Phase 1 and the deploy alignment (phase 0, item 2) are built but not yet checked in a browser; the rest is not started.

The site already fits the goal: plain HTML, CSS and JavaScript reading JSON that `scripts/build.py` generates from `content/`. A `--strict` build passes (332.8 MB, 4,673 files). There is no test suite, and no headless browser was found, so interface changes need checking by hand.

## Order of work

| Phase | What | Why here | Rough size |
|---|---|---|---|
| 0 | Fix existing defects | Later features build on them | small to medium |
| 1 | Continuous scrolling | Independent; can run alongside phase 0 | 250-350 lines |
| 2 | Licensing and provenance | New content should arrive with rights data | medium |
| 3 | Make room | Needed before large content | medium |
| 4 | Cross references, commentaries, sermons | | cross refs small, sermons large |
| 5 | Places, maps, archaeology | | about 1,400 lines plus research |
| 6 | Original texts and manuscripts | Depends on the Hebrew re-import | medium to large |

## Phase 0: existing defects

1. **The Hebrew text is damaged** (checked). `content/original/wlc/text.json` files Ezekiel as `Ez`, so `Ezek` has no Hebrew. `Mal.4.6` holds 561 words and `Joel.3.21` holds 271. The likely cause is Hebrew verse numbering cut to English verse counts. Re-import from [OSHB](https://github.com/openscriptures/morphhb) at a pinned commit, map to English numbering, and test that no word is lost or duplicated. Saved highlights in affected verses may move.
2. **Deploy naming (done).** The workflow's `prod` and `stage` tags and `/staging/` path are the standard; the app, service worker, `release.sh` and deploy docs now match. `pages_plan.py` and `pages_assemble.py` are no longer referenced and can be deleted. There is still no `ci.yml` and no automatic size check.
3. **License metadata is wrong or missing** (first item checked, the rest from review):
   - `greek.js` says CC BY-SA; the lexicon's `meta.json` says public domain.
   - `webster1828` appears to be the 1913 Webster's.
   - WLC tagging likely requires CC BY attribution.
   - `asv`, `darby`, `web`, `ylt` and `vulgate` have no source recorded.
4. **Small bugs:** verse ranges that cross chapters show no text (`refs.js` `parseOsis`, `reflist.js`); `manuscripts.js` matches `John.1` against `John.10`.
5. **Repository cleanup**, only after a good deploy: `Backup/` is about 320 MB; `DEPLOY.md` and `SOURCES.md` are duplicated at the root. The repository is meant to be self-contained: upstream files are in `sources/` and converted texts are committed.

## Phase 1: continuous scrolling (built)

On by default. The reference box and link follow the chapter being read (not the verse).

- A per-pane "continuous" toggle. A new `viewers/scroller.js` loads chapters as you approach the top or bottom, keeps about five (three word-by-word), and holds the reading position itself.
- `bible.js`: split `render()` into one section per chapter. The verse menu and cross-reference buttons must take book and chapter from the clicked verse.
- `main.js`: a scroll updates the shared passage without redrawing the pane being scrolled. Only user input reports position, so two linked panes cannot bounce.
- `step()` skips books the pane's texts lack. A failed load shows Retry instead of "does not include this book".
- On phones, a continuous pane needs a fixed height and its own scrolling.
- Main risk: scroll jumps on iOS when adding chapters above. Fallback: load downward only, with a "Previous chapter" button.

## Phase 2: licensing and provenance

- One schema for every content type, used by all later phases: `rights` (license and credit per part: text, tagging, images), `provenance` (the chain from original work to this site) and `verification` (`verified`, `upstream-claim`, `unverified`).
- `config/licenses.json` turns each license into plain answers: may I copy, share, sell or change it, and must I credit it.
- `build.py` warns on missing data first, then enforces it. `NOTICE.md` and the Sources pane cover all content, not only Bible texts.

## Phase 3: make room

Production and stage are published together: about 666 MB of the 1 GB GitHub Pages limit.

1. Write large new content as `.json.gz` and unpack in the browser.
2. Let stage reuse production's data files where the content hash matches.
3. If still tight, disable duplicate editions (`*-ob`, `*-fr`) or move large sets to a separate Pages repository.

Never commit manuscript or archaeology image collections; link to their hosts.

## Phase 4: study resources

"William Henry" in FEATURE.md is taken to mean **Matthew Henry**.

- **Cross references:** [OpenBible.info](https://www.openbible.info/labs/cross-references/) (CC BY, about 340,000 links). `admin.py` already imports it; replace the six-verse sample.
- **Commentaries:** Matthew Henry, JFB, Spurgeon's *Treasury of David* first. The viewer exists; shard by chapter.
- **Sermons:** a new content type and viewer indexed by passage. [spurgeon-json](https://github.com/elcafe7/spurgeon-json) has 3,561 sermons, but its text comes from Spurgeon Gems PDFs with that publisher's insertions, so settle the rights first. Search by passage and title only at first.
- `sources.py` assumes every source is a Bible text and needs to dispatch on type.
- Transcriptions can carry their own terms even when the work is public domain (CCEL asks permission to republish).

## Phase 5: places, maps, archaeology

- **Places:** [OpenBible geocoding](https://github.com/openbibleinfo/Bible-Geocoding-Data) (CC BY 4.0) gives places, verses and confidence scores. Link verse to place and place to every passage.
- **Route maps:** SVG generated at build time over a [Natural Earth](https://www.naturalearthdata.com/) coastline, with reconstructed legs dashed. Start with three to five routes.
- **Interactive map:** the built-in offline map by default; an opt-in online map (MapLibre with [OpenFreeMap](https://openfreemap.org)); an "Open in Google Maps" link per place. An embedded Google map needs an API key and a billing account.
- **Tribal areas** such as Naphtali: no open boundary data was found, so we would draw our own approximate shapes.
- **Archaeology:** a new type where every entry needs citations, records authenticity separately from its link to the passage, and shows both positions when disputed. Research and review is the largest cost.

## Phase 6: original texts and manuscripts

| Use | Do not bundle without a decision |
|---|---|
| OSHB Hebrew and Aramaic, [Byzantine](https://github.com/byztxt/byzantine-majority-text), [Textus Receptus](https://github.com/byztxt/greektext-textus-receptus), Brenton Septuagint | Rahlfs, Peshitta and Dead Sea Scrolls datasets (NonCommercial) |

- Aramaic is already inside the Hebrew text; tag it per word.
- Choose the edition per language instead of taking the first that covers a book, for both reading and concordance.
- Keep English references as the site's ids and remap other editions at build time.
- Manuscripts: show the Leningrad Codex images inline (marked public domain; check each file). Link out to Sinaiticus, Bezae, Vaticanus, Aleppo and the Dead Sea Scrolls.

## Decided

- Deploy with `prod` and `stage` tags, as the workflow does.
- Continuous scrolling on by default, with the reference following the reader.
- No commercial use planned; the project may become a non-profit. NonCommercial sources are therefore usable in principle, but being a non-profit does not by itself satisfy such a license: check each one's terms, and keep them separately labeled.
- "William Henry" means Matthew Henry.

## Decisions still needed

1. Are share-alike sources acceptable?
2. Is an opt-in online map enough, or must it be Google, with a billing account?
3. Who reviews archaeology entries and manuscript page mappings?
4. Where did the hand-added Bibles, lexicon, dictionary and Nestle files come from?
5. May `Backup/` be removed?

## Confidence

License and size figures for outside sources come from web research that was not rechecked, and several pages could not be fetched. Read each source's own terms before adding it. Line counts are estimates.
