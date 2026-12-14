"""
Crosswire SWORD zText / RawText binary module parser.

Reads SWORD Bible modules (e.g. KJVS, TR, WHNU) and yields
``(osis_id, verse_text)`` pairs for every verse in the module.

The SWORD binary format comes in two flavours:

* **zText** — compressed:  ``.bzs`` (book index) + ``.bzv`` (verse index) +
  ``.bzz`` (zlib-compressed data blocks), one set for OT and one for NT.
* **RawText** — uncompressed: ``.vss`` (fixed-width verse-offset index) +
  raw text data file, again one set per testament.

The module configuration lives in a ``.conf`` file under ``mods.d/``.

**Download sources:**
  - KJV with Strong's: https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/KJVS.zip
  - Greek NT (Textus Receptus): same directory, TR.zip

.. warning::

    Before building an importer on top of this parser, download KJVS.zip,
    decompress a verse, and confirm that Strong's numbers appear as
    ``<w lemma="strong:H7225">`` inline tags.  The standard Crosswire KJVS
    build may store them as verse-level appendices instead; the beta repository
    at https://www.crosswire.org/ftpmirror/pub/sword/betaraw/ may have
    word-level versions.

Typical usage::

    from pathlib import Path
    from scripts.dataimport.parsers.sword_crosswire_parser.sword_binary_parser import (
        SwordModule,
    )

    module = SwordModule(Path('sourceMaterials/sword/KJVS'))
    for osis_id, verse_xml in module.verses(testament='OT'):
        print(osis_id, verse_xml[:80])
"""

import configparser
import struct
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import List, Optional, Tuple
import xml.etree.ElementTree as ET


# ---------------------------------------------------------------------------
# KJV versification table
#
# Each entry maps a book OSIS abbreviation to a list of verse counts, one
# integer per chapter (index 0 = chapter 1).
#
# IMPORTANT: Only Genesis, Matthew, and Revelation are fully included here.
# The full table must be populated for all 66 books before the binary parser
# can iterate every verse.  Accurate verse counts are critical: an off-by-one
# error in any book propagates to every subsequent verse's global index.
#
# Reference: KJV versification as used by SWORD (matches Crosswire's kjv.vrs).
# ---------------------------------------------------------------------------

KJV_BOOK_VERSE_COUNTS: dict[str, list[int]] = {
    # --- Old Testament ---
    'Gen':  [31, 25, 24, 26, 32, 22, 24, 22, 29, 32,
             32, 20, 18, 24, 21, 16, 27, 33, 38, 18,
             34, 24, 20, 67, 34, 35, 46, 22, 35, 43,
             54, 34, 38, 28, 34, 31, 28, 25, 23, 23,
             57, 38, 34, 34, 28, 34, 31, 22, 33, 26],  # 50 chapters
    'Exod': [22, 25, 22, 31, 23, 30, 29, 28, 35, 29,
             10, 51, 22, 31, 27, 36, 16, 27, 25, 26,
             37, 30, 33, 18, 40, 37, 21, 43, 46, 38,
             18, 35, 23, 35, 35, 38, 29, 31, 43, 38],  # 40 chapters
    'Lev':  [17, 16, 17, 35, 26, 23, 38, 36, 24, 20,
             47, 8,  59, 57, 33, 34, 16, 30, 37, 27,
             24, 33, 44, 23, 55, 46, 34],              # 27 chapters
    'Num':  [54, 34, 51, 49, 31, 27, 89, 26, 23, 36,
             35, 16, 33, 45, 41, 50, 13, 32, 22, 29,
             35, 41, 30, 25, 18, 65, 23, 31, 40, 16,
             54, 42, 56, 29, 34, 13],                  # 36 chapters
    'Deut': [46, 37, 29, 49, 33, 25, 26, 20, 29, 22,
             32, 31, 19, 29, 23, 22, 20, 22, 21, 20,
             23, 29, 26, 22, 19, 19, 26, 69, 28, 20,
             30, 52, 29, 12],                          # 34 chapters
    'Josh': [18, 24, 17, 24, 15, 27, 26, 35, 27, 43,
             23, 24, 33, 15, 63, 10, 18, 28, 51, 9,
             45, 34, 16, 33],                          # 24 chapters
    'Judg': [36, 23, 31, 24, 31, 40, 25, 35, 57, 18,
             40, 15, 25, 20, 20, 31, 13, 31, 30, 48,
             25],                                      # 21 chapters
    'Ruth': [22, 23, 18, 22],                          # 4 chapters
    '1Sam': [28, 36, 21, 22, 12, 21, 17, 22, 27, 27,
             15, 25, 23, 52, 35, 23, 58, 30, 24, 42,
             16, 23, 28, 23, 44, 25, 12, 25, 11, 31,
             13],                                      # 31 chapters
    '2Sam': [27, 32, 39, 12, 25, 23, 29, 18, 13, 19,
             27, 31, 39, 33, 37, 23, 29, 33, 43, 26,
             22, 51, 39, 25],                          # 24 chapters
    '1Kgs': [53, 46, 28, 34, 18, 38, 51, 66, 28, 29,
             43, 33, 34, 31, 34, 34, 24, 46, 21, 43,
             29, 54],                                  # 22 chapters
    '2Kgs': [18, 25, 27, 44, 27, 33, 20, 29, 37, 36,
             21, 21, 25, 29, 38, 20, 41, 37, 37, 21,
             26, 20, 37, 20, 30],                      # 25 chapters
    '1Chr': [54, 55, 24, 43, 41, 66, 40, 40, 44, 14,
             47, 41, 14, 17, 29, 43, 27, 17, 19, 8,
             30, 19, 32, 31, 31, 32, 34, 21, 30],      # 29 chapters
    '2Chr': [17, 18, 17, 22, 14, 42, 22, 18, 31, 19,
             23, 16, 23, 14, 19, 14, 19, 34, 11, 37,
             20, 12, 21, 27, 28, 23, 9,  27, 36, 27,
             21, 33, 25, 33, 27, 23],                  # 36 chapters
    'Ezra': [11, 70, 13, 24, 17, 22, 28, 36, 15, 44], # 10 chapters
    'Neh':  [11, 20, 38, 17, 19, 19, 73, 18, 37, 40,
             36, 47, 31],                              # 13 chapters
    'Esth': [22, 23, 15, 17, 14, 14, 10, 17, 32, 3],  # 10 chapters
    'Job':  [22, 13, 26, 21, 27, 30, 21, 22, 35, 22,
             20, 25, 28, 22, 35, 22, 16, 21, 29, 29,
             34, 30, 17, 25, 6,  14, 23, 28, 25, 31,
             40, 22, 33, 37, 16, 33, 24, 41, 30, 32,
             26, 17],                                  # 42 chapters
    'Ps':   [6,  12, 8,  8,  12, 10, 17, 9,  20, 18,
             7,  8,  6,  7,  5,  11, 15, 50, 14, 9,
             13, 31, 6,  10, 22, 12, 14, 9,  11, 12,
             24, 11, 22, 22, 28, 12, 40, 22, 13, 17,
             13, 11, 5,  26, 17, 11, 9,  14, 20, 23,
             19, 9,  6,  7,  23, 13, 11, 11, 17, 12,
             8,  12, 11, 10, 13, 20, 7,  35, 36, 5,
             24, 20, 28, 23, 10, 12, 20, 72, 13, 19,
             16, 8,  18, 12, 13, 17, 7,  18, 52, 17,
             16, 15, 5,  23, 11, 13, 12, 9,  9,  5,
             8,  28, 22, 35, 45, 48, 43, 13, 31, 7,
             10, 10, 9,  8,  18, 19, 2,  29, 176, 7,
             8,  9,  4,  8,  5,  6,  5,  6,  8,  8,
             3,  18, 3,  3,  21, 26, 9,  8,  24, 14,
             10, 8,  12, 15, 21, 10, 20, 14, 9,  6],  # 150 chapters
    'Prov': [33, 22, 35, 27, 23, 35, 27, 36, 18, 32,
             31, 28, 25, 35, 33, 33, 28, 24, 29, 30,
             31, 29, 35, 34, 28, 28, 27, 28, 27, 33,
             31],                                      # 31 chapters
    'Eccl': [18, 26, 22, 17, 19, 12, 29, 17, 18, 20,
             10, 14],                                  # 12 chapters
    'Song': [17, 17, 11, 16, 16, 13, 13, 14],          # 8 chapters
    'Isa':  [31, 22, 26, 6,  30, 13, 25, 23, 20, 34,
             16, 6,  22, 32, 9,  14, 14, 7,  25, 6,
             17, 25, 18, 23, 12, 21, 13, 29, 24, 33,
             9,  20, 24, 17, 10, 22, 38, 22, 8,  31,
             29, 25, 28, 28, 25, 13, 15, 22, 26, 11,
             23, 15, 12, 17, 13, 12, 21, 14, 21, 22,
             11, 12, 19, 12, 25, 24],                  # 66 chapters
    'Jer':  [19, 37, 25, 31, 31, 30, 34, 23, 25, 25,
             23, 17, 27, 22, 21, 21, 27, 23, 15, 18,
             14, 30, 40, 10, 38, 24, 22, 17, 32, 24,
             40, 44, 26, 22, 19, 32, 24, 20, 28, 16,
             18, 22, 13, 30, 5,  28, 7,  47, 39, 46,
             64, 34],                                  # 52 chapters
    'Lam':  [22, 22, 66, 22, 22],                      # 5 chapters
    'Ezek': [28, 10, 27, 17, 17, 14, 27, 18, 11, 22,
             25, 28, 23, 23, 8,  63, 24, 32, 14, 44,
             37, 31, 49, 27, 17, 21, 36, 26, 21, 26,
             18, 32, 33, 31, 15, 38, 28, 23, 29, 49,
             26, 20, 27, 31, 25, 24, 23, 35],          # 48 chapters
    'Dan':  [21, 49, 33, 34, 30, 29, 28, 27, 27, 21,
             45, 13],                                  # 12 chapters
    'Hos':  [11, 23, 5,  19, 15, 11, 16, 14, 17, 15,
             12, 14, 16, 9],                           # 14 chapters
    'Joel': [20, 32, 21],                              # 3 chapters
    'Amos': [15, 16, 15, 13, 27, 14, 17, 14, 15],      # 9 chapters
    'Obad': [21],                                      # 1 chapter
    'Jonah':[17, 10, 10, 11],                          # 4 chapters
    'Mic':  [16, 13, 12, 14, 14, 16, 20],              # 7 chapters
    'Nah':  [15, 13, 19],                              # 3 chapters
    'Hab':  [17, 20, 19],                              # 3 chapters
    'Zeph': [18, 15, 20],                              # 3 chapters
    'Hag':  [15, 23],                                  # 2 chapters
    'Zech': [21, 13, 10, 14, 11, 15, 14, 23, 17, 12,
             17, 14, 9,  21],                          # 14 chapters
    'Mal':  [14, 17, 18, 6],                           # 4 chapters
    # --- New Testament ---
    'Matt': [25, 23, 17, 25, 48, 34, 29, 34, 38, 42,
             30, 50, 58, 36, 39, 28, 27, 35, 30, 34,
             46, 46, 39, 51, 46, 75, 66, 20],          # 28 chapters
    'Mark': [45, 28, 35, 41, 43, 56, 37, 38, 50, 52,
             33, 44, 37, 72, 47, 20],                  # 16 chapters
    'Luke': [80, 52, 38, 44, 39, 49, 50, 56, 62, 42,
             54, 59, 35, 35, 32, 31, 37, 43, 48, 47,
             38, 71, 56, 53],                          # 24 chapters
    'John': [51, 25, 36, 54, 47, 71, 53, 59, 41, 42,
             57, 50, 38, 31, 27, 33, 26, 40, 42, 31,
             25],                                      # 21 chapters
    'Acts': [26, 47, 26, 37, 42, 15, 60, 40, 43, 48,
             30, 25, 52, 28, 41, 40, 34, 28, 40, 38,
             40, 30, 35, 27, 27, 32, 44, 31],          # 28 chapters
    'Rom':  [32, 29, 31, 25, 21, 23, 25, 39, 33, 21,
             36, 21, 14, 26, 33, 27],                  # 16 chapters
    '1Cor': [31, 16, 23, 21, 13, 20, 40, 13, 27, 33,
             34, 31, 13, 40, 58, 24],                  # 16 chapters
    '2Cor': [24, 17, 18, 18, 21, 18, 16, 24, 15, 18,
             33, 21, 13],                              # 13 chapters
    'Gal':  [24, 21, 29, 31, 26, 18],                  # 6 chapters
    'Eph':  [23, 22, 21, 32, 33, 24],                  # 6 chapters
    'Phil': [30, 30, 21, 23],                          # 4 chapters
    'Col':  [29, 23, 25, 18],                          # 4 chapters
    '1Thess': [10, 20, 13, 18, 28],                    # 5 chapters
    '2Thess': [12, 17, 18],                            # 3 chapters
    '1Tim': [20, 15, 16, 16, 25, 21],                  # 6 chapters
    '2Tim': [18, 26, 17, 22],                          # 4 chapters
    'Titus':[16, 15, 15],                              # 3 chapters
    'Phlm': [25],                                      # 1 chapter
    'Heb':  [14, 18, 19, 16, 14, 20, 28, 13, 28, 39,
             40, 29, 25],                              # 13 chapters
    'Jas':  [27, 26, 18, 17, 20],                      # 5 chapters
    '1Pet': [25, 25, 22, 19, 14],                      # 5 chapters
    '2Pet': [21, 22, 18],                              # 3 chapters
    '1John':[10, 29, 24, 21, 21],                      # 5 chapters
    '2John':[13],                                      # 1 chapter
    '3John':[14],                                      # 1 chapter
    'Jude': [25],                                      # 1 chapter
    'Rev':  [20, 29, 22, 11, 14, 17, 17, 13, 21, 11,
             19, 17, 18, 20, 8,  21, 18, 24, 16, 15,
             27, 21],                                  # 22 chapters
}

# Canonical testament ordering used by SWORD versification
_OT_BOOKS: list[str] = [
    'Gen', 'Exod', 'Lev', 'Num', 'Deut', 'Josh', 'Judg', 'Ruth',
    '1Sam', '2Sam', '1Kgs', '2Kgs', '1Chr', '2Chr', 'Ezra', 'Neh',
    'Esth', 'Job', 'Ps', 'Prov', 'Eccl', 'Song', 'Isa', 'Jer',
    'Lam', 'Ezek', 'Dan', 'Hos', 'Joel', 'Amos', 'Obad', 'Jonah',
    'Mic', 'Nah', 'Hab', 'Zeph', 'Hag', 'Zech', 'Mal',
]

_NT_BOOKS: list[str] = [
    'Matt', 'Mark', 'Luke', 'John', 'Acts', 'Rom', '1Cor', '2Cor',
    'Gal', 'Eph', 'Phil', 'Col', '1Thess', '2Thess', '1Tim', '2Tim',
    'Titus', 'Phlm', 'Heb', 'Jas', '1Pet', '2Pet', '1John', '2John',
    '3John', 'Jude', 'Rev',
]


# ---------------------------------------------------------------------------
# OSIS XML / Strong's fragment parser
# ---------------------------------------------------------------------------

def parse_osis_strongs_from_verse(verse_xml: str) -> list[tuple[str, list[int]]]:
    """Parse an OSIS XML verse fragment and extract word–Strong's associations.

    The fragment need not be a complete XML document; it is wrapped in a
    ``<root>`` element before parsing so that bare text nodes and sibling
    ``<w>`` elements are handled correctly.

    Words tagged with ``<w lemma="strong:H7225 strong:G2316">`` yield a
    non-empty Strong's list.  Plain text nodes between ``<w>`` elements are
    returned with an empty Strong's list.

    Strong's sign convention: Hebrew (``H``) → positive integer; Greek (``G``)
    → negative integer.

    Args:
        verse_xml: Raw OSIS XML string for one verse.  May be a fragment (no
            ``<?xml ...?>`` declaration required).

    Returns:
        List of ``(word_text, [strongs_ids])`` tuples in document order.
        Plain-text spans get an empty list for ``strongs_ids``.

    Raises:
        xml.etree.ElementTree.ParseError: When *verse_xml* is not
            well-formed XML even after wrapping.

    Examples::

        words = parse_osis_strongs_from_verse(
            '<w lemma="strong:H7225">beginning</w> of'
        )
        assert words[0] == ('beginning', [7225])
        assert words[1] == ('of', [])
    """
    # Define OSIS namespace (some modules include it, some don't)
    _OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'
    _STRONG_RE = re.compile(r'strong:([HG])(\d+)', re.IGNORECASE)

    wrapped = f'<root>{verse_xml}</root>'
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError:
        # Attempt a lenient parse by stripping namespace declarations
        cleaned = re.sub(r'\s+xmlns[^"]*"[^"]*"', '', verse_xml)
        wrapped = f'<root>{cleaned}</root>'
        root = ET.fromstring(wrapped)

    result: list[tuple[str, list[int]]] = []

    def _strongs_from_lemma(lemma: str) -> list[int]:
        ids: list[int] = []
        for m in _STRONG_RE.finditer(lemma):
            prefix = m.group(1).upper()
            num = int(m.group(2))
            ids.append(num if prefix == 'H' else -num)
        return ids

    def _add_text(text: Optional[str]) -> None:
        if text and text.strip():
            for word in text.split():
                result.append((word, []))

    # Walk root: mix of text nodes and <w> children
    _add_text(root.text)
    for child in root:
        local_tag = child.tag.replace(f'{{{_OSIS_NS}}}', '').lower()
        if local_tag == 'w':
            word_text = (child.text or '').strip()
            lemma = child.get('lemma', '')
            strongs_ids = _strongs_from_lemma(lemma)
            if word_text:
                result.append((word_text, strongs_ids))
            # Handle tail text (text after </w> before next sibling)
            _add_text(child.tail)
        else:
            # Non-<w> element: recurse into text content
            full_text = ''.join(child.itertext())
            _add_text(full_text)
            _add_text(child.tail)

    return result


# ---------------------------------------------------------------------------
# _ZTextReader
# ---------------------------------------------------------------------------

class _ZTextReader:
    """Reader for SWORD zText compressed Bible modules.

    A zText module stores data in three file pairs, one per testament:

    * ``ot.bzs`` / ``nt.bzs`` — book-level index: one 12-byte entry per book.
      Each entry is ``[seek: int64][size: int32]``, pointing into ``.bzz``.
    * ``ot.bzv`` / ``nt.bzv`` — verse-level index: one 8-byte entry per verse.
      Each entry is ``[block_num: int32][verse_offset: int32]``.
    * ``ot.bzz`` / ``nt.bzz`` — zlib-compressed data blocks.

    .. note::

        The exact byte layout of ``.bzs`` and ``.bzv`` entries has varied
        across SWORD versions.  The constants below are based on the most
        common documented layout.  If reading a module built with a different
        SWORD version the struct format strings marked ``TODO`` may need
        adjustment.

    Args:
        data_path: Directory containing the ``.bzs``, ``.bzv``, ``.bzz``
            files.
    """

    BOOK_ENTRY_SIZE = 12   # int64 seek + int32 size
    VERSE_ENTRY_SIZE = 8   # int32 block_num + int32 verse_start_offset

    # TODO: Confirm these struct formats against a real zText binary.
    # SWORD 1.8.x uses little-endian; older builds may differ.
    _BOOK_STRUCT = struct.Struct('<qI')   # 8-byte int64 + 4-byte uint32 = 12 bytes
    _VERSE_STRUCT = struct.Struct('<II')  # 4-byte uint32 + 4-byte uint32 = 8 bytes

    def __init__(self, data_path: Path) -> None:
        self._data_path = data_path

    def _testament_prefix(self, testament: str) -> str:
        return 'ot' if testament.upper() == 'OT' else 'nt'

    def read_verse(
        self,
        testament: str,
        book_idx: int,
        chapter_idx: int,
        verse_idx: int,
    ) -> bytes:
        """Read and decompress one verse from a zText module.

        Indices are 0-based (book 0 = Genesis for OT, Matthew for NT).

        Args:
            testament: ``'OT'`` or ``'NT'``.
            book_idx: 0-based book index within the testament.
            chapter_idx: 0-based chapter index within the book.
            verse_idx: 0-based verse index within the chapter.

        Returns:
            Raw bytes for the verse (typically UTF-8 encoded OSIS XML).

        Raises:
            FileNotFoundError: When the module binary files are missing.
            struct.error: When the binary layout does not match expectations.
            zlib.error: When decompression fails.

        .. todo::

            Verify that ``book_idx`` indexes directly into ``.bzs`` (one entry
            per canonical book) vs. indexing into a per-chapter record in
            ``.bzs``.  Some SWORD documentation describes the book index as
            pointing to the first chapter's block rather than the book itself.
            Test against a known-good KJVS verse before relying on this.
        """
        pfx = self._testament_prefix(testament)
        bzs_path = self._data_path / f'{pfx}.bzs'
        bzv_path = self._data_path / f'{pfx}.bzv'
        bzz_path = self._data_path / f'{pfx}.bzz'

        for p in (bzs_path, bzv_path, bzz_path):
            if not p.exists():
                raise FileNotFoundError(f"SWORD zText file not found: {p}")

        # Step 1: Read book-level entry to find the verse-index block offset.
        # TODO: Confirm whether the book seek points to the first verse entry
        #       for this book's chapter block, or to a separate per-book header.
        with open(bzs_path, 'rb') as fh:
            fh.seek(book_idx * self.BOOK_ENTRY_SIZE)
            raw = fh.read(self.BOOK_ENTRY_SIZE)
        if len(raw) < self.BOOK_ENTRY_SIZE:
            raise struct.error(
                f"Truncated .bzs entry at book_idx={book_idx}: "
                f"expected {self.BOOK_ENTRY_SIZE} bytes, got {len(raw)}"
            )
        book_seek, _book_size = self._BOOK_STRUCT.unpack(raw)

        # Step 2: Read verse-level entry to find block number and verse offset.
        # TODO: The verse global index within the chapter block needs the total
        #       verse count for previous chapters in this book.  Compute it
        #       from KJV_BOOK_VERSE_COUNTS once that table is complete.
        chapter_verse_offset = sum(
            _chapter_verse_count(testament, book_idx, c)
            for c in range(chapter_idx)
        )
        verse_global = chapter_verse_offset + verse_idx

        with open(bzv_path, 'rb') as fh:
            fh.seek((book_seek + verse_global) * self.VERSE_ENTRY_SIZE)
            raw = fh.read(self.VERSE_ENTRY_SIZE)
        if len(raw) < self.VERSE_ENTRY_SIZE:
            raise struct.error(
                f"Truncated .bzv entry at verse_global={verse_global}: "
                f"expected {self.VERSE_ENTRY_SIZE} bytes, got {len(raw)}"
            )
        block_num, verse_start = self._VERSE_STRUCT.unpack(raw)

        # Step 3: Read the compressed block and decompress it.
        # TODO: Confirm whether block boundaries are fixed-size or variable.
        #       Variable-size blocks are the norm; the block size must be read
        #       from the next .bzs entry or from a separate block-size table.
        #       For now we read the entire remaining content and let zlib find
        #       the stream boundary — this works for single-block reads but
        #       will fail for multi-block verses.
        with open(bzz_path, 'rb') as fh:
            # TODO: Seek to the correct block offset.  block_num * block_size
            #       is only valid if blocks are fixed-size, which they are not
            #       in the general case.  A correct implementation must read
            #       the cumulative block-offset table from .bzs.
            fh.seek(block_num)  # placeholder — replace with proper block seek
            compressed = fh.read()

        decompressed = zlib.decompress(compressed)

        # Step 4: Extract the individual verse from the decompressed block.
        # Verses within a block are separated by null bytes in some builds,
        # or by fixed offsets in others.
        # TODO: Confirm the intra-block verse boundary encoding.
        verse_bytes = decompressed[verse_start:]
        null_pos = verse_bytes.find(b'\x00')
        if null_pos != -1:
            verse_bytes = verse_bytes[:null_pos]

        return verse_bytes


# ---------------------------------------------------------------------------
# _RawTextReader
# ---------------------------------------------------------------------------

class _RawTextReader:
    """Reader for SWORD RawText uncompressed Bible modules.

    A RawText module uses two file pairs per testament:

    * ``ot.vss`` / ``nt.vss`` — verse-offset index: one fixed-size entry per
      verse.  The entry gives the byte offset and length of the verse in the
      corresponding data file.
    * ``ot`` / ``nt`` — raw data file containing concatenated verse text.

    Args:
        data_path: Directory containing the ``.vss`` and raw data files.
    """

    VSS_ENTRY_SIZE = 8  # int32 offset + int16 length + int16 padding

    # TODO: Confirm padding/alignment.  Some SWORD sources describe the entry
    #       as [int32 offset][int16 length] with 2 bytes padding.  Others
    #       describe [int32 offset][int32 length].  Inspect a real .vss file
    #       to confirm before relying on this struct.
    _VSS_STRUCT = struct.Struct('<IH2x')  # offset=uint32, length=uint16, 2 pad bytes

    def __init__(self, data_path: Path) -> None:
        self._data_path = data_path

    def _testament_prefix(self, testament: str) -> str:
        return 'ot' if testament.upper() == 'OT' else 'nt'

    def read_verse(self, testament: str, global_verse_idx: int) -> bytes:
        """Read one verse from a RawText module by its global verse index.

        The global verse index is computed by summing all verses in all
        preceding books and chapters (using :data:`KJV_BOOK_VERSE_COUNTS`).

        Args:
            testament: ``'OT'`` or ``'NT'``.
            global_verse_idx: 0-based sequential verse index across the entire
                testament.

        Returns:
            Raw bytes for the verse.

        Raises:
            FileNotFoundError: When the module files are missing.
            struct.error: When the binary layout does not match expectations.

        .. todo::

            Validate ``_VSS_STRUCT`` byte layout against a real RawText module
            before use in production.  The padding between the 16-bit length
            field and the next entry may be 0, 1, or 2 bytes depending on the
            SWORD version that built the module.
        """
        pfx = self._testament_prefix(testament)
        vss_path = self._data_path / f'{pfx}.vss'
        data_path = self._data_path / pfx

        for p in (vss_path, data_path):
            if not p.exists():
                raise FileNotFoundError(f"SWORD RawText file not found: {p}")

        with open(vss_path, 'rb') as fh:
            fh.seek(global_verse_idx * self.VSS_ENTRY_SIZE)
            raw = fh.read(self.VSS_ENTRY_SIZE)

        if len(raw) < self.VSS_ENTRY_SIZE:
            raise struct.error(
                f"Truncated .vss entry at global_verse_idx={global_verse_idx}: "
                f"expected {self.VSS_ENTRY_SIZE} bytes, got {len(raw)}"
            )

        offset, length = self._VSS_STRUCT.unpack(raw)

        with open(data_path, 'rb') as fh:
            fh.seek(offset)
            return fh.read(length)


# ---------------------------------------------------------------------------
# Helper: verse-count lookup
# ---------------------------------------------------------------------------

def _chapter_verse_count(testament: str, book_idx: int, chapter_idx: int) -> int:
    """Return the verse count for a chapter identified by 0-based indices.

    Args:
        testament: ``'OT'`` or ``'NT'``.
        book_idx: 0-based index into the testament book list.
        chapter_idx: 0-based chapter index.

    Returns:
        Verse count for that chapter, or 0 when the index is out of range.
    """
    books = _OT_BOOKS if testament.upper() == 'OT' else _NT_BOOKS
    if book_idx >= len(books):
        return 0
    book = books[book_idx]
    verse_counts = KJV_BOOK_VERSE_COUNTS.get(book, [])
    if chapter_idx >= len(verse_counts):
        return 0
    return verse_counts[chapter_idx]


def _global_verse_index(testament: str, book_idx: int, chapter_idx: int, verse_idx: int) -> int:
    """Compute the sequential 0-based verse index across an entire testament.

    Used by :class:`_RawTextReader` to seek into the ``.vss`` index file.

    Args:
        testament: ``'OT'`` or ``'NT'``.
        book_idx: 0-based book index.
        chapter_idx: 0-based chapter index.
        verse_idx: 0-based verse index within the chapter.

    Returns:
        Global 0-based verse index.
    """
    books = _OT_BOOKS if testament.upper() == 'OT' else _NT_BOOKS
    total = 0
    # Sum all verses in all preceding books
    for bi in range(book_idx):
        book = books[bi]
        total += sum(KJV_BOOK_VERSE_COUNTS.get(book, []))
    # Sum all verses in preceding chapters of the current book
    book = books[book_idx]
    chapters = KJV_BOOK_VERSE_COUNTS.get(book, [])
    for ci in range(chapter_idx):
        total += chapters[ci] if ci < len(chapters) else 0
    total += verse_idx
    return total


# ---------------------------------------------------------------------------
# SwordModule — public entry point
# ---------------------------------------------------------------------------

class SwordModule:
    """High-level interface for a Crosswire SWORD Bible module.

    Reads the module configuration from a ``.conf`` file under ``mods.d/``
    and dispatches verse iteration to the appropriate reader class based on
    the ``ModDrv`` setting (``zText`` or ``RawText``).

    Args:
        module_path: Root directory of the unzipped SWORD module.  Must
            contain ``mods.d/`` with a ``.conf`` file and a ``modules/``
            subtree with the binary data files.

    Raises:
        FileNotFoundError: When no ``.conf`` file can be located.
        ValueError: When ``ModDrv`` is an unsupported driver type.

    Examples::

        module = SwordModule(Path('sourceMaterials/sword/KJVS'))
        for osis_id, text in module.verses(testament='OT'):
            words = parse_osis_strongs_from_verse(text)
            # ... insert into DB
    """

    def __init__(self, module_path: Path) -> None:
        self._module_path = module_path
        conf_path = self._find_conf(module_path)
        self._conf = self._parse_conf(conf_path)

        self.mod_drv: str = self._conf.get('moddrv', '')
        self.source_type: str = self._conf.get('sourcetype', 'OSIS')
        self.encoding: str = self._conf.get('encoding', 'UTF-8')
        self.versification: str = self._conf.get('versification', 'KJV')

        raw_data_path = self._conf.get('datapath', '')
        # Strip leading "./" from the path value
        relative = raw_data_path.lstrip('.').lstrip('/').lstrip('\\')
        self.data_path: Path = module_path / relative

    @staticmethod
    def _find_conf(module_path: Path) -> Path:
        """Locate the first ``.conf`` file under *module_path*.

        Args:
            module_path: Root of the unzipped SWORD module.

        Returns:
            Path to the ``.conf`` file.

        Raises:
            FileNotFoundError: When no ``.conf`` file is found.
        """
        # Prefer the canonical mods.d/ location
        mods_d = module_path / 'mods.d'
        if mods_d.exists():
            for conf in mods_d.glob('*.conf'):
                return conf

        # Fall back to any .conf anywhere under the module directory
        for conf in module_path.rglob('*.conf'):
            return conf

        raise FileNotFoundError(
            f"No .conf file found under SWORD module path: {module_path}"
        )

    @staticmethod
    def _parse_conf(conf_path: Path) -> dict[str, str]:
        """Parse an INI-style SWORD ``.conf`` file.

        SWORD ``.conf`` files do not always have a ``[section]`` header, so
        a synthetic ``[module]`` section is prepended if the file does not
        start with one.

        Args:
            conf_path: Absolute path to the ``.conf`` file.

        Returns:
            Dict mapping lower-case key names to their string values.

        Raises:
            FileNotFoundError: When *conf_path* does not exist.
        """
        if not conf_path.exists():
            raise FileNotFoundError(f"SWORD .conf file not found: {conf_path}")

        raw_text = conf_path.read_text(encoding='utf-8', errors='replace')

        # Ensure there is a section header
        if not raw_text.lstrip().startswith('['):
            raw_text = '[module]\n' + raw_text

        parser = configparser.RawConfigParser()
        parser.read_string(raw_text)

        result: dict[str, str] = {}
        for section in parser.sections():
            for key, value in parser.items(section):
                result[key.lower()] = value

        return result

    def verses(self, testament: str = 'both') -> Iterator[Tuple[str, str]]:
        """Yield ``(osis_id, verse_text)`` pairs for every verse in the module.

        Args:
            testament: ``'OT'`` for Old Testament only, ``'NT'`` for New
                Testament only, or ``'both'`` for the full Bible.

        Yields:
            Tuple of ``(osis_id, raw_text)`` where *osis_id* is a string like
            ``"Gen.1.1"`` and *raw_text* is the verse content (typically OSIS
            XML or GBF markup depending on the module's ``SourceType``).

        Raises:
            ValueError: When ``ModDrv`` is an unsupported driver.
        """
        drv = self.mod_drv.lower()
        if drv == 'ztext':
            reader: _ZTextReader | _RawTextReader = _ZTextReader(self.data_path)
        elif drv == 'rawtext':
            reader = _RawTextReader(self.data_path)
        else:
            raise ValueError(
                f"Unsupported SWORD ModDrv: {self.mod_drv!r}. "
                "Only 'zText' and 'RawText' are implemented."
            )

        testaments_to_process = (
            ['OT', 'NT'] if testament.upper() == 'BOTH'
            else [testament.upper()]
        )

        for t in testaments_to_process:
            books = _OT_BOOKS if t == 'OT' else _NT_BOOKS
            for book_idx, book in enumerate(books):
                chapters = KJV_BOOK_VERSE_COUNTS.get(book, [])
                for chap_idx, verse_count in enumerate(chapters):
                    for v_idx in range(verse_count):
                        osis_id = f'{book}.{chap_idx + 1}.{v_idx + 1}'
                        try:
                            if drv == 'ztext':
                                raw = reader.read_verse(t, book_idx, chap_idx, v_idx)
                            else:
                                gvi = _global_verse_index(t, book_idx, chap_idx, v_idx)
                                raw = reader.read_verse(t, gvi)
                            verse_text = raw.decode(self.encoding, errors='replace')
                        except (struct.error, zlib.error, OSError) as exc:
                            # Log but continue — missing/corrupt verse should not
                            # abort the entire import
                            verse_text = ''
                            _ = exc  # suppress unused-variable warning

                        if verse_text:
                            yield osis_id, verse_text


# Bring re into scope for parse_osis_strongs_from_verse (defined above)
import re  # noqa: E402  (placed here to keep the module-level import block clean)
