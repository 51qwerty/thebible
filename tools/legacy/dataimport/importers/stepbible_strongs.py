"""
STEPBible Strong's Junction importer.

Populates the ``strongs_word_junction`` table by reading STEPBible
TAHOT (Translators Amalgamated Hebrew OT) and TAGNT (Translators
Amalgamated Greek NT) tab-separated files.  Unlike the position-based
:class:`StrongsJunctionImporter`, this importer uses the English gloss
column in each file to locate the matching KJV word within the verse,
giving semantically correct Strong's→word links.

Sources
-------
OT (Hebrew) — 4 TAHOT files::

    TAHOT Gen-Deu - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Jos-Est - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Job-Sng - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Isa-Mal - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt

NT (Greek) — 2 TAGNT files::

    TAGNT Mat-Jhn - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt
    TAGNT Act-Rev - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt

All six files must be placed in the same directory and are discovered
automatically via glob patterns (``TAHOT*.txt`` / ``TAGNT*.txt``).

Column layout
-------------
TAHOT (tab-separated):
    col[0]  Reference ``Gen.1.1#01=L``
    col[3]  English gloss ``in/ beginning``
    col[8]  Root Strong's ``H7225G``

TAGNT (tab-separated):
    col[0]  Reference ``Mat.1.1#01=NKO``
    col[9]  Clean English gloss ``book``
    col[11] Root Strong's ``G0976``

Data rows are identified by ``col[0]`` matching ``^\\w+\\.\\d+\\.\\d+#\\d+``.
Header / commentary lines are skipped automatically.

Strong's number conventions
----------------------------
Hebrew (TAHOT col[8])  ``H7225G``  → ``+7225`` (positive int in DB)
Greek  (TAGNT col[11]) ``G0976``   → ``-976``  (negative int in DB)

KJV word matching
-----------------
For each source row the English gloss is normalised to a lowercase
alphabetic root word.  Within the target verse the KJV ``BibleWord``
rows are pre-loaded into a mutable lookup keyed by
``(book_id, chapter, verse)``.  Matching priority:

1. Exact match against ``word.text.lower().strip(punctuation)``.
2. Prefix match (first 4 characters) when ``len(gloss) >= 4``.
3. Skip (``result.skipped += 1``) when no candidate is found.

Matched words are removed from the candidate list so the same KJV word
is not claimed by two different Hebrew/Greek glosses in the same verse.

Replace mode
------------
When ``replace=True`` is passed (and ``dry_run=False``), the importer
issues ``TRUNCATE TABLE strongs_word_junction`` before processing any
files.  Use this when replacing the position-based data produced by
:class:`StrongsJunctionImporter` with semantically correct mappings.

Idempotency (replace=False)
---------------------------
Uses PostgreSQL ``ON CONFLICT DO NOTHING`` on the composite primary key
``(strongs_id, word_id, word_end_id)``.  Safe to re-run without
``--replace``, though duplicates will merely be skipped.

CC BY licence
-------------
STEPBible data is published under CC BY 4.0 by Tyndale House Cambridge.
See https://github.com/STEPBible for terms.
"""

import logging
import re
import string
import sys
from pathlib import Path
from typing import Iterator

# Ensure project root on sys.path so ``from extensions import db`` resolves
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Data-row sentinel: col[0] must match this pattern.
_DATA_ROW_RE = re.compile(r'^\w+\.\d+\.\d+#\d+')

# Strong's number extractors
_H_NUM_RE = re.compile(r'H(\d+)')   # Hebrew: H7225G → 7225 (positive)
_G_NUM_RE = re.compile(r'G(\d+)')   # Greek:  G0976  → -976 (negative)

# Disambiguation suffix marker in TAGNT col[9] glosses
_GLOSS_DISAMBIG_RE = re.compile(r'[\u00bb|@].*$')  # strip from » or | or @

# Strip [...] brackets in glosses (keep inner text)
_BRACKET_RE = re.compile(r'\[([^\]]*)\]')

# Minimum prefix length for prefix-match fallback
_PREFIX_LEN = 4

# Column indices (0-based)
_OT_REF_COL = 0
_OT_ENGLISH_COL = 3
_OT_ROOT_COL = 8     # Root Strong's e.g. H7225G

_NT_REF_COL = 0
_NT_GLOSS_COL = 9    # Clean English gloss
_NT_STRONGS_COL = 11  # Root Strong's e.g. G0976

# Minimum columns required to be a well-formed data row
_OT_MIN_COLS = 9     # need col[8]
_NT_MIN_COLS = 12    # need col[11]

# ---------------------------------------------------------------------------
# STEPBible → OSIS book abbreviation map
# ---------------------------------------------------------------------------

# Only books whose STEPBible abbreviation differs from their OSIS/BibleBook
# abbreviation are listed here.  Books that are identical (e.g. Gen, Lev,
# Num, Isa, Jer, Dan, Hos, Amos, Mic, Hab, Hag, Mal, Acts, Rom, Gal, Eph,
# Col, Titus, Heb, Jas, Rev …) need no entry.
STEPBIBLE_TO_OSIS: dict[str, str] = {
    # OT differences
    'Deu': 'Deut',
    'Exo': 'Exod',
    'Jdg': 'Judg',
    'Jos': 'Josh',
    'Jol': 'Joel',
    'Jon': 'Jonah',
    'Oba': 'Obad',
    'Nam': 'Nah',
    'Ecc': 'Eccl',
    'Sng': 'Song',
    'Psa': 'Ps',
    'Pro': 'Prov',
    'Rut': 'Ruth',
    'Ezk': 'Ezek',
    'Zep': 'Zeph',
    'Zec': 'Zech',
    '1Sa': '1Sam',
    '2Sa': '2Sam',
    '1Ki': '1Kgs',
    '2Ki': '2Kgs',
    '1Ch': '1Chr',
    '2Ch': '2Chr',
    # OT abbreviations that STEPBible shortens below OSIS standard
    'Amo': 'Amos',
    'Ezr': 'Ezra',
    'Est': 'Esth',
    # NT differences
    'Act': 'Acts',
    'Tit': 'Titus',
    'Mat': 'Matt',
    'Mrk': 'Mark',
    'Luk': 'Luke',
    'Jhn': 'John',
    'Phm': 'Phlm',
    'Php': 'Phil',
    'Jud': 'Jude',
    '1Co': '1Cor',
    '2Co': '2Cor',
    '1Th': '1Thess',
    '2Th': '2Thess',
    '1Ti': '1Tim',
    '2Ti': '2Tim',
    '1Jn': '1John',
    '2Jn': '2John',
    '3Jn': '3John',
    '1Pe': '1Pet',
    '2Pe': '2Pet',
}


# ---------------------------------------------------------------------------
# Gloss extraction helpers
# ---------------------------------------------------------------------------

def _extract_ot_gloss(raw: str) -> str | None:
    """
    Extract a normalised English root word from a TAHOT col[3] gloss.

    The col[3] value encodes morphological context using ``/`` separators
    (e.g. ``'in/ beginning'``, ``'and/ [the] spirit of'``) and may include
    bracketed supplements (``[was]``) and ``<...>`` markers for untranslated
    words.

    Algorithm:
        1. Strip backslash-suffix cantillation annotations (``the/ earth\\׃``).
        2. Split on ``/`` and take the **last** segment — this is the root
           word or phrase after all inseparable-particle prefixes.
        3. Return ``None`` if the segment starts with ``<`` (untranslated).
        4. Strip ``[...]`` brackets, keeping the bracketed text.
        5. Extract all alphabetic tokens and return the **last** one
           (the lexical root, not auxiliary verbs like "he", "it").
        6. Return ``None`` if no alphabetic characters remain.

    Args:
        raw: Raw col[3] string from the TAHOT file.

    Returns:
        Lowercase root word string, or ``None`` if the row should be skipped
        (untranslated object markers, empty glosses, etc.).

    Examples::

        _extract_ot_gloss('in/ beginning')      # → 'beginning'
        _extract_ot_gloss('he created')          # → 'created'
        _extract_ot_gloss('God')                 # → 'god'
        _extract_ot_gloss('<obj.>')              # → None
        _extract_ot_gloss('[the] surface of')    # → 'of'
        _extract_ot_gloss('[was] hovering')      # → 'hovering'
        _extract_ot_gloss('<it> was')            # → None  (starts with <)
    """
    # Step 1: strip backslash-suffix cantillation/punctuation annotations.
    # The backslash marks where Hebrew punctuation is attached; everything
    # after it is not part of the English gloss.
    backslash_pos = raw.find('\\')
    if backslash_pos != -1:
        raw = raw[:backslash_pos]

    # Step 2: take the last segment after all '/' separators (root word zone)
    segment = raw.split('/')[-1].strip()

    # Step 3: untranslated markers begin with '<' (e.g. '<obj.>', '<it>')
    if not segment or segment.lstrip().startswith('<'):
        return None

    # Step 4: expand [...] brackets — strip the brackets, keep inner text
    segment = _BRACKET_RE.sub(r'\1', segment)

    # Step 5: collect all alphabetic tokens, take the last one (root verb/noun)
    tokens = re.findall(r'[a-zA-Z]+', segment)
    if not tokens:
        return None

    return tokens[-1].lower()


def _extract_nt_gloss(raw: str) -> str | None:
    """
    Extract a normalised English root word from a TAGNT col[9] gloss.

    TAGNT col[9] contains clean English glosses but may include:
    - Disambiguation suffixes after ``»`` (e.g. ``Jesus»Jesus|Jesus@Mat.1.1``)
    - Bracketed supplements (e.g. ``[The] book``)
    - Multi-word glosses (e.g. ``to beget``, ``out of``)

    Algorithm:
        1. Strip at ``»``, ``|``, or ``@`` (disambiguation / cross-ref suffix).
        2. Strip ``[...]`` brackets, keeping inner text.
        3. Strip leading ``to `` infinitive marker.
        4. Return the first alphabetic word from the result (lowercased).
        5. Return ``None`` if no alphabetic characters remain.

    Args:
        raw: Raw col[9] string from the TAGNT file.

    Returns:
        Lowercase gloss word, or ``None`` if the gloss cannot be used.

    Examples::

        _extract_nt_gloss('book')                            # → 'book'
        _extract_nt_gloss('Jesus»Jesus|Jesus@Mat.1.1')       # → 'jesus'
        _extract_nt_gloss('to beget')                        # → 'beget'
        _extract_nt_gloss('[The] book')                      # → 'the'  (after strip)
        _extract_nt_gloss('out of')                          # → 'out'
    """
    # Step 1: strip disambiguation suffix — everything from '»', '|', or '@'
    raw = _GLOSS_DISAMBIG_RE.sub('', raw).strip()

    # Step 2: expand [...] brackets — strip brackets, keep inner text
    raw = _BRACKET_RE.sub(r'\1', raw).strip()

    # Step 3: strip leading infinitive marker
    if raw.lower().startswith('to '):
        raw = raw[3:].strip()

    # Step 4: return the first alphabetic word
    m = re.search(r'[a-zA-Z]+', raw)
    return m.group(0).lower() if m else None


# ---------------------------------------------------------------------------
# Strong's number parsing
# ---------------------------------------------------------------------------

def _parse_ot_strongs(raw: str) -> int | None:
    """
    Parse a Hebrew Strong's integer from TAHOT col[8].

    Format examples: ``H7225G``, ``H0430G``, ``H1254A``, ``H0853_A``,
    ``H5921A_A``, ``H7121H_A``.

    Regex ``r'H(\\d+)'`` extracts the numeric portion; ``int()`` strips
    leading zeros automatically.  The result is a positive integer
    (Hebrew convention in the DB).

    Args:
        raw: Raw col[8] string from the TAHOT file.

    Returns:
        Positive integer Strong's ID, or ``None`` if the field is empty
        or does not contain an ``H``-prefixed number.
    """
    if not raw:
        return None
    m = _H_NUM_RE.search(raw)
    return int(m.group(1)) if m else None


def _parse_nt_strongs(raw: str) -> int | None:
    """
    Parse a Greek Strong's integer from TAGNT col[11].

    Format examples: ``G0976``, ``G2424G``, ``G5207_A``, ``G2464_B``.

    Regex ``r'G(\\d+)'`` extracts the numeric portion.  The result is a
    **negative** integer (Greek convention in the DB — positive = Hebrew,
    negative = Greek).

    Args:
        raw: Raw col[11] string from the TAGNT file.

    Returns:
        Negative integer Strong's ID, or ``None`` if the field is empty
        or does not contain a ``G``-prefixed number.
    """
    if not raw:
        return None
    m = _G_NUM_RE.search(raw)
    return -int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# KJV word lookup builder
# ---------------------------------------------------------------------------

def _build_word_lookup(
    BibleWord,
    version_id: int,
) -> dict[tuple[int, int, int], list[list]]:
    """
    Build an in-memory word lookup from all KJV ``BibleWord`` rows.

    Returns a dict keyed by ``(book_id, chapter, verse)`` where each value
    is a list of ``[word_id, normalised_text]`` pairs.  Normalised text is
    ``word.text.lower().strip(string.punctuation)``.

    The inner lists are mutable so that matched entries can be marked as
    used by setting their slot to ``None`` (prevents the same KJV word
    from being claimed by two source glosses in the same verse).

    Args:
        BibleWord: The SQLAlchemy ``BibleWord`` model class.
        version_id: Database ID of the target Bible version.

    Returns:
        ``dict[(book_id, chapter, verse) -> list[[word_id, normalised_text]]]``
    """
    all_words = (
        BibleWord.query
        .filter_by(version_id=version_id)
        .order_by(BibleWord.book_id, BibleWord.chapter,
                  BibleWord.verse, BibleWord.word_position)
        .all()
    )
    lookup: dict[tuple[int, int, int], list[list]] = {}
    for w in all_words:
        key = (w.book_id, w.chapter, w.verse)
        norm = w.text.lower().strip(string.punctuation)
        lookup.setdefault(key, []).append([w.id, norm])
    return lookup


# ---------------------------------------------------------------------------
# Gloss → word_id resolution
# ---------------------------------------------------------------------------

def _find_word_id(
    candidates: list[list],
    gloss_norm: str,
) -> int | None:
    """
    Find the best matching KJV word ID for a normalised gloss string.

    Scans *candidates* (a mutable list of ``[word_id, normalised_text]``
    pairs from the verse's word lookup) and returns the ``word_id`` of the
    first match.  On success the matched slot is set to ``None`` so it
    cannot be reused within the same verse.

    Match priority:
        1. **Exact match**: ``candidate_text == gloss_norm``
        2. **Prefix match**: first 4 characters overlap (handles tense/number
           variants like "created"/"create", "heavens"/"heaven", "begat"/"beget").
           Only applied when ``len(gloss_norm) >= _PREFIX_LEN``.

    Args:
        candidates: Mutable list of ``[word_id, normalised_text]`` for one
            verse.  Matched entries are nullified in place.
        gloss_norm: Normalised English gloss to match.

    Returns:
        Matching ``word_id`` integer, or ``None`` if no candidate matches.
    """
    prefix = gloss_norm[:_PREFIX_LEN]
    use_prefix = len(gloss_norm) >= _PREFIX_LEN

    # Pass 1: exact match
    for slot in candidates:
        if slot is None:
            continue
        if slot[1] == gloss_norm:
            word_id = slot[0]
            slot[0] = None  # mark used
            slot[1] = None
            return word_id

    # Pass 2: prefix match (only for words of sufficient length)
    if use_prefix:
        for slot in candidates:
            if slot is None:
                continue
            cand_text: str = slot[1]
            if cand_text is None:
                continue
            cand_prefix = cand_text[:_PREFIX_LEN]
            if cand_prefix == prefix or cand_text.startswith(gloss_norm[:_PREFIX_LEN]):
                word_id = slot[0]
                slot[0] = None
                slot[1] = None
                return word_id

    return None


# ---------------------------------------------------------------------------
# File-level record iterators
# ---------------------------------------------------------------------------

def _iter_tahot_file(
    file_path: Path,
    book_abbr_to_id: dict[str, int],
) -> Iterator[tuple[int, int, int, int, str]]:
    """
    Yield ``(book_id, chapter, verse, strongs_id, gloss_norm)`` tuples
    from a single TAHOT file.

    Skips:
    - Header/commentary lines (col[0] does not match data-row pattern).
    - Rows where col[8] is empty or contains no ``H``-prefixed number.
    - Rows where the English gloss (col[3]) yields ``None`` (untranslated).
    - Rows whose book abbreviation is unrecognised (warning is logged).

    Args:
        file_path: Absolute path to the TAHOT ``.txt`` file.
        book_abbr_to_id: Maps OSIS book abbreviation → ``BibleBook.id``.

    Yields:
        ``(book_id, chapter, verse, strongs_id, gloss_norm)``
    """
    _warned_books: set[str] = set()

    with open(file_path, encoding='utf-8-sig') as fh:
        for line in fh:
            cols = line.rstrip('\n').split('\t')

            # Must have enough columns and a valid data-row reference
            if len(cols) < _OT_MIN_COLS:
                continue
            if not _DATA_ROW_RE.match(cols[_OT_REF_COL]):
                continue

            # Parse reference: 'Gen.1.1#01=L' → book='Gen', ch=1, v=1
            ref_field = cols[_OT_REF_COL]
            dot_parts = ref_field.split('.')
            if len(dot_parts) < 3:
                continue
            step_book = dot_parts[0]
            try:
                chapter = int(dot_parts[1])
                verse = int(dot_parts[2].split('#')[0])
            except (ValueError, IndexError):
                continue

            # Map STEPBible abbreviation → OSIS abbreviation
            osis_abbr = STEPBIBLE_TO_OSIS.get(step_book, step_book)
            book_id = book_abbr_to_id.get(osis_abbr)
            if book_id is None:
                if osis_abbr not in _warned_books:
                    logger.warning(
                        "Unrecognised book abbreviation %r (OSIS: %r) — "
                        "skipping all rows for this book in %s",
                        step_book, osis_abbr, file_path.name,
                    )
                    _warned_books.add(osis_abbr)
                continue

            # Parse Strong's from col[8]
            strongs_id = _parse_ot_strongs(cols[_OT_ROOT_COL])
            if strongs_id is None:
                continue

            # Extract English gloss from col[3]
            gloss_norm = _extract_ot_gloss(cols[_OT_ENGLISH_COL])
            if gloss_norm is None:
                continue

            yield book_id, chapter, verse, strongs_id, gloss_norm


def _iter_tagnt_file(
    file_path: Path,
    book_abbr_to_id: dict[str, int],
) -> Iterator[tuple[int, int, int, int, str]]:
    """
    Yield ``(book_id, chapter, verse, strongs_id, gloss_norm)`` tuples
    from a single TAGNT file.

    Skips:
    - Header/commentary lines (col[0] does not match data-row pattern).
    - Rows where col[11] is empty or contains no ``G``-prefixed number.
    - Rows where the English gloss (col[9]) yields ``None``.
    - Rows whose book abbreviation is unrecognised (warning is logged).

    Args:
        file_path: Absolute path to the TAGNT ``.txt`` file.
        book_abbr_to_id: Maps OSIS book abbreviation → ``BibleBook.id``.

    Yields:
        ``(book_id, chapter, verse, strongs_id, gloss_norm)``
    """
    _warned_books: set[str] = set()

    with open(file_path, encoding='utf-8-sig') as fh:
        for line in fh:
            cols = line.rstrip('\n').split('\t')

            if len(cols) < _NT_MIN_COLS:
                continue
            if not _DATA_ROW_RE.match(cols[_NT_REF_COL]):
                continue

            # Parse reference: 'Mat.1.1#01=NKO' → book='Mat', ch=1, v=1
            ref_field = cols[_NT_REF_COL]
            dot_parts = ref_field.split('.')
            if len(dot_parts) < 3:
                continue
            step_book = dot_parts[0]
            try:
                chapter = int(dot_parts[1])
                verse = int(dot_parts[2].split('#')[0])
            except (ValueError, IndexError):
                continue

            # Map STEPBible abbreviation → OSIS abbreviation
            osis_abbr = STEPBIBLE_TO_OSIS.get(step_book, step_book)
            book_id = book_abbr_to_id.get(osis_abbr)
            if book_id is None:
                if osis_abbr not in _warned_books:
                    logger.warning(
                        "Unrecognised book abbreviation %r (OSIS: %r) — "
                        "skipping all rows for this book in %s",
                        step_book, osis_abbr, file_path.name,
                    )
                    _warned_books.add(osis_abbr)
                continue

            # Parse Strong's from col[11]
            strongs_id = _parse_nt_strongs(cols[_NT_STRONGS_COL])
            if strongs_id is None:
                continue

            # Extract English gloss from col[9]
            gloss_norm = _extract_nt_gloss(cols[_NT_GLOSS_COL])
            if gloss_norm is None:
                continue

            yield book_id, chapter, verse, strongs_id, gloss_norm


# ---------------------------------------------------------------------------
# Batch flush
# ---------------------------------------------------------------------------

def _flush_junction_batch(db, StrongsWordJunction, batch: list[dict]) -> int:
    """
    Insert a batch of junction rows using ``ON CONFLICT DO NOTHING``.

    Args:
        db: Flask-SQLAlchemy ``db`` object.
        StrongsWordJunction: ORM model class with ``__table__`` attribute.
        batch: List of dicts with keys ``strongs_id``, ``word_id``,
            ``word_end_id``.

    Returns:
        Number of rows actually inserted (conflicts excluded).
        When the DBAPI returns ``-1`` for rowcount (driver limitation with
        ``ON CONFLICT DO NOTHING``), ``len(batch)`` is returned as an
        upper-bound approximation.
    """
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    stmt = (
        pg_insert(StrongsWordJunction.__table__)
        .values(batch)
        .on_conflict_do_nothing()
    )
    proxy = db.session.execute(stmt)
    db.session.commit()
    return proxy.rowcount if proxy.rowcount >= 0 else len(batch)


# ---------------------------------------------------------------------------
# Importer
# ---------------------------------------------------------------------------

class StepBibleStrongsImporter(BaseImporter):
    """
    Import Strong's word junctions from STEPBible TAHOT/TAGNT files.

    Replaces the position-based :class:`StrongsJunctionImporter` with
    semantically correct Strong's→KJV word mappings derived from the
    English gloss columns in the STEPBible TAHOT and TAGNT datasets.

    Class attributes:
        TAHOT_PATTERN: Glob pattern for OT source files.
        TAGNT_PATTERN: Glob pattern for NT source files.

    Args (via ``run()`` kwargs):
        version_abbr (str): Bible version abbreviation for ``BibleVersion``
            lookup (default ``'KJV'``).
        replace (bool): When ``True`` and ``dry_run=False``, issues
            ``TRUNCATE TABLE strongs_word_junction`` before importing so
            that stale position-based rows are removed.  Defaults to
            ``False``.

    Usage::

        from pathlib import Path
        from scripts.dataimport.importers.stepbible_strongs import (
            StepBibleStrongsImporter,
        )

        importer = StepBibleStrongsImporter()
        result = importer.run(
            Path('sourceMaterials/STEPBible/Translators Amalgamated OT+NT'),
            dry_run=False,
            version_abbr='KJV',
            replace=True,
        )
        print(result)   # inserted=..., skipped=..., errors=0
    """

    TAHOT_PATTERN: str = 'TAHOT*.txt'
    TAGNT_PATTERN: str = 'TAGNT*.txt'

    @property
    def name(self) -> str:
        return 'stepbible_strongs'

    @property
    def description(self) -> str:
        return (
            "Import Strong's word junctions from STEPBible TAHOT/TAGNT "
            "(replaces position-based data)"
        )

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the STEPBible Strong's junction import.

        Discovers all TAHOT and TAGNT files in *source_path*, processes OT
        files first (alphabetically), then NT files (alphabetically).  For
        each source row the English gloss is matched against the KJV
        ``BibleWord`` table; successful matches produce one
        ``strongs_word_junction`` row per ``(strongs_id, word_id)`` pair.

        Args:
            source_path: Directory containing the STEPBible TAHOT/TAGNT
                ``.txt`` files.
            dry_run: When ``True``, parse and count records without writing
                to the database.
            **kwargs:
                version_abbr (str): Bible version abbreviation (default
                    ``'KJV'``).
                replace (bool): Truncate ``strongs_word_junction`` before
                    importing (default ``False``).

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.

        Raises:
            FileNotFoundError: When *source_path* does not exist.
            ValueError: When the specified Bible version is not in the DB.
        """
        result = ImportResult()
        version_abbr: str = kwargs.get('version_abbr', 'KJV')
        replace: bool = bool(kwargs.get('replace', False))

        if not source_path.exists():
            raise FileNotFoundError(f"Source path not found: {source_path}")

        # Discover source files
        tahot_files = sorted(source_path.glob(self.TAHOT_PATTERN))
        tagnt_files = sorted(source_path.glob(self.TAGNT_PATTERN))

        if not tahot_files and not tagnt_files:
            msg = (
                f"No TAHOT*.txt or TAGNT*.txt files found in {source_path}. "
                "Ensure the STEPBible 'Translators Amalgamated OT+NT' directory "
                "is the source path."
            )
            result.errors.append(msg)
            logger.error(msg)
            return result

        logger.info(
            "Found %d TAHOT file(s) and %d TAGNT file(s) in %s",
            len(tahot_files), len(tagnt_files), source_path,
        )

        # ------------------------------------------------------------------
        # Database setup (skipped in dry-run)
        # ------------------------------------------------------------------
        if not dry_run:
            from extensions import db
            from sqlalchemy import text
            from modules.bible_study.models import (
                BibleVersion,
                BibleBook,
                BibleWord,
                BibleStrongs,
                StrongsWordJunction,
            )

            version = BibleVersion.query.filter_by(
                abbreviation=version_abbr
            ).first()
            if version is None:
                raise ValueError(
                    f"BibleVersion {version_abbr!r} not found in database. "
                    "Run the bible_words importer first."
                )
            version_id: int = version.id

            # Replace mode: truncate the table before importing
            if replace:
                db.session.execute(text('TRUNCATE TABLE strongs_word_junction'))
                db.session.commit()
                logger.info("Truncated strongs_word_junction (replace=True)")

            # Valid Strong's IDs guard — prevents FK constraint violations
            valid_strongs_ids: frozenset[int] = frozenset(
                row[0]
                for row in db.session.query(BibleStrongs.strongs_id).all()
            )
            logger.info(
                "Loaded %d valid Strong's IDs from bible_strongs",
                len(valid_strongs_ids),
            )

            # Book abbreviation → PK mapping
            book_abbr_to_id: dict[str, int] = {
                b.abbreviation: b.id
                for b in BibleBook.query.all()
            }

            # Pre-load all KJV word rows into memory keyed by (book,ch,v)
            logger.info(
                "Loading KJV BibleWord rows for version_id=%d …", version_id
            )
            word_lookup = _build_word_lookup(BibleWord, version_id)
            logger.info(
                "Word lookup ready — %d verse keys", len(word_lookup)
            )

        else:
            # Dry-run: no DB access; use empty sentinels
            db = None
            BibleWord = None
            StrongsWordJunction = None
            version_id = -1
            book_abbr_to_id = {}
            valid_strongs_ids = frozenset()
            word_lookup: dict = {}

        # ------------------------------------------------------------------
        # Process OT (TAHOT) files
        # ------------------------------------------------------------------
        for tahot_file in tahot_files:
            logger.info("OT: processing %s", tahot_file.name)
            file_inserted, file_skipped = self._process_file(
                row_iter=_iter_tahot_file(tahot_file, book_abbr_to_id),
                word_lookup=word_lookup,
                valid_strongs_ids=valid_strongs_ids,
                db=db,
                StrongsWordJunction=StrongsWordJunction,
                dry_run=dry_run,
                result=result,
            )
            logger.info(
                "OT: %s — inserted=%d skipped=%d",
                tahot_file.name, file_inserted, file_skipped,
            )

        # ------------------------------------------------------------------
        # Process NT (TAGNT) files
        # ------------------------------------------------------------------
        for tagnt_file in tagnt_files:
            logger.info("NT: processing %s", tagnt_file.name)
            file_inserted, file_skipped = self._process_file(
                row_iter=_iter_tagnt_file(tagnt_file, book_abbr_to_id),
                word_lookup=word_lookup,
                valid_strongs_ids=valid_strongs_ids,
                db=db,
                StrongsWordJunction=StrongsWordJunction,
                dry_run=dry_run,
                result=result,
            )
            logger.info(
                "NT: %s — inserted=%d skipped=%d",
                tagnt_file.name, file_inserted, file_skipped,
            )

        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _process_file(
        self,
        row_iter: Iterator[tuple[int, int, int, int, str]],
        word_lookup: dict[tuple[int, int, int], list[list]],
        valid_strongs_ids: frozenset[int],
        db,
        StrongsWordJunction,
        dry_run: bool,
        result: ImportResult,
    ) -> tuple[int, int]:
        """
        Consume one file's row iterator and accumulate junction records.

        For each ``(book_id, chapter, verse, strongs_id, gloss_norm)``
        tuple the method:

        1. Guards against unknown Strong's IDs (FK constraint).
        2. Performs exact-then-prefix word matching via :func:`_find_word_id`.
        3. Accumulates matching rows into a batch and flushes at
           :attr:`BATCH_SIZE` intervals using
           ``ON CONFLICT DO NOTHING`` upsert.

        In dry-run mode all matched rows are counted as ``skipped`` (no DB
        write occurs).

        Args:
            row_iter: Iterator of ``(book_id, chapter, verse, strongs_id,
                gloss_norm)`` tuples produced by :func:`_iter_tahot_file` or
                :func:`_iter_tagnt_file`.
            word_lookup: Pre-built verse→candidates lookup from
                :func:`_build_word_lookup`.
            valid_strongs_ids: Frozenset of known Strong's IDs for FK guard.
            db: Flask-SQLAlchemy ``db`` object (``None`` in dry-run).
            StrongsWordJunction: ORM model class (``None`` in dry-run).
            dry_run: When ``True`` count but do not write.
            result: :class:`ImportResult` mutated in place with totals.

        Returns:
            ``(file_inserted, file_skipped)`` counts for this file.
        """
        batch: list[dict] = []
        file_inserted = 0
        file_skipped = 0

        for book_id, chapter, verse, strongs_id, gloss_norm in row_iter:
            # FK guard: skip rows whose Strong's ID is not in bible_strongs
            if not dry_run and strongs_id not in valid_strongs_ids:
                result.skipped += 1
                file_skipped += 1
                continue

            if dry_run:
                # Dry-run: count as skipped (no DB access)
                result.skipped += 1
                file_skipped += 1
                continue

            # Find matching KJV word in the verse
            candidates = word_lookup.get((book_id, chapter, verse))
            if not candidates:
                result.skipped += 1
                file_skipped += 1
                continue

            word_id = _find_word_id(candidates, gloss_norm)
            if word_id is None:
                result.skipped += 1
                file_skipped += 1
                continue

            batch.append({
                'strongs_id': strongs_id,
                'word_id': word_id,
                'word_end_id': word_id,  # single-word mapping
            })

            if len(batch) >= self.BATCH_SIZE:
                inserted = _flush_junction_batch(db, StrongsWordJunction, batch)
                conflicts = len(batch) - inserted
                result.inserted += inserted
                result.skipped += conflicts
                file_inserted += inserted
                file_skipped += conflicts
                batch = []

        # Flush remaining rows
        if not dry_run and batch:
            inserted = _flush_junction_batch(db, StrongsWordJunction, batch)
            conflicts = len(batch) - inserted
            result.inserted += inserted
            result.skipped += conflicts
            file_inserted += inserted
            file_skipped += conflicts

        return file_inserted, file_skipped
