# Data Import Framework

`scripts/dataimport/` is a two-layer import framework that loads reference data (Strong's Concordance, Bible word text, Webster's Dictionary, commentary) into the QuietPlace PostgreSQL database. Every importer is registered by name and invoked through the `run_import.py` CLI.

---

## Architecture

```
run_import.py  (CLI entry point)
      |
      v
ImportRegistry  (scripts/dataimport/__init__.py)
      |
      +-- Layer 2: Importers  (scripts/dataimport/importers/)
      |       Know about SQLAlchemy models. Consume Layer 1 output.
      |       Write to the database in batches of 500 rows per commit.
      |       Return ImportResult(inserted, skipped, errors).
      |
      +-- Layer 1: Parsers  (scripts/dataimport/parsers/)
              Format-agnostic file readers.
              Know nothing about database models.
              Produce typed Python objects for importers to consume.
```

**The separation means parsers can be reused across importers, and importers can be tested independently from file I/O.**

### Key Classes

| Class | Location | Description |
|-------|----------|-------------|
| `ImportRegistry` | `__init__.py` | Central registry; maps name strings to importer instances; invoked by CLI |
| `BaseImporter` | `base.py` | ABC for all importers; defines `name`, `description`, `run()` interface |
| `BaseParser` | `base.py` | ABC for all parsers |
| `ImportResult` | `base.py` | Dataclass: `inserted: int`, `skipped: int`, `errors: int` |

### ImportResult semantics

- `inserted` — rows written to the database
- `skipped` — rows not written (already exists, or `dry_run=True`)
- `errors` — rows that raised an exception during processing

When `dry_run=True`, the importer counts rows but issues no SQL `INSERT` statements. Dry-run counts go to `skipped`.

---

## Importers

All importers extend `BaseImporter` and live in `scripts/dataimport/importers/`.

### `strongs_hebrew` — StrongsHebrewImporter

Imports Hebrew Strong's Concordance entries (H1–H8674) into the `bible_strongs` table.

- **Source**: `sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json`
- **Format**: JSON object keyed by `"H1"`, `"H2"`, ... Each value contains `word`, `transliteration`, `pronunciation`, `strongs_def`, `kjv_def`.
- **PK convention**: Positive integers (H1 stored as 1, H8674 stored as 8674).
- **Parser used**: `JsonParser`

```bash
.venv/bin/python scripts/run_import.py --name strongs_hebrew \
    --file sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json
```

### `strongs_greek` — StrongsGreekImporter

Imports Greek Strong's Concordance entries (G1–G5624) into the `bible_strongs` table.

- **Source**: `sourceMaterials/strongs/greek/strongs-greek-dictionary.js`
- **Format**: JavaScript file with a JSON object literal (JS wrapper stripped before parsing). Keys are `"G1"`, `"G2"`, etc.
- **PK convention**: Negative integers (G1 stored as -1, G5624 stored as -5624). This allows Hebrew and Greek to share a single table with a `SmallInteger` PK and no ambiguity.
- **Parser used**: `JsonParser` (after JS wrapper extraction)

```bash
.venv/bin/python scripts/run_import.py --name strongs_greek \
    --file sourceMaterials/strongs/greek/strongs-greek-dictionary.js
```

### `bible_words` — BibleWordsImporter

Imports word-level KJV text into the `bible_word` table.

- **Source**: `convertedJson/bibles/en/kjv.json`
- **Format**: Nested JSON: `books → chapters → content → type:"verse" → text`. Each verse text is tokenized into words; `word_position` (0-based) is assigned per verse.
- **Parser used**: `JsonParser`
- **Batch size**: 500 rows per commit.

```bash
.venv/bin/python scripts/run_import.py --name bible_words \
    --file convertedJson/bibles/en/kjv.json
```

### `websters` — WebstersImporter

Imports 1828 Webster's Dictionary into the `websters_dictionary` table.

- **Source**: `sourceMaterials/WebstersEnglishDictionary/dictionary.json`
- **Format**: Flat JSON object: `{ "word": "definition text", ... }`. Definition values may be plain strings or nested objects depending on the source file edition.
- **Parser used**: `JsonParser`

```bash
.venv/bin/python scripts/run_import.py --name websters \
    --file sourceMaterials/WebstersEnglishDictionary/dictionary.json
```

### `websters_junction` — WebstersJunctionImporter

Builds the `websters_word_junction` table by matching `bible_word.text` values against `websters_dictionary.word` entries already in the database.

- **Source file**: None — queries the database directly.
- **Prerequisite**: `bible_words` and `websters` must be imported first.
- **Match strategy**: Case-insensitive exact match on normalized word text.

```bash
.venv/bin/python scripts/run_import.py --name websters_junction
```

### `strongs_junction` — StrongsJunctionImporter

Builds the `strongs_word_junction` table from existing `bible_word` and `bible_strongs` data.

- **Source file**: None — queries the database directly.
- **Prerequisite**: `bible_words` and both Strong's importers must run first.

```bash
.venv/bin/python scripts/run_import.py --name strongs_junction
```

### `stepbible_strongs` — StepBibleStrongsImporter

Alternative Strong's junction builder using STEPBible data as the source. Intended as an optional replacement for `strongs_junction` when higher-quality word-to-Strong's mappings are available.

- **Excluded from `--all`**: Run `strongs_junction` OR `stepbible_strongs`, not both.
- **Parser used**: `SwordCrosswireParser / StepBibleParser`

```bash
.venv/bin/python scripts/run_import.py --name stepbible_strongs \
    --file sourceMaterials/stepbible/...
```

### `commentary_mhenry` — MHenryCommentaryImporter

Imports Matthew Henry Complete Commentary from a directory of Markdown files into the `commentary` table.

- **Source**: `sourceMaterials/mhenry-complete/` (directory; 1,269 Markdown files)
- **Format**: Each file covers one Bible chapter. Files use optional YAML frontmatter followed by `##`-delimited sections. Each section maps to one or more verse ranges.
- **Prerequisite**: `add_commentary_source_table.sql` migration must be applied and the `commentary_source` table must be seeded with the `matthew_henry` row.
- **Parser used**: `CommentaryMarkdownParser`

```bash
.venv/bin/python scripts/run_import.py --name commentary_mhenry \
    --file sourceMaterials/mhenry-complete
```

---

## Parsers

All parsers extend `BaseParser` and live in `scripts/dataimport/parsers/`. Parsers know nothing about database models — they return Python dicts, dataclasses, or iterables that importers consume.

### `JsonParser` — `parsers/json_parser.py`

Reads a JSON file and returns the parsed Python object. Handles the JS-wrapper stripping needed by `strongs-greek-dictionary.js`.

### `XmlParser` — `parsers/xml_parser.py`

Reads an XML file and returns an `ElementTree` root. Used as a base for OSIS and other XML Bible formats.

### `TxtParser` — `parsers/txt_parser.py`

Reads a plain text file and yields lines. Used for simple columnar source formats.

### `CommentaryMarkdownParser` — `parsers/commentary_markdown_parser.py`

Parses Markdown commentary files that follow the Matthew Henry structure:

1. Optional YAML frontmatter between `---` delimiters (book, chapter metadata)
2. `##`-delimited sections, each corresponding to a verse range or chapter introduction
3. Verse range extraction from section headings using regex patterns

Returns `CommentaryChapter` and `CommentarySection` dataclasses. The parser is format-agnostic at the section level — any commentary structured as Markdown with `##` headings can use it.

### `SwordCrosswireParser` — `parsers/sword_crosswire_parser/`

A sub-package of parsers for SWORD/Crosswire-format data sources:

| File | Handles |
|------|---------|
| `stepbible_parser.py` | STEPBible tagged word files |
| `usfm_parser.py` | USFM (Unified Standard Format Markers) Bible text |
| `sword_binary_parser.py` | SWORD module binary format |
| `esword_parser.py` | e-Sword database format |

---

## Adding a New Importer

Follow these five steps to add a new data source.

**Step 1.** Create `scripts/dataimport/importers/your_importer.py` extending `BaseImporter`:

```python
from pathlib import Path
from scripts.dataimport.base import BaseImporter, ImportResult

class YourImporter(BaseImporter):
    name = "your_importer"
    description = "One-line description shown by --list"

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        inserted = skipped = errors = 0

        # Parse your source file using an existing parser or inline logic
        # Write to the DB in batches of 500; skip on dry_run

        return ImportResult(inserted=inserted, skipped=skipped, errors=errors)
```

**Step 2.** Reuse an existing Layer 1 parser if the source format matches, or write a new one in `parsers/`.

**Step 3.** Register the importer in `scripts/dataimport/__init__.py`:

```python
from scripts.dataimport.importers.your_importer import YourImporter

class ImportRegistry:
    _IMPORTER_CLASSES: list[type[BaseImporter]] = [
        # ... existing importers ...
        YourImporter,   # add here
    ]
```

**Step 4.** Add tests in `tests/test_dataimport_phase4.py` (or a new test file) covering at least:
- Successful import with fixture data
- `dry_run=True` results in zero inserts and correct `skipped` count
- Duplicate handling (second run does not raise an error)

**Step 5.** Run via CLI:

```bash
.venv/bin/python scripts/run_import.py --name your_importer --file path/to/data
```

---

## ImportRegistry API

For scripted or programmatic use:

```python
from pathlib import Path
from scripts.dataimport import ImportRegistry

registry = ImportRegistry()

# List all registered importers
print(registry.names())
# ['strongs_hebrew', 'strongs_greek', 'bible_words', 'websters', ...]

# Run one importer
result = registry.run(
    'strongs_hebrew',
    Path('sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json'),
    dry_run=False,
)
print(f"inserted={result.inserted} skipped={result.skipped} errors={result.errors}")
```

`registry.run()` raises `KeyError` if the importer name is not registered.

---

## Source File Reference

| Importer | Source path (relative to project root) |
|----------|----------------------------------------|
| `strongs_hebrew` | `sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json` |
| `strongs_greek` | `sourceMaterials/strongs/greek/strongs-greek-dictionary.js` |
| `bible_words` | `convertedJson/bibles/en/kjv.json` |
| `websters` | `sourceMaterials/WebstersEnglishDictionary/dictionary.json` |
| `websters_junction` | (DB query — no file) |
| `strongs_junction` | (DB query — no file) |
| `commentary_mhenry` | `sourceMaterials/mhenry-complete/` (directory) |
| `stepbible_strongs` | STEPBible data directory |
