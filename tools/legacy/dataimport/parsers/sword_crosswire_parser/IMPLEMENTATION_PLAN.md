# SWORD / Crosswire / e-Sword / STEPBible Parser — Implementation Plan
**Date:** 2026-03-12
**Purpose:** Provide correct word-level Strong's→English KJV mappings to replace the broken position-based alignment in `strongs_junction.py`.
**See also:** `2026_03_12_strongs_mapping_evaluation.md`, `2026_03_12_strongs_multi_version_ideas.md`

---

## 1. Problem Being Solved

The existing `strongs_junction` importer uses positional alignment (Hebrew word N → KJV word N). This is wrong because Hebrew has 7 words in Genesis 1:1 but KJV has 10. Every mapping in `strongs_word_junction` for the OT is positionally misaligned.

The NT has no mapping at all — the German Elberfelder file has no word-level tags.

**Goal:** Replace `strongs_word_junction` rows with correct English-word→Strong's mappings sourced from one of the authoritative datasets below.

---

## 2. Source Options (Ranked by Recommendation)

### Option A — STEPBible TOTHT + TNTG ⭐ RECOMMENDED

| Property | Value |
|---|---|
| OT source | Tyndale Open Hebrew Text (TOTHT) |
| NT source | Tyndale NT Greek (TNTG) |
| License | CC BY 4.0 — attribution to "Tyndale House, Cambridge" required |
| Format | Tab-delimited TSV, one Hebrew/Greek word per row |
| Key feature | Contains the **KJV English word** for each source-language word occurrence |
| Download | `git clone https://github.com/STEPBible/STEPBible-Data.git` |
| Files | `TOTHT OT Heb+Str+Gloss - STEPBible.org CC BY.txt` |
|         | `TNTG NT Grk+Str+Gloss - STEPBible.org CC BY.txt` |

**Why it's best:** The `Gloss` column contains the KJV English rendering for each source-word occurrence. This is a direct Hebrew/Greek→KJV-word mapping with no alignment algorithm needed. Covers all 31,102 verses.

**TSV format (Gen 1:1 sample):**
```
Ref         OGnt/Heb      Translit    Strong  Morph       Gloss
Gen.1.1#01  בְּרֵאשִׁית   bərēʾšît   H7225   HR/Ncfsa    beginning
Gen.1.1#02  בָּרָא         bārāʾ      H1254a  HVqp3ms     created
Gen.1.1#03  אֱלֹהִים      ʾĕlōhîm    H430    HNcmpa      God
Gen.1.1#04  אֵת            ʾēṯ        H853    HTo         [untranslated]
Gen.1.1#05  הַשָּׁמַיִם   haššāmayim  H8064   HNcmpa      heaven
Gen.1.1#07  הָאָרֶץ       hāʾāreṣ    H776    HNcbsa      earth
```

**Mapping strategy:**
1. Parse `Ref` → book/chapter/verse
2. Look up KJV word at that verse matching `Gloss` (case-insensitive, strip punctuation)
3. If matched → insert `strongs_word_junction` row
4. If unmatched (e.g., untranslated particles like H853) → skip, count as skipped

---

### Option B — eBible USFM KJV

| Property | Value |
|---|---|
| Source | eBible.org KJV with Strong's |
| License | Public domain (KJV text + Strong's data) |
| Format | USFM text files (one per book) |
| Download | `https://ebible.org/Scriptures/eng-kjv_usfm.zip` |

**USFM format:**
```usfm
\v 1 In the \w beginning|strong="H7225"\w* \w God|strong="H0430"\w* \w created|strong="H1254"\w* the \w heaven|strong="H8064"\w* and the \w earth|strong="H0776"\w*.
```

Each `\w word|strong="H####"\w*` token gives a direct English-word→Strong's mapping.

**Advantages:** Public domain, no attribution required, single zip download for entire Bible.
**Disadvantages:** Requires USFM tokenization; `\w...\w*` tags wrap only some words (function words like "In the" and "and the" have no Strong's tags, which is semantically correct).

---

### Option C — Crosswire SWORD KJVS Module

| Property | Value |
|---|---|
| Source | Crosswire Bible Society |
| License | Public domain |
| Format | SWORD zText binary + OSIS XML fragments |
| Download | `https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/KJVS.zip` |

**⚠ Caveat:** The standard `KJVS` module from Crosswire may contain Strong's numbers as verse-level appendices rather than word-level tags. Before building this parser, download `KJVS.zip`, decompress a verse, and inspect whether Strong's appear as `<w lemma="strong:H7225">` inline or as a list at the end of the verse. Word-level tagged versions may be in the beta repository at `https://www.crosswire.org/ftpmirror/pub/sword/betaraw/`.

**Additional Crosswire modules worth importing:**
- `StrongsHebrew.zip` — Strong's Hebrew dictionary (supplements existing DB data)
- `StrongsGreek.zip` — Strong's Greek dictionary
- `Thayer.zip` — Thayer's Greek Lexicon → populates `lexicon_entry` table
- `BDB.zip` — Brown-Driver-Briggs Hebrew Lexicon → populates `lexicon_entry` table
- `MHC.zip` — Matthew Henry Commentary (full) → populates `commentary` table
- `TR.zip` / `WHNU.zip` — Greek NT texts (no Strong's, but useful for original-language display)

---

### Option D — e-Sword .bblx / .bbli

| Property | Value |
|---|---|
| Download | https://www.e-sword.net/downloads.html |
| Format | SQLite 3 database |
| File extension | `.bblx` (Bible), `.bbli` (interlinear), `.dcti` (dictionary) |
| Strong's encoding | `<WH7225>word</WH7225>` / `<WG2316>word</WG2316>` inline RTF tags |

e-Sword `.bblx` files are trivially readable via Python's built-in `sqlite3` module. The Strong's tagging in `.bbli` (interlinear) files is reliable and word-level. The main challenge is RTF markup stripping around the Strong's tags.

---

## 3. Directory Structure

```
scripts/dataimport/parsers/sword_crosswire_parser/
├── __init__.py                 # exports all parsers
├── IMPLEMENTATION_PLAN.md      # this file
├── sword_binary_parser.py      # reads SWORD zText/RawText binary files
├── sword_osis_parser.py        # parses OSIS XML fragments from SWORD verses
├── usfm_parser.py              # parses eBible USFM \w...|strong=\w* format
├── stepbible_parser.py         # parses STEPBible TOTHT/TNTG TSV files
└── esword_parser.py            # reads e-Sword SQLite .bblx/.bbli files

scripts/dataimport/importers/
├── stepbible_strongs.py        # TOTHT/TNTG → strongs_word_junction (RECOMMENDED)
├── usfm_strongs.py             # eBible USFM → strongs_word_junction
├── sword_strongs.py            # SWORD OSIS → strongs_word_junction
├── sword_lexicon.py            # SWORD RawLD (Thayer/BDB) → lexicon_entry
└── sword_commentary.py         # SWORD zCom (MHC) → commentary
```

---

## 4. Detailed Parser Specifications

### 4.1 `stepbible_parser.py` — STEPBible TSV Parser

**Input:** TOTHT or TNTG tab-delimited file
**Output:** Generator of `StepBibleRow` namedtuples
**Dependencies:** stdlib only (`csv`, `re`)

```python
StepBibleRow = namedtuple('StepBibleRow', [
    'book',        # str: "Gen", "Matt", etc. (OSIS abbreviation)
    'chapter',     # int
    'verse',       # int
    'word_num',    # int: 1-based position within verse (from "#01" suffix)
    'orig_text',   # str: Hebrew or Greek script
    'translit',    # str: transliteration
    'strongs_id',  # int: positive=Hebrew, negative=Greek
    'morph',       # str: morphology code
    'gloss',       # str: KJV English word for this occurrence
    'testament',   # str: 'OT' or 'NT'
])
```

**Parsing rules:**
- Skip lines starting with `#` (header/comment lines)
- `Ref` column format: `"Gen.1.1#01"` → book="Gen", chapter=1, verse=1, word_num=1
- `Strong` column: `"H7225"` → strongs_id=7225; `"G2316"` → strongs_id=-2316; `"H1254a"` → strip letter → 1254
- `Strong` may be empty (untranslated words like H853 direct-object marker) → skip row
- File has a BOM (`\ufeff`) at start — open with `encoding='utf-8-sig'`
- Lines beginning with `Ref` are column headers — skip them

**Testament detection:** If file path contains "OT" or first book is OT book → 'OT'. If "NT" or first book is NT → 'NT'.

---

### 4.2 `usfm_parser.py` — eBible USFM Parser

**Input:** Directory of USFM `.usfm` or `.txt` files (one per book, named like `01-GEN.usfm`)
**Output:** Generator of `UsfmWordEntry` namedtuples
**Dependencies:** stdlib only (`re`, `pathlib`)

```python
UsfmWordEntry = namedtuple('UsfmWordEntry', [
    'book',        # str: OSIS abbreviation derived from filename
    'chapter',     # int
    'verse',       # int
    'word_position', # int: 1-based within verse (all \w tokens, in order)
    'word_text',   # str: English word (between \w and |strong=)
    'strongs_id',  # int: positive=Hebrew, negative=Greek
])
```

**Key regex:**
```python
WORD_RE  = re.compile(r'\\w\s+([^|\\]+)\|strong="([HG])(\d+)"\\w\*', re.UNICODE)
CHAP_RE  = re.compile(r'\\c\s+(\d+)')
VERSE_RE = re.compile(r'\\v\s+(\d+)')
```

**Notes:**
- `\w` markers only appear on words with Strong's tags; words like "In", "the", "and" are plain text between markers
- Both OT and NT files in the download have Strong's tags
- Book identification: zip contains files named like `01GEN.usfm` or `40MAT.usfm`; use the numeric prefix to map to OSIS abbreviation

---

### 4.3 `sword_binary_parser.py` — SWORD zText/RawText Reader

**Input:** Path to a SWORD module directory (containing `.conf` and `modules/` subtree)
**Output:** Iterator of `(osis_id: str, verse_text: str)` pairs
**Dependencies:** stdlib only (`struct`, `zlib`, `configparser`, `pathlib`)

**Architecture:**

```python
class SwordModule:
    def __init__(self, module_dir: Path):
        self.conf = self._read_conf(module_dir)
        self.mod_drv = self.conf['ModDrv']          # 'zText', 'RawText', etc.
        self.source_type = self.conf['SourceType']  # 'OSIS', 'GBF', 'ThML'
        self.data_path = module_dir / self.conf['DataPath'].lstrip('./')
        self.encoding = self.conf.get('Encoding', 'UTF-8')
        self.versification = self.conf.get('Versification', 'KJV')

    def verses(self, testament: str = 'both') -> Iterator[Tuple[str, str]]:
        """Yield (osis_id, raw_xml_text) for each verse."""
        ...

class ZTextReader:
    """Reads SWORD zText format: .bzs + .bzv + .bzz files."""
    BOOK_ENTRY_SIZE  = 12   # 8-byte seek + 4-byte size
    VERSE_ENTRY_SIZE = 8    # 4-byte offset + 4-byte length

    def read_verse(self, testament, book_idx, verse_idx) -> bytes: ...

class RawTextReader:
    """Reads SWORD RawText format: .vss + data files."""
    VSS_ENTRY_SIZE = 8  # 4-byte offset + 2-byte length + 2-byte padding

    def read_verse(self, testament, verse_global_idx) -> bytes: ...
```

**KJV versification table:**
The `verse_global_idx` for RawText and the book/chapter/verse indices for zText require a hardcoded KJV versification table (chapter counts per book, cumulative verse offsets). This is a ~200-line constant in the module:

```python
KJV_VERSE_COUNTS = {
    'Gen':  [31, 25, 24, 26, 32, 22, 24, 22, 29, 32, ...],  # ch1..ch50
    'Exod': [...],
    # ... all 66 books
}
```

---

### 4.4 `sword_osis_parser.py` — OSIS XML Fragment Parser

**Input:** Raw OSIS XML string from a SWORD verse (may be a fragment, not a full document)
**Output:** List of `OsisWord` namedtuples
**Dependencies:** `xml.etree.ElementTree` (stdlib) or `lxml`

```python
OsisWord = namedtuple('OsisWord', [
    'text',        # str: English word text (element text content)
    'strongs_ids', # list[int]: all Strong's IDs from lemma attribute
    'morph',       # str | None: morphology code
    'position',    # int: 1-based word position within verse
])
```

**Parsing rules:**
- Wrap fragment in a root element before parsing: `"<root>" + fragment + "</root>"`
- `<w lemma="strong:H7225 strong:H0430">` → split on space, parse each token via `_STRONG_PREFIXED_RE`
- Text nodes between `<w>` elements (e.g., "In the ") are plain text with no Strong's
- `morph` attribute format: `"strongMorph:TH8709"` → extract `"TH8709"` after colon
- Handle both `OSIS` (`<w lemma="strong:H###">`) and `GBF` (`<WH###>word</WH###>`) in the same parser

---

### 4.5 `esword_parser.py` — e-Sword SQLite Parser

**Input:** Path to `.bblx` or `.bbli` file
**Output:** Iterator of `(book_num, chapter, verse, word_text, strongs_id, word_position)` tuples
**Dependencies:** `sqlite3` (stdlib), `re`

```python
class ESwordBible:
    # GBF-style tags: <WH7225>word</WH7225> or <WG2316>word</WG2316>
    STRONG_TAG_RE = re.compile(
        r'<W([HG])(\d+)>(.*?)</W[HG]\d+>', re.DOTALL
    )
    # RTF control words to strip before processing
    RTF_STRIP_RE = re.compile(r'\{\\rtf[^}]*\}|\\[a-z]+\d*\s?|[{}]')

    def __init__(self, db_path: Path):
        self.conn = sqlite3.connect(str(db_path))
        meta = self.conn.execute(
            'SELECT OT_Strong, NT_Strong FROM Details'
        ).fetchone()
        self.has_ot_strongs = bool(meta[0])
        self.has_nt_strongs = bool(meta[1])

    def verses(self) -> Iterator[ESwordVerse]:
        """Yield ESwordVerse objects for all verses with Strong's data."""
        ...

    def _parse_scripture(self, text: str, book: int, ch: int, v: int
                         ) -> List[Tuple[str, int, int]]:
        """Extract (word_text, strongs_id, position) triples from Scripture column."""
        # 1. Strip RTF markup if present
        # 2. Find all <WH####> or <WG####> tags
        # 3. Return list of (word, strongs_id, position)
        ...
```

**Book number mapping:**
e-Sword uses 1–66 sequential numbering (1=Gen, 40=Matt). Map to OSIS abbreviation via lookup table.

---

## 5. Importer Specifications

### 5.1 `stepbible_strongs.py` — STEPBible TOTHT/TNTG Importer (PRIMARY)

**Class:** `StepBibleStrongsImporter(BaseImporter)`
**Source path:** Directory containing TOTHT + TNTG files
**Algorithm:**

```
1. Build KJV word lookup:
   word_lookup[book_id][chapter][verse] = [(word_id, text, word_position), ...]
   (query bible_word for the KJV version once; index by verse coordinates)

2. Build valid_strongs_ids frozenset from bible_strongs

3. For each StepBibleRow from stepbible_parser:
   a. Resolve book_id from OSIS abbreviation
   b. If gloss is empty/untranslated → result.skipped++; continue
   c. Find candidate KJV word(s) in word_lookup[book_id][chapter][verse]
      - Exact match (case-insensitive, stripped punctuation) → take first match
      - If no exact match → try stem match (word.startswith(gloss) or gloss in word)
      - If still no match → result.skipped++; continue
   d. If strongs_id not in valid_strongs_ids → result.skipped++; continue
   e. batch.append({strongs_id, word_id, word_end_id=word_id})
   f. Flush batch every BATCH_SIZE rows with ON CONFLICT DO NOTHING

4. Clear and re-populate strongs_word_junction (use --replace flag to truncate first)
```

**CLI flags to add to `run_import.py`:**
- `--replace` — truncate `strongs_word_junction` before importing (to replace bad position-based data)
- `--testament OT|NT|both`

---

### 5.2 `usfm_strongs.py` — eBible USFM Importer

Same algorithm as StepBible but uses `UsfmWordEntry` from `usfm_parser.py`.
The `word_text` field is directly the KJV English word → simpler matching than STEPBible gloss.

---

### 5.3 `sword_lexicon.py` — SWORD Lexicon Importer (Thayer/BDB)

**Source:** Crosswire Thayer or BDB SWORD module (RawLD format)
**Target table:** `lexicon_entry`
**Schema of lexicon_entry model** (from `models.py`):
```python
class LexiconEntry(db.Model):
    id         = Column(Integer, PK)
    strongs_id = Column(SmallInteger, FK → bible_strongs.strongs_id)
    source     = Column(String 50)   # 'Thayer', 'BDB', etc.
    content    = Column(Text)        # full lexicon article text
```

**RawLD format:** Lexicons in SWORD use `RawLD` driver — two files per module:
- `.idx` — fixed-width index: sorted key entries, each `[key_text\0][8-byte seek+size into .dat]`
- `.dat` — concatenated content records

Key format for Strong's lexicons: keys are `H0001`, `H0002`, etc. (zero-padded).
Content is OSIS or ThML XML with the full lexical article.

---

### 5.4 `sword_commentary.py` — SWORD Commentary Importer (MHC)

**Source:** Crosswire MHC (Matthew Henry Commentary) — zCom format
**Target table:** `commentary`
**Algorithm:** Same binary parsing as zText but using zCom driver. Keys are verse references; content is ThML/OSIS XML of the commentary paragraph.

---

## 6. Migration Plan

### Phase 1 — Download sources (manual, one-time)

```bash
# STEPBible (recommended)
git clone https://github.com/STEPBible/STEPBible-Data.git sourceMaterials/STEPBible

# eBible USFM (fallback / verification)
wget https://ebible.org/Scriptures/eng-kjv_usfm.zip -O sourceMaterials/ebible_kjv_usfm.zip
cd sourceMaterials && unzip ebible_kjv_usfm.zip -d ebible_kjv_usfm/

# SWORD modules
wget https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/KJVS.zip -O sourceMaterials/sword/KJVS.zip
wget https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/Thayer.zip -O sourceMaterials/sword/Thayer.zip
wget https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/BDB.zip -O sourceMaterials/sword/BDB.zip
wget https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/MHC.zip -O sourceMaterials/sword/MHC.zip
```

### Phase 2 — Implement parsers (this directory)

Order: `stepbible_parser.py` → `stepbible_strongs.py` (highest ROI, solves both OT + NT)

### Phase 3 — Clear and re-import junction table

```bash
# IMPORTANT: truncates strongs_word_junction first (replaces bad position-based data)
python scripts/run_import.py stepbible_strongs \
    --file sourceMaterials/STEPBible \
    --replace \
    --testament both

# Verify with diagnostic script
python scripts/check_strongs_gen1_1.py
```

### Phase 4 — Import lexicons

```bash
python scripts/run_import.py sword_lexicon \
    --file sourceMaterials/sword/Thayer.zip \
    --source Thayer

python scripts/run_import.py sword_lexicon \
    --file sourceMaterials/sword/BDB.zip \
    --source BDB
```

### Phase 5 — Import commentary

```bash
python scripts/run_import.py sword_commentary \
    --file sourceMaterials/sword/MHC.zip \
    --source MHC
```

---

## 7. Attribution Requirements

| Source | License | Required Attribution |
|---|---|---|
| STEPBible TOTHT/TNTG | CC BY 4.0 | "Tyndale House, Cambridge" in app About page |
| eBible KJV USFM | Public Domain | None required |
| Crosswire SWORD modules | Public Domain | None required (KJV, Strong's, Thayer, BDB, MHC all PD) |
| morphhb (already in project) | CC BY 4.0 | "Open Scriptures Hebrew Bible" |
| MorphGNT Tischendorf | CC BY-SA 3.0 | Attribution + ShareAlike |

---

## 8. Testing Strategy

Each parser should have unit tests in `tests/test_sword_parsers.py`:
- `test_stepbible_parser_gen1_1` — parse 7 Gen 1:1 Hebrew rows, assert strongs_ids match expected
- `test_usfm_parser_gen1_1` — parse USFM Gen 1:1, assert 5 tagged words
- `test_sword_ztext_read_verse` — read a known verse from a test fixture
- `test_esword_parse_scripture` — parse `<WH7225>beginning</WH7225>` markup
- `test_stepbible_importer_dry_run` — end-to-end dry run, assert inserted=0, skipped=N

---

## 9. Open Questions

1. **KJVS word-level?** Download and inspect `KJVS.zip` before building SWORD binary parser — confirm whether Strong's are word-level tags or verse-level appendix.
2. **STEPBible Gloss vs KJV word match rate** — run `check_strongs_gen1_1.py` after STEPBible import to measure accuracy. Expected match rate >95% for OT; may be lower for NT (KJV uses archaic forms).
3. **Morphology storage** — `BibleWord` and `BibleStrongs` models don't currently store morphology codes (e.g., `HVqp3ms`). Add a `morphology` column to `BibleWord` if STEPBible morphology data is desired.
4. **`--replace` safety** — truncating `strongs_word_junction` is destructive. Consider a `--backup` flag that renames the table before truncating.
