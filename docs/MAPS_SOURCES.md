# Sources for the map, journeys and regions

Rule (the owner's): this site does not generate geographic or itinerary data. Every coordinate, outline, verse link and
journey on the map is copied from a source below. What the site adds is labelled on the map and listed here under
"Derived by us". Raw files are kept unmodified in `sources/places/`; their SHA-256 (of the uncompressed bytes) is pinned in
`config/extras.json` and checked on every build. Records we could not use are listed in `docs/MAPS_UNMAPPED.md`
(generated). `python3 scripts/tests/places_verify.py <built data dir>` checks that counts, coordinates, verse links,
every proposed identification and its score,
Paul's lines and the region outline files in the output equal the raw sources.

## Used

| Source | URL and pin | Licence | Contents | Used for |
|---|---|---|---|---|
| OpenBible.info Bible Geocoding Data | https://github.com/openbibleinfo/Bible-Geocoding-Data, commit 7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f; `data/ancient.jsonl`, `geometry/*.geojson` | CC BY 4.0 | 1,341 ancient places, identifications with confidence scores, every verse naming each (many translations), confidence-banded outlines for regions | Places (1,274 of 1,341 usable here), verse links, 187 region outline files (all places typed "region"), copied byte for byte |
| Theographic Bible Metadata | https://github.com/robertrouse/theographic-bible-metadata, commit 4886c5adb73e2237463cc35d3e97cb4a8614fabd; `json/events.json`, `places.json`, `verses.json`, `geo/pauls_journeys_all.geojson`, `LICENSE` | CC BY-SA 4.0 (share-alike: the map's derived data must stay under CC BY-SA 4.0 with attribution; it also asks that its own sources be credited) | 501 events (title, date, participants, locations, verses), 1,298 places with coordinates and verse links (coordinates chosen from OpenBible and Recogito matches), Paul's journeys: 44 stops with verses and 67 drawn route lines (stops: Digital Atlas of the Roman Empire links; routes after Wilson 2009 and Thompson and Wilson 2016) | Jesus's movements by passage (events with Jesus as participant), Paul's journeys, 37 places OpenBible lacks |

Licence caution: CC BY-SA means the combined map data (`places.json`, `journeys.json`) is offered under CC BY-SA 4.0; text of the
site is separate. The owner confirmed on 2026-12-15 that this is acceptable. Code is not affected.

## Evaluated, not used

I could reach only github.com from the build machine, so the licences of the following are from memory and should be
checked by the owner before any use.

- **Pleiades** (pleiades.stoa.org): gazetteer of ancient places, CC BY (recalled as 3.0); no verse links. Theographic already carries its identifiers for 258 places; not needed separately.
- **Wikidata**: CC0 coordinates and identifiers; no verse links, no itineraries. Theographic carries the identifiers.
- **Ancient World Mapping Center (UNC)**: Barrington Atlas based vector data (provinces, roads, cities); recalled as CC BY or CC BY-NC (unverified, a non-commercial term would block use). Covers the Roman world, not Old Testament tribes. Not used.
- **Digital Atlas of the Roman Empire (DARE)**: coordinates of Roman places; its links appear as the source of Paul's stops in Theographic. Not fetched.
- **Theographic `geo/bible-places.geojson`** (3 MB, same licence): points with "part of" links to tribal territories, but no polygons. Not used beyond what `json/places.json` already holds.
- **Digital Manna** place encyclopedia: a source behind Theographic; not fetched.
- A dataset of Jesus's movements by passage other than Theographic's events: none found. Paul's journeys by passage: only Theographic's.

## Where nothing exists

- **Tribal territories (Joshua 13-19)**: no sourced polygons found. OpenBible has points for the tribal regions and outlines only for some regions (Galilee, Samaria, Judea, Ephraim and others, shown under "Region outlines"). The 13 hand-drawn polygons were removed.
- **Exodus and wilderness route**: no sourced geometry found. The hand-drawn route was removed. The places OpenBible names in Exodus and Numbers still appear under "Map of this book".
- **Old Testament journeys** (Abraham, Jacob, the kings): Theographic events give a location per event but only the Jesus chain is built into a route; others can be added the same way (a person id) if wanted.

## Derived by us (labelled on the map)

1. **Jesus: order of mention, not travel.** Events, places and verses are Theographic's. Each segment pairs the place of one event with the place of the next event in the source's text order (verseSort), and draws a straight dashed line. It is the order of the events in the text, not a verified itinerary. Events with more than one location are chained in the order the source lists them.
2. **Paul's lines and stops**: unchanged from Theographic. Which stops a line joins is found from its end points (within 0.05 degrees of a stop); the passage of a segment is that of the stop it reaches. 8 of 67 lines have an end near no stop and carry no passage.
3. **Order of mention** (optional grey dotted line): the places named in the chapter or book, in verse order, from the OpenBible verse links. Not a verified itinerary.
4. OpenBible's place position is the identification with the best confidence score that has a position (all proposals are
   listed, see below); verse links outside the KJV numbering used here (apocryphal books) are listed as left out.
5. 19 one-sentence notes in `config/places.json` ("Birthplace of Jesus and of David") are prose written for this site, not geography.

## Identifications and scores

Each OpenBible place carries `ids`: every identification in `ancient.jsonl`, best score first, as `{d: description,
s: score.time_total, to: the resolutions' descriptions (only if they differ from d), use: the marker comes from this one,
at: which of several resolutions the marker is at}`. Markup tags are removed from descriptions; nothing else is changed.
The records left off the map (MAPS_UNMAPPED.md) are not listed.

The source's readme (same commit) says of `time_total` that it "is the same as the last value in `time_values` and, in
theory, reflects the confidence of current scholarship", and of those values that they are "derived from the vote scores"
and are "an integer best viewed as a fraction of 1000, where 1000 represents very high confidence". The data also holds
values below 0 and above 1000; they are shown as given. The score summarises published opinion; it is not archaeological
proof. The thresholds behind "Usually identified with", "Probably" (800, 500) and the hollow marker (below 500) are ours.

## Data model (`data/map/starter/journeys.json`)

- `events`: `{id, t: title, r: [runs], p: [place ids], y: start year}`; a run is `Matt.4.12` or `Matt.4.12-Matt.4.13`. Located events only; the others are in MAPS_UNMAPPED.md.
- `routes`: `{id, name, kind: "events"|"lines", derived, source, note, segs: [{from, to, r: [runs], ev | line}], stops?, lines?}`. `from`/`to` are place ids (kind events) or stop names (kind lines).
- `places.json`: places carry `geo` (a file name under `regions/`) when OpenBible has an outline; Theographic-only places have `src: "theographic"`.
- Lookup: `site/js/core/routes.js` (`segmentsIn`, `eventsIn`, `mentionOrder`), tested by `tests/routes.test.mjs`.
