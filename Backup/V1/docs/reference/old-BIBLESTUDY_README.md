# Bible Study Widget System — Developer Reference

**App:** QuietPlace
**Stack:** Flask 3, PostgreSQL, SQLAlchemy, Bootstrap 5
**Branch:** `jdm/biblestudy_osisjson`

---

## Table of Contents

1. [Database Structure](#database-structure)
2. [How the Flask App Interacts with the Database](#how-the-flask-app-interacts-with-the-database)
3. [How the Front-End User Interacts with the App](#how-the-front-end-user-interacts-with-the-app)
4. [scripts/ Reference](#scripts-reference)
5. [Importing Content into the Database](#importing-content-into-the-database)
6. [Full Setup: Fresh Database](#full-setup-fresh-database)

---

## Database Structure

The Bible study feature uses two layers of tables: **verse-level** (reading) and **word-level** (annotation/tools).

### Core Reference Tables

| Table | Purpose |
|---|---|
| `bible_version` | Translation metadata (KJV, NIV, ESV…) |
| `bible_book` | 66 books with canonical order, chapter counts, testament |
| `bible_verse` | Full verse text keyed by `(version_id, book_id, chapter, verse)` |
| `bible_word` | Individual words keyed by `(version_id, book_id, chapter, verse, word_position)` |

`bible_verse` and `bible_word` are siblings. `bible_verse` stores the full verse string for display; `bible_word` stores each word individually so annotation tables can point to a single integer FK instead of a five-column composite key.

### Annotation Tables (word-level)

| Table | Relationship | Purpose |
|---|---|---|
| `bible_strongs` | standalone | Strong's Concordance entries; PK convention: positive = Hebrew (H1–H8674), negative = Greek (G1–G5624 stored as -1 to -5624) |
| `strongs_word_junction` | M:M `bible_strongs` ↔ `bible_word` | Maps a word occurrence to one or more Strong's numbers; supports multi-word ranges via `(word_id, word_end_id)` |
| `cross_reference` | 1:M from `bible_word` | Bible cross-reference strings attached to a word |
| `red_letter` | 1:1 `bible_word` | Marks words spoken by Jesus |
| `divine_name` | 1:1 `bible_word` | Marks occurrences of the Divine Name / Tetragrammaton |
| `paragraph` | 1:1 `bible_word` | `is_start=True` flags the first word of a new paragraph |
| `trans_change` | 1:1 `bible_word` | Marks translator-added words (italicised in KJV) |

### Dictionary / Lexicon Tables

| Table | Purpose |
|---|---|
| `websters_dictionary` | 1828 Webster's Dictionary entries (public domain) |
| `websters_word_junction` | Links each `bible_word` to its Webster's entry |
| `lexicon_entry` | Full lexical articles (BDB for Hebrew, Thayer for Greek) keyed by `strongs_id` |

### Content Tables

| Table | Purpose |
|---|---|
| `commentary` | Public-domain commentary (Matthew Henry, JFB…) with `(book_id, chapter, verse_start, verse_end)` range |
| `devotional` | Short devotional readings with `(book_id, chapter, verse_start, verse_end)` range |
| `book_title` | Per-translation book title overrides keyed by `(version_id, book_id)` |

### User Data Tables

| Table | Purpose |
|---|---|
| `bible_note` | Personal/group/public study notes; `visibility ∈ {private, group, public}` |
| `bible_highlight` | Per-verse color highlights; unique per `(user_id, version_id, book_id, chapter, verse)` |
| `bible_panel_config` | Saved widget layout as a JSON array; one active config per user |
| `bible_reading_plan` | Reading plan metadata (future feature) |

### Entity Relationship Summary

```
bible_version ──< bible_verse              (verse text)
bible_version ──< bible_word               (word-level text)
bible_book    ──< bible_verse
bible_book    ──< bible_word
bible_book    ──< commentary
bible_book    ──< devotional
bible_book    ──< bible_note

bible_word >──< bible_strongs              (via strongs_word_junction)
bible_word ──< cross_reference
bible_word ──< websters_dictionary         (via websters_word_junction)
bible_word ──1 red_letter
bible_word ──1 divine_name
bible_word ──1 paragraph
bible_word ──1 trans_change

bible_strongs ──< lexicon_entry

user ──< bible_note
user ──< bible_highlight
user ──< bible_panel_config
```

---

## How the Flask App Interacts with the Database

### Blueprint

All Bible study routes live in `modules/bible_study/bible_study.py` under the `bible_study_bp` blueprint, registered at `/bible-study`.

### Service Layer

Business logic is in `modules/bible_study/services.py`. Routes never query the database directly — they call service classes:

| Service Class | Responsibility |
|---|---|
| `BibleVerseService` | Fetch verses; combine with per-user highlights and notes |
| `BibleNoteService` | CRUD for notes; enforce visibility/permission rules |
| `BibleHighlightService` | Create/update/delete verse highlights |
| `BibleStrongsService` | Strong's lookups, cross-references, lexicon articles |
| `CommentaryService` | Commentary overlap queries, devotional queries |
| `DictionaryService` | Webster's exact-match lookup with prefix-suggestion fallback |

### API Routes

All routes require login (`@login_required`). Successful responses are JSON; errors return `{"error": "..."}` with an appropriate HTTP status.

| Method | Route | Description |
|---|---|---|
| GET | `/bible-study/` | Main interface (renders HTML) |
| GET | `/bible-study/api/verses` | Verses with highlights and notes for a passage |
| GET/POST | `/bible-study/api/notes` | List or create notes |
| GET/PUT/DELETE | `/bible-study/api/notes/<id>` | Read, update, or delete a note |
| GET/POST | `/bible-study/api/highlights` | List or upsert a highlight |
| DELETE | `/bible-study/api/highlights/<id>` | Remove a highlight |
| GET/POST | `/bible-study/api/panel-config` | Get or save widget layout |
| GET | `/bible-study/api/versions` | Available Bible versions |
| GET | `/bible-study/api/books` | Bible books (optionally filtered by testament) |
| GET | `/bible-study/api/strongs` | Strong's entries for a word (`?word_id=`) |
| GET | `/bible-study/api/cross-references` | Cross-references for a verse |
| GET | `/bible-study/api/commentary` | Commentary covering a verse (`?book_id=&chapter=&verse=`) |
| GET | `/bible-study/api/dictionary` | Webster's lookup (`?word=`) |
| GET | `/bible-study/api/lexicon` | Lexical article for a Strong's number (`?strongs_id=`) |
| GET | `/bible-study/api/devotional` | Devotionals for a verse |

### Validation and Errors

`services.py` raises `ValidationError` (→ 400/404) or `PermissionError` (→ 403). Routes catch these and never let unhandled exceptions reach the client (500 is always a bug).

---

## How the Front-End User Interacts with the App

### The Widget Dashboard

After login, `/bible-study/` renders a Bootstrap 5 dashboard. The page uses a **Jinja2 data island**:

```html
<script id="bible-study-data" type="application/json">
  { "versions": [...], "books": [...], "groups": [...],
    "widgetConfig": [...], "apiBase": "/bible-study" }
</script>
```

JavaScript reads this island once on load — no synchronous AJAX needed for initial render.

### Widget Types

Users can add any combination of the six widget types via the "Add Widget" button:

| Widget | Icon | Listens to |
|---|---|---|
| **Bible** | book | (source — fires events) |
| **Commentary** | chat-quote | `biblePassageChanged` |
| **Lexicon** | translate | `wordSelected` |
| **Dictionary** | journal-bookmark | `wordSelected` |
| **Devotional** | heart | `biblePassageChanged` |
| **Notes** | journal-text | `biblePassageChanged` |

### Event System

Two custom DOM events drive widget communication:

**`wordSelected`** — fired when a user clicks a word in the Bible widget:
```js
document.dispatchEvent(new CustomEvent('wordSelected', {
    detail: { word, wordId, versionId, bookId, chapter, verse, wordIndex }
}));
```
Lexicon and Dictionary widgets respond by fetching `/api/strongs?word_id=` and `/api/dictionary?word=`.

**`biblePassageChanged`** — fired when a Bible widget navigates to a new chapter:
```js
document.dispatchEvent(new CustomEvent('biblePassageChanged', {
    detail: { sourceId, bookId, chapter, verse }
}));
```
Commentary, Devotional, and Notes widgets respond by refetching their respective API endpoints.

### Saving Layouts

The "Save Layout" button POSTs the current widget array to `/api/panel-config`. On the next page load, the saved config is restored from the data island.

### Notes and Highlights

- **Highlights**: Click any verse number → color picker modal → saved via `POST /api/highlights`.
- **Notes**: Click the note icon on a verse → modal form → saved via `POST /api/notes`. Notes can be `private`, `group` (shared with a group you belong to), or `public` (trusted authors only).

---

## scripts/ Reference

All scripts are run from the project root with the virtual environment active:

```bash
source .venv/bin/activate
```

### Database Management Scripts

| Script | Purpose | Usage |
|---|---|---|
| `scripts/init_db.py` | Create all tables + seed admin roles + system config | `python scripts/init_db.py` |
| `scripts/init_db.py --create-admin` | Same, then prompt for first admin user | `python scripts/init_db.py --create-admin` |
| `scripts/init_db.py --create-test-data` | Create three test users, a group, and sample prayer requests | `python scripts/init_db.py --create-test-data` |
| `scripts/reset_db.py` | Drop and recreate all tables (destructive) | `python scripts/reset_db.py` |
| `scripts/migrate_bible_schema.py` | Add the 14 word-level tables to an existing DB | `python scripts/migrate_bible_schema.py` |
| `scripts/migrate_bible_schema.py --check` | Report which word-level tables are missing | `python scripts/migrate_bible_schema.py --check` |
| `scripts/migrate_bible_schema.py --dry-run` | Show SQL without executing | `python scripts/migrate_bible_schema.py --dry-run` |
| `scripts/create_admin.py` | Create a super-admin user interactively | `python scripts/create_admin.py` |
| `scripts/add_trusted_author_column.py` | One-time migration: add `is_trusted_author` to user table | `python scripts/add_trusted_author_column.py` |
| `scripts/import_bibles.py` | Import verse-level Bible text (legacy) | `python scripts/import_bibles.py` |
| `scripts/convert_osis_to_json.py` | Convert OSIS XML source files to JSON | `python scripts/convert_osis_to_json.py` |

### Data Import Script

`scripts/run_import.py` is the main entry point for populating word-level and reference tables.

```
python scripts/run_import.py --help
python scripts/run_import.py <IMPORTER> [--dry-run] [--file PATH] [--version ABBR]
python scripts/run_import.py --all [--dry-run]
```

**Available importers:**

| Importer | Target table(s) | Default source file |
|---|---|---|
| `strongs_hebrew` | `bible_strongs` (positive IDs) | `sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json` |
| `strongs_greek` | `bible_strongs` (negative IDs) | `sourceMaterials/strongs/greek/strongs-greek-dictionary.js` |
| `bible_words` | `bible_word` | `convertedJson/bibles/en/kjv.json` |
| `websters` | `websters_dictionary` | `sourceMaterials/WebstersEnglishDictionary/dictionary.json` |
| `websters_junction` | `websters_word_junction` | *(no file — reads from DB)* |

---

## Importing Content into the Database

### Recommended Order

The importers have dependencies. Run them in this order:

```
1. strongs_hebrew     — no dependencies
2. strongs_greek      — no dependencies
3. bible_words        — requires bible_version + bible_book to exist in DB
4. websters           — no dependencies
5. websters_junction  — requires bible_word + websters_dictionary to be populated
```

`--all` runs them in this order automatically.

### Step-by-Step Import

**1. Ensure the database is initialized and word-level tables exist:**

```bash
python scripts/init_db.py
python scripts/migrate_bible_schema.py
```

**2. (Optional) Dry run to validate your source files:**

```bash
python scripts/run_import.py strongs_hebrew --dry-run
python scripts/run_import.py strongs_greek  --dry-run
python scripts/run_import.py bible_words    --dry-run --version KJV
python scripts/run_import.py websters       --dry-run
```

A dry run parses the file and reports how many rows would be inserted without touching the database. Counts go to `skipped` in dry-run mode.

**3. Run the full import:**

```bash
python scripts/run_import.py --all --version KJV
```

Or one importer at a time:

```bash
python scripts/run_import.py strongs_hebrew
python scripts/run_import.py strongs_greek
python scripts/run_import.py bible_words --version KJV
python scripts/run_import.py websters
python scripts/run_import.py websters_junction
```

**4. Override the source file path:**

```bash
python scripts/run_import.py strongs_hebrew --file /path/to/alternative.json
```

### Import Result Output

Each importer prints a summary:

```
Running importer: strongs_hebrew
  Source: sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json
  Result: inserted=8674, skipped=0, errors=0
```

- **inserted** — rows written to the database
- **skipped** — duplicates (already present) or dry-run rows
- **errors** — rows that failed with a parse or DB error (details printed below)

Importers commit in batches of 500 rows and skip duplicates rather than failing, so re-running is always safe.

### Source File Locations

| Data | Location |
|---|---|
| Hebrew Strong's | `sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json` |
| Greek Strong's | `sourceMaterials/strongs/greek/strongs-greek-dictionary.js` |
| KJV word-level | `convertedJson/bibles/en/kjv.json` |
| Webster's 1828 | `sourceMaterials/WebstersEnglishDictionary/dictionary.json` |
| OSIS XML sources | `sourceMaterials/` (various subdirectories) |

### Content Not Yet Imported

The following data sources have not been imported and require additional work:

| Content | Status | Notes |
|---|---|---|
| Commentary (Matthew Henry, JFB) | Not imported | Source format (CCEL XML) not yet in `sourceMaterials/` |
| Devotionals (Spurgeon, etc.) | Not imported | Source not yet identified |
| Greek lexicon articles (Thayer) | Not imported | Licensing / source format TBD |
| Hebrew lexicon articles (BDB) | Not imported | Source format TBD |
| Red-letter / Divine Name flags | Not imported | Requires word-level OSIS markup |

---

## Full Setup: Fresh Database

```bash
# 1. Activate virtual environment
source .venv/bin/activate

# 2. Create all tables and seed admin roles
python scripts/init_db.py --create-admin

# 3. Add word-level annotation tables (if upgrading from an older DB)
python scripts/migrate_bible_schema.py

# 4. Import reference data
python scripts/run_import.py --all --version KJV

# 5. Start the app
./run_flask.sh
```

Navigate to `http://localhost:5000/bible-study/` after logging in.
