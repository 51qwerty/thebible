"""
e-Sword SQLite Bible and dictionary parser.

Reads e-Sword ``.bblx`` (Bible), ``.bbli`` (interlinear Bible), and ``.dcti``
(dictionary) SQLite databases and yields structured records with Strong's
concordance IDs.

e-Sword databases are standard SQLite 3 files, readable with Python's built-in
``sqlite3`` module.  Strong's tagging in interlinear (``.bbli``) files uses
inline markup in the ``Scripture`` column:

  GBF-style (most common)::

      <WH7225>beginning</WH7225> <WH1254>created</WH1254>

  ThML-style variant (rarer)::

      <WT>H7225</WT>beginning

Download sources: https://www.e-sword.net/downloads.html
File extensions: ``.bblx`` (Bible text), ``.bbli`` (interlinear), ``.dcti`` (dictionary)

License: Downloaded modules vary.  King James Version text is public domain.
Strong's numbers are public domain.  Always check individual module licensing.

Typical usage::

    from pathlib import Path
    from scripts.dataimport.parsers.sword_crosswire_parser.esword_parser import (
        ESwordBible,
        ESwordDictionary,
    )

    bible = ESwordBible(Path('KJV+.bblx'))
    if bible.has_strongs:
        for esword_verse in bible.verses():
            for word in esword_verse.words:
                print(esword_verse.book_num, esword_verse.chapter,
                      esword_verse.verse, word.text, word.strongs_id)

    dictionary = ESwordDictionary(Path('StrongsGreek.dcti'))
    for topic, definition in dictionary.entries():
        print(topic, definition[:80])
"""

import re
import sqlite3
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional


# ---------------------------------------------------------------------------
# Named tuples
# ---------------------------------------------------------------------------

class ESwordWord(NamedTuple):
    """One word parsed from an e-Sword Scripture column.

    Attributes:
        text: English word text (stripped of all markup).
        strongs_id: Signed integer Strong's ID, or ``None`` for untagged words.
            Positive = Hebrew (H-prefix), negative = Greek (G-prefix).
        position: 1-based word position within the verse.
    """

    text: str
    strongs_id: Optional[int]
    position: int


class ESwordVerse(NamedTuple):
    """One verse from an e-Sword Bible database.

    Attributes:
        book_num: e-Sword book number (1–66, where 1=Genesis, 40=Matthew).
        chapter: Chapter number (1-based).
        verse: Verse number (1-based).
        words: Ordered list of :class:`ESwordWord` objects for all word tokens
            found in the verse, both tagged and untagged.
    """

    book_num: int
    chapter: int
    verse: int
    words: List[ESwordWord]


# ---------------------------------------------------------------------------
# e-Sword book number → OSIS abbreviation map
# ---------------------------------------------------------------------------

ESWORD_BOOK_MAP: Dict[int, str] = {
    # Old Testament (1–39)
    1:  'Gen',
    2:  'Exod',
    3:  'Lev',
    4:  'Num',
    5:  'Deut',
    6:  'Josh',
    7:  'Judg',
    8:  'Ruth',
    9:  '1Sam',
    10: '2Sam',
    11: '1Kgs',
    12: '2Kgs',
    13: '1Chr',
    14: '2Chr',
    15: 'Ezra',
    16: 'Neh',
    17: 'Esth',
    18: 'Job',
    19: 'Ps',
    20: 'Prov',
    21: 'Eccl',
    22: 'Song',
    23: 'Isa',
    24: 'Jer',
    25: 'Lam',
    26: 'Ezek',
    27: 'Dan',
    28: 'Hos',
    29: 'Joel',
    30: 'Amos',
    31: 'Obad',
    32: 'Jonah',
    33: 'Mic',
    34: 'Nah',
    35: 'Hab',
    36: 'Zeph',
    37: 'Hag',
    38: 'Zech',
    39: 'Mal',
    # New Testament (40–66)
    40: 'Matt',
    41: 'Mark',
    42: 'Luke',
    43: 'John',
    44: 'Acts',
    45: 'Rom',
    46: '1Cor',
    47: '2Cor',
    48: 'Gal',
    49: 'Eph',
    50: 'Phil',
    51: 'Col',
    52: '1Thess',
    53: '2Thess',
    54: '1Tim',
    55: '2Tim',
    56: 'Titus',
    57: 'Phlm',
    58: 'Heb',
    59: 'Jas',
    60: '1Pet',
    61: '2Pet',
    62: '1John',
    63: '2John',
    64: '3John',
    65: 'Jude',
    66: 'Rev',
}

# Set of NT book numbers for sign conversion (Greek → negative strongs_id)
_NT_BOOK_NUMS: frozenset[int] = frozenset(range(40, 67))


# ---------------------------------------------------------------------------
# Compiled regular expressions
# ---------------------------------------------------------------------------

# GBF-style: <WH7225>word</WH7225> or <WG2316>word</WG2316>
# Captures: group 1 = H/G prefix, group 2 = number, group 3 = word text
_GBF_STRONG_RE = re.compile(
    r'<W([HG])(\d+)>(.*?)</W[HG]\d+>',
    re.DOTALL | re.IGNORECASE,
)

# ThML-style: <WT>H7225</WT> (the associated word text follows as plain text)
# This variant is less common; the word text comes after the closing </WT> tag.
_THML_STRONG_RE = re.compile(
    r'<WT>([HG])(\d+)</WT>',
    re.IGNORECASE,
)

# Strip all residual HTML/RTF/GBF tags after extracting Strong's data
_MARKUP_STRIP_RE = re.compile(
    r'<[^>]+>|'          # any remaining HTML/XML tag
    r'\{\\rtf[^}]*\}|'  # RTF document header blocks
    r'\\[a-z]+\d*\s?|'  # RTF control words (e.g. \b, \i, \par, \pard0)
    r'[{}]',             # RTF brace delimiters
    re.IGNORECASE,
)

# Collapse multiple whitespace characters to a single space
_WHITESPACE_RE = re.compile(r'\s+')


# ---------------------------------------------------------------------------
# Internal parsing helpers
# ---------------------------------------------------------------------------

def _sign_strongs(prefix: str, number: int, book_num: int) -> int:
    """Return a signed Strong's ID consistent with this project's convention.

    Hebrew entries (OT, H-prefix) are positive; Greek entries (NT, G-prefix)
    are negative.  The ``book_num`` argument is used as a secondary check: if
    the prefix is ``H`` but the book is in the NT range (or vice versa), the
    prefix takes precedence (the markup is authoritative).

    Args:
        prefix: ``'H'`` or ``'G'`` from the markup tag.
        number: Unsigned integer from the tag.
        book_num: e-Sword book number (1–66).

    Returns:
        Positive integer for Hebrew, negative for Greek.
    """
    return number if prefix.upper() == 'H' else -number


def _strip_markup(text: str) -> str:
    """Remove all residual HTML, RTF, and GBF control markup from *text*.

    Args:
        text: Raw string that may contain markup after Strong's tags have been
            processed.

    Returns:
        Plain text with markup removed and whitespace normalised.
    """
    clean = _MARKUP_STRIP_RE.sub(' ', text)
    return _WHITESPACE_RE.sub(' ', clean).strip()


def _parse_gbf_scripture(
    text: str,
    book_num: int,
) -> List[ESwordWord]:
    """Extract word tokens from a GBF-style e-Sword Scripture column value.

    Processes ``<WH####>word</WH####>`` and ``<WG####>word</WG####>`` tags.
    Plain text between tags is split on whitespace; each plain-text token
    becomes an :class:`ESwordWord` with ``strongs_id=None``.

    Args:
        text: Raw Scripture text from the e-Sword database.
        book_num: e-Sword book number (used for sign convention).

    Returns:
        Ordered list of :class:`ESwordWord` objects.
    """
    words: List[ESwordWord] = []
    position = 0
    last_end = 0

    for m in _GBF_STRONG_RE.finditer(text):
        # Plain text before this tagged word
        plain_before = text[last_end:m.start()]
        if plain_before.strip():
            plain_clean = _strip_markup(plain_before)
            for token in plain_clean.split():
                position += 1
                words.append(ESwordWord(text=token, strongs_id=None, position=position))

        prefix = m.group(1)
        number = int(m.group(2))
        word_text = _strip_markup(m.group(3))

        if word_text:
            position += 1
            words.append(ESwordWord(
                text=word_text,
                strongs_id=_sign_strongs(prefix, number, book_num),
                position=position,
            ))

        last_end = m.end()

    # Trailing plain text after the last tag
    trailing = text[last_end:]
    if trailing.strip():
        for token in _strip_markup(trailing).split():
            position += 1
            words.append(ESwordWord(text=token, strongs_id=None, position=position))

    return words


def _parse_thml_scripture(
    text: str,
    book_num: int,
) -> List[ESwordWord]:
    """Extract word tokens from a ThML-style e-Sword Scripture column value.

    In ThML format, ``<WT>H7225</WT>`` appears immediately before the word it
    annotates.  The word text is the plain text that follows the ``</WT>``
    closing tag (up to the next markup boundary).

    This variant is uncommon.  If a module uses it, the ScriptureType or
    SourceType column in the Details table will indicate ``ThML``.

    Args:
        text: Raw Scripture text with ThML Strong's tags.
        book_num: e-Sword book number (used for sign convention).

    Returns:
        Ordered list of :class:`ESwordWord` objects.
    """
    words: List[ESwordWord] = []
    position = 0
    last_end = 0

    for m in _THML_STRONG_RE.finditer(text):
        # Plain text before this Strong's marker
        plain_before = text[last_end:m.start()]
        if plain_before.strip():
            for token in _strip_markup(plain_before).split():
                position += 1
                words.append(ESwordWord(text=token, strongs_id=None, position=position))

        prefix = m.group(1)
        number = int(m.group(2))

        # The associated word text is the next non-whitespace token after </WT>
        after = text[m.end():]
        stripped = _strip_markup(after.split('<')[0] if '<' in after else after)
        word_text = stripped.split()[0] if stripped.split() else ''

        if word_text:
            position += 1
            words.append(ESwordWord(
                text=word_text,
                strongs_id=_sign_strongs(prefix, number, book_num),
                position=position,
            ))
            # Advance past the word token we consumed
            # (approximate: find the word in 'after' and skip past it)
            word_start = text.find(word_text, m.end())
            if word_start != -1:
                last_end = word_start + len(word_text)
            else:
                last_end = m.end()
        else:
            last_end = m.end()

    # Trailing plain text
    trailing = text[last_end:]
    if trailing.strip():
        for token in _strip_markup(trailing).split():
            position += 1
            words.append(ESwordWord(text=token, strongs_id=None, position=position))

    return words


def _detect_scripture_style(text: str) -> str:
    """Detect whether a Scripture value uses GBF or ThML Strong's markup.

    Args:
        text: A sample Scripture column value.

    Returns:
        ``'GBF'`` when ``<WH####>`` or ``<WG####>`` tags are present,
        ``'ThML'`` when ``<WT>`` tags are present, or ``'plain'`` when no
        Strong's markup is detected.
    """
    if _GBF_STRONG_RE.search(text):
        return 'GBF'
    if _THML_STRONG_RE.search(text):
        return 'ThML'
    return 'plain'


# ---------------------------------------------------------------------------
# ESwordBible — main parser class
# ---------------------------------------------------------------------------

class ESwordBible:
    """Parser for e-Sword ``.bblx`` and ``.bbli`` SQLite Bible databases.

    Reads the ``Bible`` table (columns: ``Book``, ``Chapter``, ``Verse``,
    ``Scripture``) and parses Strong's markup from the ``Scripture`` column.

    The ``Details`` table is queried on construction to detect whether
    Strong's data is present in the OT and/or NT portions.

    Args:
        db_path: Absolute path to the ``.bblx`` or ``.bbli`` file.

    Raises:
        FileNotFoundError: When *db_path* does not exist.
        sqlite3.DatabaseError: When the file is not a valid SQLite database.
        ValueError: When required tables (``Bible``, ``Details``) are missing.

    Examples::

        bible = ESwordBible(Path('KJV+.bbli'))
        for verse in bible.verses():
            for word in verse.words:
                if word.strongs_id:
                    print(word.text, word.strongs_id)
    """

    def __init__(self, db_path: Path) -> None:
        if not db_path.exists():
            raise FileNotFoundError(f"e-Sword database not found: {db_path}")

        self._db_path = db_path
        self._conn: sqlite3.Connection = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row

        self.has_strongs: bool = self._detect_strongs()

    def _detect_strongs(self) -> bool:
        """Check the Details table to determine whether Strong's data is present.

        The Details table in e-Sword databases has columns ``OT_Strong`` and
        ``NT_Strong`` (both TEXT).  A truthy value (``'True'``, ``'1'``,
        ``'Yes'``) in either column indicates Strong's data is present.

        Returns:
            ``True`` when either OT or NT Strong's data is present.
        """
        try:
            row = self._conn.execute(
                'SELECT OT_Strong, NT_Strong FROM Details'
            ).fetchone()
        except sqlite3.OperationalError:
            # Details table missing or column names differ — assume no Strong's
            return False

        if row is None:
            return False

        def _truthy(val: Optional[str]) -> bool:
            if val is None:
                return False
            return str(val).strip().lower() in ('true', '1', 'yes', 't')

        return _truthy(row['OT_Strong']) or _truthy(row['NT_Strong'])

    def verses(self) -> Iterator[ESwordVerse]:
        """Yield parsed verses from the Bible table.

        Only yields verses where the Scripture column is non-empty.  All 66
        canonical books are included when present in the database.

        The markup style (GBF vs. ThML) is auto-detected from the first tagged
        verse encountered.

        Yields:
            :class:`ESwordVerse` for each non-empty verse.

        Raises:
            ValueError: When the ``Bible`` table is not found.
        """
        try:
            cursor = self._conn.execute(
                'SELECT Book, Chapter, Verse, Scripture '
                'FROM Bible '
                'ORDER BY Book, Chapter, Verse'
            )
        except sqlite3.OperationalError as exc:
            raise ValueError(
                f"Bible table not found in {self._db_path}: {exc}"
            ) from exc

        # Auto-detect markup style from the first verse that has any Strong's tag
        detected_style: Optional[str] = None

        for row in cursor:
            book_num: int = row['Book']
            chapter: int = row['Chapter']
            verse: int = row['Verse']
            scripture: str = row['Scripture'] or ''

            if not scripture.strip():
                continue

            # Detect style lazily from the first verse that contains markup
            if detected_style is None and ('<W' in scripture or '<WT>' in scripture):
                detected_style = _detect_scripture_style(scripture)

            style = detected_style or 'plain'

            if style == 'GBF':
                words = _parse_gbf_scripture(scripture, book_num)
            elif style == 'ThML':
                words = _parse_thml_scripture(scripture, book_num)
            else:
                # Plain text — yield words with no Strong's IDs
                clean = _strip_markup(scripture)
                words = [
                    ESwordWord(text=token, strongs_id=None, position=i + 1)
                    for i, token in enumerate(clean.split())
                ]

            yield ESwordVerse(
                book_num=book_num,
                chapter=chapter,
                verse=verse,
                words=words,
            )

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()

    def __enter__(self) -> 'ESwordBible':
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


# ---------------------------------------------------------------------------
# ESwordDictionary — parser for .dcti files
# ---------------------------------------------------------------------------

class ESwordDictionary:
    """Parser for e-Sword ``.dcti`` SQLite dictionary databases.

    ``.dcti`` files (also called ``.dct`` in older e-Sword versions) contain
    a ``Dictionary`` table with ``Topic`` and ``Definition`` columns.  The
    definition text is usually RTF-encoded and may contain markup that should
    be stripped before storage.

    This parser handles Strong's dictionaries (e.g. ``StrongsGreek.dcti``)
    and English dictionaries (e.g. ``WebstersNew.dcti``) in the same way.

    Args:
        db_path: Absolute path to the ``.dcti`` file.

    Raises:
        FileNotFoundError: When *db_path* does not exist.
        sqlite3.DatabaseError: When the file is not a valid SQLite database.
        ValueError: When the ``Dictionary`` table is not found.

    Examples::

        dictionary = ESwordDictionary(Path('StrongsGreek.dcti'))
        for topic, definition in dictionary.entries():
            # topic is e.g. "G2316", definition is stripped definition text
            print(topic, definition[:120])
    """

    # RTF stripping pattern for definition text.
    # Matches RTF document headers, control words, and brace delimiters.
    # Applied after extracting the plain-text content of each Definition cell.
    _RTF_STRIP_RE = re.compile(
        r'\{\\rtf[^}]*\}|'     # full RTF header blocks: {\rtf1\ansi...}
        r'\\[a-z]+\-?\d*\s?|'  # RTF control words: \b \i \par \pard0 \fs22
        r'[{}]',                # bare RTF brace delimiters
        re.IGNORECASE,
    )

    # HTML tags that may appear inside RTF definition fields
    _HTML_TAG_RE = re.compile(r'<[^>]+>', re.IGNORECASE)

    def __init__(self, db_path: Path) -> None:
        if not db_path.exists():
            raise FileNotFoundError(f"e-Sword dictionary not found: {db_path}")

        self._db_path = db_path
        self._conn: sqlite3.Connection = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row

    @staticmethod
    def _strip_rtf(text: str) -> str:
        """Remove RTF and HTML control markup from a definition string.

        The stripping is intentionally lenient — it removes recognised control
        patterns but does not attempt full RTF parsing.  Embedded Unicode
        escapes (``\\u####?``) are left as-is and will be rendered as their
        character values by most downstream consumers.

        Args:
            text: Raw Definition cell value from the Dictionary table.

        Returns:
            Plain text with RTF and HTML markup removed, whitespace normalised.
        """
        # Remove HTML tags first (sometimes embedded inside RTF)
        step1 = ESwordDictionary._HTML_TAG_RE.sub(' ', text)
        # Remove RTF control structures
        step2 = ESwordDictionary._RTF_STRIP_RE.sub(' ', step1)
        # Normalise whitespace
        return _WHITESPACE_RE.sub(' ', step2).strip()

    def entries(self) -> Iterator[tuple[str, str]]:
        """Yield ``(topic, definition_text)`` pairs from the Dictionary table.

        The definition text has RTF and HTML markup stripped.  Empty topics or
        definitions are skipped.

        Yields:
            Tuple of ``(topic, definition_text)`` for each non-empty entry.

        Raises:
            ValueError: When the ``Dictionary`` table is not found.

        Examples::

            for topic, defn in dictionary.entries():
                if topic.startswith('G'):
                    strongs_num = int(topic[1:])
                    # negative IDs for Greek entries
                    strongs_id = -strongs_num
        """
        try:
            cursor = self._conn.execute(
                'SELECT Topic, Definition FROM Dictionary ORDER BY Topic'
            )
        except sqlite3.OperationalError as exc:
            raise ValueError(
                f"Dictionary table not found in {self._db_path}: {exc}"
            ) from exc

        for row in cursor:
            topic: str = (row['Topic'] or '').strip()
            definition_raw: str = row['Definition'] or ''

            if not topic or not definition_raw.strip():
                continue

            definition = self._strip_rtf(definition_raw)
            if definition:
                yield topic, definition

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()

    def __enter__(self) -> 'ESwordDictionary':
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
