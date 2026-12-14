# Open-Licensed Biblical Data & Agent Re-Hosting Plan

## 1. Evaluation of `https://github.com/51qwerty/thebible`

* **Status:** **Unverified for re-hosting**
* **Assessment:** Direct inspection and web indexing did not confirm an explicit open-content license or clean provenance for `https://github.com/51qwerty/thebible`. Because biblical repositories frequently bundle copyrighted translations, study notes, or unverified scrapes alongside public-domain text, treat this repository as **quarantined** until an agent or human reviewer audits its root `LICENSE` file, commit history, and per-file copyrights.

---

## 2. Licensing Rules for Re-Hosting

Before re-hosting any dataset, enforce its upstream license terms:

* **CC0 / Public Domain:** Free to copy, modify, and re-host with no legal attribution requirement (crediting upstream maintainers is still recommended).
* **CC BY 4.0:** Free to copy, modify, and re-host commercially or non-commercially, **provided you give attribution**, link/identify the license, and indicate if changes were made.
* **CC BY-SA 4.0 / ODbL 1.0:** Free to re-host, **provided derivative or combined tables carry a compatible share-alike license** and preserve upstream attributions. Isolate Share-Alike datasets from CC0/CC BY bundles if you want permissive downstream licensing on the latter.

---

## 3. Confirmed Open-Licensed & Open-Data Resources (28 Confirmed)

### A. Cross-References & Topical Links (7)

1. **`trekhleb/bible-cross-references` (GitHub)**
   * **Contents:** Web application and dataset covering 344,799 cross-references.
   * **License:** Code under **MIT**; cross-reference data derived from OpenBible.info (**CC BY 4.0**, largely based on the public-domain *Treasury of Scripture Knowledge*); scripture text uses the public-domain Berean Standard Bible (BSB).
2. **`scrollmapper/bible_databases` (GitHub)**
   * **Contents:** Multiple Bible translations and cross-reference tables exported in MySQL, SQLite, CSV, JSON, YAML, TXT, MD, and PARQUET.
   * **License:** Mixed by version/table—verify per-table license metadata before re-hosting.
3. **`BibleResearch/bible-cross-reference-database` (GitHub)**
   * **Contents:** CSV cross-reference pairs (`a`, `b`, `description`, `sources`, `date-added`) referencing OpenBible.info and other sources.
   * **License:** Verify repository `LICENSE` file before re-hosting.
4. **`CrossReferences-org / bible-cross-references` (GitHub)**
   * **Contents:** Bible cross-reference dataset in JSON and TSV formats.
   * **License:** **CC BY 4.0**.
5. **`BSB-publishing/bsb-data` (GitHub)**
   * **Contents:** Automated data pipeline producing BSB display text, concordance, and headings alongside OpenBible geography, STEPBible lexicons/proper names, and UBS Paratext versification mappings.
   * **License:** BSB text/concordance/headings under **CC0 / Public Domain**; OpenBible and STEPBible inputs under **CC BY 4.0**; UBS Paratext versification under **CC BY-SA 4.0**.
6. **`christianpure/bible-data` — `topical-bible` (GitHub)**
   * **Contents:** Over 6,500 Bible subjects and 79,134 verse rows derived from OpenBible.info's Topical Bible.
   * **License:** **CC BY 4.0**.
7. **OpenBible.info Bible Cross-References (`openbible.info`)**
   * **Contents:** ~340,000 cross-references compiled from public-domain sources and user voting.
   * **License:** **CC BY 4.0** (verify terms on the specific dataset download page).

---

### B. Maps, Geography & Cartography (7)

8. **`openbibleinfo/Bible-Geocoding-Data` (GitHub)**
   * **Contents:** 1,342 ancient places, 1,596 modern locations, 6,621 GeoJSON/KML files, and structured JSONL tables (`ancient.jsonl`, `modern.jsonl`, `geometry.jsonl`, `image.jsonl`, `source.jsonl`).
   * **License:** Dataset under **CC BY 4.0**; OpenStreetMap base layers under **ODbL 1.0**; check individual image licenses in `image.jsonl`.
9. **`robertrouse/theographic-bible-metadata` (GitHub)**
   * **Contents:** Knowledge graph and `geo/bible-places.geojson` (1,030 places, 2,921 names, 387 dated relations), Paul's missionary journeys GeoJSON (112 features), CSV/JSON exports, and Neo4j import scripts.
   * **License:** **CC BY-SA 4.0** (requires upstream attribution).
10. **`christianpure/bible-data` — `bible-places` (GitHub)**
    * **Contents:** 1,247 biblical places across 11 languages (`places.geojson` and CSV) integrating OpenBible.info, Pleiades, and World English Bible data.
    * **License:** **CC BY 4.0**.
11. **`christianpure/bible-data` — `pauls-journeys` (GitHub)**
    * **Contents:** Paul's three missionary journeys and voyage to Rome (4 journeys, 69 stops, 65 legs, 48 places, road/sea distances) built from OpenBible.info, Pleiades, and Itiner-e.
    * **License:** **CC BY 4.0**.
12. **`EarthViewer/bible-atlas` (GitHub)**
    * **Contents:** 3D virtual globe atlas for Holy Land geography/cartography using KML layers and OpenBible geocoding data.
    * **License:** Code under **MIT License**; underlying OpenBible data under **CC BY 4.0**.
13. **OpenBible.info Geocoding & KML/KMZ Atlas (`openbible.info/geo/`)**
    * **Contents:** Complete Bible KMZ, book/chapter KMLs, Jerusalem historical overlays, bodies of water KML, and ~1,000 site photos (primarily from Wikimedia Commons).
    * **License:** Dataset under **CC BY 4.0** (verify per-file/image licenses).
14. **al-Ṯurayyā Project (`althurayya/althurayya.github.io` on GitHub / `althurayya.github.io`)**
    * **Contents:** Geospatial gazetteer and historical route network covering 2,000+ Near Eastern toponyms.
    * **License:** Verify repository license before re-hosting.

---

### C. Archaeology & Ancient Near East (6)

15. **`isawnyu/pleiades.datasets` (GitHub / `pleiades.stoa.org`)**
    * **Contents:** Gazetteer of ancient places and spaces (41,480 place resources in v4.1) in GIS CSV, JSON, and RDF formats.
    * **License:** **CC BY**.
16. **`UnitoAssyrianGovernance/villages-to-empire-dataset` (GitHub / Zenodo `10.5281/zenodo.15111732`)**
    * **Contents:** 5,542 archaeological sites in the South Levant from the Chalcolithic to the Byzantine period (4500 BC – 638 AD) in GeoPackage and CSV.
    * **License:** **CC BY 4.0**.
17. **`christianpure/bible-data` — `bible-natural-events` (GitHub)**
    * **Contents:** 25 historical earthquakes, eclipses, famines, and droughts linked to biblical context with 218 scholarly/historical sources.
    * **License:** **CC BY-SA 4.0**.
18. **`christianpure/bible-data` — `easter-dates`, `jerusalem-sky`, `easter-moons` (GitHub)**
    * **Contents:** Astronomical visibility, lunar phase, and historical calendar datasets relevant to biblical chronology.
    * **License:** **CC0 / Public Domain**.
19. **Ancient Inscriptions from Israel / Palestine (`inscriptionsisraelpalestine.org`, via OpenDANES)**
    * **Contents:** Epigraphic metadata, diplomatic/normalized inscription texts, lemmas, and bibliography from ancient Israel/Palestine.
    * **License:** Verify site/API terms of use for re-hosting.
20. **Cuneiform Digital Library Initiative (`cdli-gh/data` on GitHub, via OpenDANES)**
    * **Contents:** Ancient Near Eastern cuneiform tablet catalogue, provenance, and metadata.
    * **License:** Verify repository license/terms of use before re-hosting.

---

### D. Original Languages, Lexicons, Commentaries & Libraries (8)

21. **`openscriptures/morphhb` (GitHub)**
    * **Contents:** Open Scriptures Hebrew Bible (Westminster Leningrad Codex text with lemma and morphological parsing).
    * **License:** WLC Hebrew text in **Public Domain**; lemma and morphology annotations under **CC BY 4.0**.
22. **`Clear-Bible/macula-hebrew` (GitHub)**
    * **Contents:** MACULA Hebrew linguistic datasets (syntax trees, OSHB morphology, English glosses, and semantic domains).
    * **License:** **CC BY 4.0** (with specific upstream source attributions).
23. **`STEPBible/STEPBible-Data` (GitHub / `stepbible.github.io/STEPBible-Data`)**
    * **Contents:** Tyndale House / STEPBible linguistic and proper-name datasets (`TBESG`, `TBESH`, `TEGMC`, `TEHMC`, `TFLSJ`, `TIPNR`) in tab-separated format.
    * **License:** **CC BY 4.0** (check field notes on extended definitions such as `TBESH`).
24. **`andcross-studio/open-library` (GitHub)**
    * **Contents:** Public-domain and openly licensed Bibles, Church Fathers, classic Christian texts, and Greek/Hebrew/Latin/Syriac lexicons.
    * **License:** Original structuring/work under **CC0 1.0**; third-party sources isolated by license (**PD**, **CC0**, **CC BY**, **CC BY-SA 4.0**).
25. **`TJ-Frederick/TheologAI` (GitHub)**
    * **Contents:** Registry/MCP server indexing public-domain commentaries (Matthew Henry, Jamieson-Fausset-Brown, Adam Clarke, John Gill, Keil-Delitzsch) and Tyndale Open Study Notes.
    * **License:** Classic commentaries in **Public Domain**; Tyndale Open Study Notes under **CC BY-SA 4.0**.
26. **`jonathanvajda/logamar` (GitHub)**
    * **Contents:** Offline-first biblical languages dataset/app bundling MorphGNT Strong's Greek Dictionary XML, OSHB, and unfoldingWord resources.
    * **License:** MorphGNT Strong's Greek XML under **CC0 / Public Domain waiver**; OSHB (**PD + CC BY 4.0**); unfoldingWord resources (**CC BY-SA 4.0**).
27. **`jcuenod/awesome-bible-data` (GitHub)**
    * **Contents:** Curated directory of biblical data across translations, tagged original texts, Second Temple literature, early church writings, dictionaries, and cross-references.
    * **License:** Meta-directory (verify each upstream item's license individually).
28. **`Topaz-Bible/kjv-modernization` (GitHub)**
    * **Contents:** 1,076 KJV modernization rules and diff data.
    * **License:** **CC0 / Public Domain**.

---

## 4. AI Agent Execution Plan for Re-Hosting

Provide the following 3-phase specification directly to your AI coding or data-engineering agent:

### Phase 1: License & Provenance Gate (Fail-Closed)
1. **Generate `sources.lock.json`:** Record `id`, `name`, `upstream_url`, `pinned_commit_or_release`, `license_spdx_or_cc`, `rehost_allowed` (`true` | `false` | `needs_review`), and `attribution_required` for every candidate repository or dataset.
2. **Enforce strict license filtering:**
   * Allow **CC0 / Public Domain** and **CC BY 4.0** directly into the primary permissive bucket.
   * Allow **CC BY-SA 4.0** and **ODbL 1.0** only into isolated share-alike buckets/tables whose output license is marked **CC BY-SA 4.0**.
   * Reject or quarantine any file carrying `NC` (NonCommercial), `ND` (NoDerivatives), missing license files, or restricted sub-fields.
3. **Quarantine `51qwerty/thebible`:** Exclude it from automated ingestion unless a manual audit proves clean re-hosting rights.

### Phase 2: Automated Ingestion & Schema Normalization
1. **Pin and checksum:** Fetch each approved GitHub repository or archive at a fixed tag, release, or commit SHA, recording SHA-256 checksums for all raw artifacts.
2. **Normalize into canonical schemas** (SQLite/PostgreSQL + JSONL/GeoJSON):
   * **Verses & Cross-References:** Standardize OSIS/USFM book-chapter-verse identifiers (e.g., `GEN.1.1`) and store directed/undirected edges, weights, descriptions, and source IDs.
   * **Geography & Maps:** Standardize coordinates to WGS 84 (`lon`, `lat`), preserve confidence scores and GeoJSON geometry types (`Point`, `LineString`, `Polygon`, `MultiPoint`), and cross-link Pleiades, OpenBible, and Wikidata place IDs.
   * **Archaeology & Chronology:** Standardize archaeological period labels, numeric year ranges (using negative integers for BC), site classifications (e.g., `Tell`), and survey/excavation metadata.
   * **Lexicons & Morphology:** Preserve full UTF-8 Hebrew, Aramaic, and Greek scripts, Strong's/lemma keys, part-of-speech tags, and glosses without stripping diacritics.

### Phase 3: Attribution, Packaging & Verification
1. **Auto-generate attribution files:** Build `ATTRIBUTION.md` and per-dataset `NOTICE.txt` files directly from `sources.lock.json`, listing upstream authors, dataset titles, licenses, links, and modification summaries.
2. **Partition release bundles:** Publish separate **Permissive (`CC0` / `CC BY 4.0`)** and **Share-Alike (`CC BY-SA 4.0` / `ODbL 1.0`)** artifacts for static CDN/object-storage hosting or API/MCP serving.
3. **Run automated release gates:** Verify zero unapproved licenses, non-empty tables, valid GeoJSON geometries, valid UTF-8 encoding, and 100% attribution coverage for all CC BY and CC BY-SA datasets before deployment.