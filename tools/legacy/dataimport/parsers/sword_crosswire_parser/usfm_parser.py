"""
eBible.org USFM file parser for Strong's-tagged KJV text.

Parses USFM (Unified Standard Format Markers) files distributed by eBible.org
at https://ebible.org/Scriptures/eng-kjv_usfm.zip.

Each file covers one biblical book and uses ``\\w word|strong="H####"\\w*``
markup to associate KJV English words with their Strong's concordance numbers.
Function words that have no Strong's equivalent (``In``, ``the``, ``and``) are
plain text between ``\\w`` markers and are not yielded by this parser.

Source license: Public domain — no attribution required.

Typical usage::

    from pathlib import Path
    from scripts.dataimport.parsers.sword_crosswire_parser.usfm_parser import (
        parse_usfm_directory,
        UsfmWordEntry,
    )

    for entry in parse_usfm_directory(Path('sourceMaterials/ebible_kjv_usfm')):
        print(entry.book, entry.chapter, entry.verse,
              entry.word_position, entry.word_text, entry.strongs_id)
"""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple, Optional


# ---------------------------------------------------------------------------
# Named tuple
# ---------------------------------------------------------------------------

class UsfmWordEntry(NamedTuple):
    """One Strong's-tagged word occurrence parsed from a USFM file.

    Attributes:
        book: OSIS book abbreviation (e.g. ``"Gen"``, ``"Matt"``).
        chapter: Chapter number (1-based).
        verse: Verse number (1-based).
        word_position: 1-based position of this ``\\w`` token within the verse.
            Only ``\\w``-tagged words are counted; plain-text function words
            between markers are not counted.
        word_text: KJV English word text as it appears before the ``|`` in the
            ``\\w`` marker.
        strongs_id: Positive integer for Hebrew (``H``), negative for Greek
            (``G``).
    """

    book: str
    chapter: int
    verse: int
    word_position: int
    word_text: str
    strongs_id: int


# ---------------------------------------------------------------------------
# Compiled regular expressions
# ---------------------------------------------------------------------------

# Matches \w word|strong="H7225"\w* or \w word|strong="G2316"\w*
# Group 1: word text (between \w and |strong=)
# Group 2: testament prefix letter (H or G)
# Group 3: numeric Strong's ID
WORD_RE = re.compile(
    r'\\w\s+([^|\\]+)\|strong="([HG])(\d+)"\\w\*',
    re.UNICODE,
)

# Matches \c N — chapter marker
CHAP_RE = re.compile(r'\\c\s+(\d+)')

# Matches \v N — verse marker
VERSE_RE = re.compile(r'\\v\s+(\d+)')

# Matches \id XXX — book identification (first marker in file)
ID_RE = re.compile(r'\\id\s+([A-Z0-9]{3})')


# ---------------------------------------------------------------------------
# Book code map: USFM 3-letter codes → OSIS abbreviations (all 66 canon books)
# ---------------------------------------------------------------------------

USFM_BOOK_MAP: dict[str, str] = {
    # Old Testament
    'GEN': 'Gen',
    'EXO': 'Exod',
    'LEV': 'Lev',
    'NUM': 'Num',
    'DEU': 'Deut',
    'JOS': 'Josh',
    'JDG': 'Judg',
    'RUT': 'Ruth',
    '1SA': '1Sam',
    '2SA': '2Sam',
    '1KI': '1Kgs',
    '2KI': '2Kgs',
    '1CH': '1Chr',
    '2CH': '2Chr',
    'EZR': 'Ezra',
    'NEH': 'Neh',
    'EST': 'Esth',
    'JOB': 'Job',
    'PSA': 'Ps',
    'PRO': 'Prov',
    'ECC': 'Eccl',
    'SNG': 'Song',
    'ISA': 'Isa',
    'JER': 'Jer',
    'LAM': 'Lam',
    'EZK': 'Ezek',
    'DAN': 'Dan',
    'HOS': 'Hos',
    'JOL': 'Joel',
    'AMO': 'Amos',
    'OBA': 'Obad',
    'JON': 'Jonah',
    'MIC': 'Mic',
    'NAM': 'Nah',
    'HAB': 'Hab',
    'ZEP': 'Zeph',
    'HAG': 'Hag',
    'ZEC': 'Zech',
    'MAL': 'Mal',
    # New Testament
    'MAT': 'Matt',
    'MRK': 'Mark',
    'LUK': 'Luke',
    'JHN': 'John',
    'ACT': 'Acts',
    'ROM': 'Rom',
    '1CO': '1Cor',
    '2CO': '2Cor',
    'GAL': 'Gal',
    'EPH': 'Eph',
    'PHP': 'Phil',
    'COL': 'Col',
    '1TH': '1Thess',
    '2TH': '2Thess',
    '1TI': '1Tim',
    '2TI': '2Tim',
    'TIT': 'Titus',
    'PHM': 'Phlm',
    'HEB': 'Heb',
    'JAS': 'Jas',
    '1PE': '1Pet',
    '2PE': '2Pet',
    '1JN': '1John',
    '2JN': '2John',
    '3JN': '3John',
    'JUD': 'Jude',
    'REV': 'Rev',
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _book_from_id_line(usfm_code: str) -> Optional[str]:
    """Map a USFM 3-letter book code to an OSIS abbreviation.

    Args:
        usfm_code: Three-letter USFM code from the ``\\id`` marker, e.g.
            ``"GEN"``, ``"MAT"``.  Case-insensitive.

    Returns:
        OSIS abbreviation string, or ``None`` when the code is unrecognised.
    """
    return USFM_BOOK_MAP.get(usfm_code.upper())


def _strongs_id(prefix: str, digits: str) -> int:
    """Convert a prefix + digit string to a signed Strong's integer.

    Args:
        prefix: ``'H'`` for Hebrew or ``'G'`` for Greek.
        digits: The numeric portion as a string, e.g. ``"7225"``.

    Returns:
        Positive integer for Hebrew, negative for Greek.
    """
    num = int(digits)
    return num if prefix.upper() == 'H' else -num


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_usfm_file(filepath: Path) -> Iterator[UsfmWordEntry]:
    """Parse a single USFM file and yield tagged word entries.

    The function identifies the book from the ``\\id`` marker, then scans each
    line for ``\\c``, ``\\v``, and ``\\w`` markers in order.  Only words
    wrapped in ``\\w ... |strong="..."\\w*`` markers are yielded; untagged
    function words between markers are ignored.

    ``word_position`` resets to 1 at the start of each new verse.

    Args:
        filepath: Absolute path to a ``.usfm`` or ``.txt`` USFM source file.

    Yields:
        :class:`UsfmWordEntry` for each Strong's-tagged word.

    Raises:
        FileNotFoundError: When *filepath* does not exist.
        ValueError: When no ``\\id`` marker is found or the book code is
            unrecognised.

    Examples::

        entries = list(parse_usfm_file(Path('01GEN.usfm')))
        assert entries[0].book == 'Gen'
        assert entries[0].chapter == 1
        assert entries[0].verse == 1
        assert entries[0].word_text == 'beginning'
        assert entries[0].strongs_id == 7225
    """
    if not filepath.exists():
        raise FileNotFoundError(f"USFM file not found: {filepath}")

    book: Optional[str] = None
    chapter: int = 0
    verse: int = 0
    word_position: int = 0

    with open(filepath, encoding='utf-8-sig') as fh:
        for line in fh:
            # --- Book identification ---
            if book is None:
                id_match = ID_RE.search(line)
                if id_match:
                    usfm_code = id_match.group(1)
                    book = _book_from_id_line(usfm_code)
                    if book is None:
                        raise ValueError(
                            f"Unrecognised USFM book code {usfm_code!r} "
                            f"in file {filepath}"
                        )
                continue  # header lines before \id don't contain verse data

            # --- Chapter marker ---
            chap_match = CHAP_RE.search(line)
            if chap_match:
                chapter = int(chap_match.group(1))
                verse = 0
                word_position = 0
                continue

            # --- Verse marker ---
            verse_match = VERSE_RE.search(line)
            if verse_match:
                verse = int(verse_match.group(1))
                word_position = 0
                # A verse marker and word tokens can appear on the same line,
                # so fall through to the word scan below.

            # --- Word tokens ---
            for word_match in WORD_RE.finditer(line):
                word_position += 1
                word_text = word_match.group(1).strip()
                prefix = word_match.group(2)
                digits = word_match.group(3)

                yield UsfmWordEntry(
                    book=book,
                    chapter=chapter,
                    verse=verse,
                    word_position=word_position,
                    word_text=word_text,
                    strongs_id=_strongs_id(prefix, digits),
                )


def parse_usfm_directory(directory: Path) -> Iterator[UsfmWordEntry]:
    """Parse all USFM files in *directory* and yield tagged word entries.

    Files are processed in sorted order (which matches the typical
    ``01GEN.usfm``, ``02EXO.usfm``, ... ``66REV.usfm`` naming convention from
    eBible.org).

    Args:
        directory: Directory containing ``.usfm`` and/or ``.txt`` USFM files.

    Yields:
        :class:`UsfmWordEntry` for each Strong's-tagged word across all files.

    Raises:
        FileNotFoundError: When *directory* does not exist.
        ValueError: When a file contains an unrecognised book code.

    Examples::

        total = sum(1 for _ in parse_usfm_directory(Path('sourceMaterials/ebible_kjv_usfm')))
        print(f"Total tagged words: {total}")  # ~176 000 for the full KJV
    """
    if not directory.exists():
        raise FileNotFoundError(f"USFM directory not found: {directory}")

    usfm_files = sorted(
        list(directory.glob('*.usfm')) + list(directory.glob('*.txt'))
    )

    for filepath in usfm_files:
        yield from parse_usfm_file(filepath)
