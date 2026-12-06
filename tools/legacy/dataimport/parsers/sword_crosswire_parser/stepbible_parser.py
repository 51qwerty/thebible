"""
STEPBible TOTHT / TNTG tab-delimited file parser.

Parses the two STEPBible open-licence data files:
  - TOTHT OT Heb+Str+Gloss - STEPBible.org CC BY.txt  (Old Testament)
  - TNTG NT Grk+Str+Gloss - STEPBible.org CC BY.txt   (New Testament)

Each file has one Hebrew or Greek word per row, with the KJV English gloss for
that word occurrence in the ``Gloss`` column.  This gives a direct
Hebrew/Greek-word → KJV-English-word mapping with no alignment algorithm needed.

Attribution required (CC BY 4.0): "Tyndale House, Cambridge"

Typical usage::

    from pathlib import Path
    from scripts.dataimport.parsers.sword_crosswire_parser.stepbible_parser import (
        parse_stepbible_file,
        StepBibleRow,
    )

    for row in parse_stepbible_file(Path('TOTHT OT Heb+Str+Gloss.txt'), testament='OT'):
        print(row.book, row.chapter, row.verse, row.strongs_id, row.gloss)
"""

import csv
import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple, Optional


# ---------------------------------------------------------------------------
# Named tuple
# ---------------------------------------------------------------------------

class StepBibleRow(NamedTuple):
    """One word occurrence from a STEPBible TOTHT or TNTG file.

    Attributes:
        book: OSIS book abbreviation, e.g. ``"Gen"``, ``"Matt"``.
        chapter: Chapter number (1-based).
        verse: Verse number (1-based).
        word_num: 1-based word position within the verse (from ``#01`` suffix).
        orig_text: Hebrew or Greek script form of the word.
        translit: Romanised transliteration.
        strongs_id: Positive integer for Hebrew entries, negative for Greek.
        morph: Morphology code string (e.g. ``"HVqp3ms"``).
        gloss: KJV English rendering for this occurrence, or ``None`` when the
            word is untranslated (e.g. the direct-object marker H853).
        testament: ``'OT'`` or ``'NT'``.
    """

    book: str
    chapter: int
    verse: int
    word_num: int
    orig_text: str
    translit: str
    strongs_id: int
    morph: str
    gloss: Optional[str]
    testament: str


# ---------------------------------------------------------------------------
# Regex constants
# ---------------------------------------------------------------------------

# Matches "Gen.1.1#01" — captures book, chapter, verse, word_num
_REF_RE = re.compile(
    r'^(?P<book>[A-Za-z0-9]+)'   # book abbreviation
    r'\.(?P<chap>\d+)'            # chapter
    r'\.(?P<verse>\d+)'           # verse
    r'#(?P<word>\d+)$'            # word number (zero-padded, e.g. 01)
)

# Matches a Strong's token like "H7225", "G2316", "H1254a"
# Captures prefix letter and numeric portion separately; trailing letter ignored.
_STRONGS_RE = re.compile(r'^([HG])(\d+)[a-z]?$', re.IGNORECASE)

# Gloss values that should be treated as "no English equivalent"
_UNTRANSLATED_GLOSSES = frozenset({'[untranslated]', '[untr.]', ''})


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def osis_book_from_ref(ref_str: str) -> str:
    """Extract the OSIS book abbreviation from a STEPBible ``Ref`` string.

    Args:
        ref_str: A value like ``"Gen.1.1#01"`` or ``"Rev.22.21#27"``.

    Returns:
        The book portion before the first ``.``, e.g. ``"Gen"`` or ``"Rev"``.

    Raises:
        ValueError: When *ref_str* does not match the expected pattern.

    Examples::

        >>> osis_book_from_ref("Gen.1.1#01")
        'Gen'
        >>> osis_book_from_ref("Rev.22.21#27")
        'Rev'
    """
    match = _REF_RE.match(ref_str.strip())
    if not match:
        raise ValueError(f"Unrecognised STEPBible Ref format: {ref_str!r}")
    return match.group('book')


def _parse_ref(ref_str: str) -> tuple[str, int, int, int]:
    """Parse a full STEPBible ``Ref`` value into its four components.

    Args:
        ref_str: E.g. ``"Gen.1.1#01"``.

    Returns:
        Tuple of ``(book, chapter, verse, word_num)``.

    Raises:
        ValueError: When *ref_str* does not match the expected format.
    """
    match = _REF_RE.match(ref_str.strip())
    if not match:
        raise ValueError(f"Unrecognised STEPBible Ref format: {ref_str!r}")
    return (
        match.group('book'),
        int(match.group('chap')),
        int(match.group('verse')),
        int(match.group('word')),
    )


def _parse_strongs(strong_str: str) -> Optional[int]:
    """Convert a STEPBible ``Strong`` cell value to a signed integer ID.

    Convention (matching the rest of this project):
      - Hebrew entries (``H``) → positive integer
      - Greek entries (``G``) → negative integer
      - Empty or unparseable → ``None``

    Trailing letters on compound numbers (e.g. ``"H1254a"``) are stripped
    before conversion.

    Args:
        strong_str: Raw cell text, e.g. ``"H7225"``, ``"G2316"``,
            ``"H1254a"``, or ``""`` for untranslated words.

    Returns:
        Signed integer Strong's ID, or ``None`` when the value is empty or
        cannot be parsed.

    Examples::

        >>> _parse_strongs("H7225")
        7225
        >>> _parse_strongs("G2316")
        -2316
        >>> _parse_strongs("H1254a")
        1254
        >>> _parse_strongs("") is None
        True
    """
    raw = strong_str.strip()
    if not raw:
        return None

    match = _STRONGS_RE.match(raw)
    if not match:
        return None

    prefix = match.group(1).upper()
    number = int(match.group(2))
    return number if prefix == 'H' else -number


def _detect_testament(filepath: Path, testament_hint: str) -> str:
    """Resolve the testament string from the hint or from the file path.

    Args:
        filepath: Path to the source file.
        testament_hint: Caller-supplied hint (``'OT'``, ``'NT'``, or ``''``).

    Returns:
        ``'OT'`` or ``'NT'``.

    Raises:
        ValueError: When the testament cannot be determined.
    """
    if testament_hint.upper() in ('OT', 'NT'):
        return testament_hint.upper()

    name_upper = filepath.name.upper()
    if 'OT' in name_upper or 'TOTHT' in name_upper or 'HEB' in name_upper:
        return 'OT'
    if 'NT' in name_upper or 'TNTG' in name_upper or 'GRK' in name_upper:
        return 'NT'

    raise ValueError(
        f"Cannot determine testament from path {filepath.name!r}. "
        "Pass testament='OT' or testament='NT' explicitly."
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_stepbible_file(
    filepath: Path,
    testament: str = '',
) -> Iterator[StepBibleRow]:
    """Parse a STEPBible TOTHT or TNTG tab-delimited file.

    Yields one :class:`StepBibleRow` per word that has a parseable Strong's
    number.  Rows where ``Strong`` is empty (untranslated grammatical
    particles) are silently skipped — the caller's importer should count them
    as skipped rather than errors.

    Opening the file with ``encoding='utf-8-sig'`` strips the UTF-8 BOM that
    STEPBible files include at the start.

    The column layout is tolerant of extra columns; only ``Ref``, the
    original-text column (``OGnt/Heb``), ``Translit``, ``Strong``, ``Morph``,
    and ``Gloss`` are required.

    Args:
        filepath: Absolute path to the TOTHT or TNTG ``.txt`` file.
        testament: ``'OT'`` for Old Testament, ``'NT'`` for New Testament.
            When empty the function tries to infer the testament from the
            file name.

    Yields:
        :class:`StepBibleRow` for each word with a valid Strong's ID.

    Raises:
        FileNotFoundError: When *filepath* does not exist.
        ValueError: When the testament cannot be determined and was not supplied.

    Examples::

        rows = list(parse_stepbible_file(Path('TOTHT OT Heb+Str+Gloss.txt'), 'OT'))
        assert rows[0].book == 'Gen'
        assert rows[0].chapter == 1
        assert rows[0].verse == 1
        assert rows[0].strongs_id == 7225   # H7225
        assert rows[0].gloss == 'beginning'
    """
    if not filepath.exists():
        raise FileNotFoundError(f"STEPBible file not found: {filepath}")

    resolved_testament = _detect_testament(filepath, testament)

    with open(filepath, encoding='utf-8-sig', newline='') as fh:
        reader = csv.reader(fh, delimiter='\t')

        # Locate header row to build a column-index map.  Lines beginning with
        # '#' are licence/attribution comments; the first non-comment row that
        # starts with 'Ref' is the column header.
        col_index: dict[str, int] = {}
        for raw_row in reader:
            if not raw_row:
                continue
            first_cell = raw_row[0].strip()
            if first_cell.startswith('#'):
                continue
            if first_cell == 'Ref':
                # Map lowercase stripped column names → positional index
                col_index = {cell.strip().lower(): i for i, cell in enumerate(raw_row)}
                break

        if not col_index:
            raise ValueError(
                f"No header row found in {filepath}. "
                "Expected a row beginning with 'Ref'."
            )

        # Resolve column indices with fallbacks for alternate spellings.
        # The original-text column is called "OGnt/Heb" in TNTG and "Heb" in TOTHT.
        def _col(*candidates: str) -> int:
            for name in candidates:
                if name in col_index:
                    return col_index[name]
            raise KeyError(
                f"None of the expected columns {candidates!r} found. "
                f"Available: {list(col_index)}"
            )

        idx_ref      = _col('ref')
        idx_orig     = _col('ognt/heb', 'heb', 'grk', 'orig')
        idx_translit = _col('translit')
        idx_strong   = _col('strong')
        idx_morph    = _col('morph')
        idx_gloss    = _col('gloss')

        for raw_row in reader:
            if not raw_row:
                continue

            first_cell = raw_row[0].strip()
            # Skip comment lines and any stray header repetitions
            if first_cell.startswith('#') or first_cell == 'Ref':
                continue

            # Guard against short rows (malformed lines near end of file)
            max_idx = max(idx_ref, idx_orig, idx_translit, idx_strong, idx_morph, idx_gloss)
            if len(raw_row) <= max_idx:
                continue

            strong_raw = raw_row[idx_strong].strip()
            strongs_id = _parse_strongs(strong_raw)
            if strongs_id is None:
                # Untranslated grammatical word — skip silently; importer counts it
                continue

            try:
                book, chapter, verse, word_num = _parse_ref(raw_row[idx_ref])
            except ValueError:
                # Malformed ref — skip row
                continue

            gloss_raw = raw_row[idx_gloss].strip()
            gloss: Optional[str] = None if gloss_raw.lower() in _UNTRANSLATED_GLOSSES else gloss_raw

            yield StepBibleRow(
                book=book,
                chapter=chapter,
                verse=verse,
                word_num=word_num,
                orig_text=raw_row[idx_orig].strip(),
                translit=raw_row[idx_translit].strip(),
                strongs_id=strongs_id,
                morph=raw_row[idx_morph].strip(),
                gloss=gloss,
                testament=resolved_testament,
            )
