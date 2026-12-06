"""
Strong's Word Junction importer.

Populates the ``strongs_word_junction`` table, which maps each Strong's
Concordance number to one or more word positions in the ``bible_word`` table.

Sources
-------
OT (Hebrew):
    ``sourceMaterials/morphhb/wlc/*.xml``
    Open Scriptures Hebrew Bible OSIS XML files.  Each ``<w>`` element carries
    a ``lemma`` attribute encoding one or more Hebrew Strong's numbers.

NT (Greek/German Elberfelder):
    ``sourceMaterials/osis-bibles/de/elb1871strnt.xml``
    German Elberfelder 1871 OSIS XML.  Strong's numbers appear on ``<w>``
    elements as ``lemma='strong:H####'`` throughout Matthew–Jude, and as
    ``lemma='strong:G####'`` in Revelation.  The H-prefixed NT lemmas are
    Greek concordance numbers mislabelled with the Hebrew H-prefix in the
    source file.  The importer passes ``negate=True`` when processing NT books
    so that ``strong:H####`` → ``-####`` (Greek, negative in our schema).
    ``strong:G####`` lemmas are already negated by :func:`_parse_lemma` and
    are unaffected by the ``negate`` flag.

Mapping strategy
----------------
Position-based 1-to-1 mapping (best effort):

    For each verse, collect the ordered ``<w>`` elements that carry a Strong's
    lemma.  For the same verse in ``bible_word``, retrieve the ordered rows by
    ``word_position``.  Map source position *i* → KJV word position *i*; stop
    at ``min(len(source_words), len(kjv_words))``.  When a single source word
    maps to one KJV word, ``word_id == word_end_id``.

Because Hebrew and English word counts per verse differ, some positions will
not match.  The approach is intentionally imprecise but provides meaningful
word-click → Strong's linking for the majority of words.

Lemma parsing (``_parse_lemma``)
---------------------------------
morphhb examples::

    "b/7225"     → prefix stripped → 7225  (positive, Hebrew)
    "c/d/776"    → prefix stripped → 776
    "1254 a"     → trailing letter ignored → 1254
    "7363 b"     → trailing qualifier ignored → 7363
    "430"        → plain number → 430
    "5921 a"     → → 5921

Elberfelder examples (OT file uses ``strong:`` prefix)::

    "strong:H7225"  → 7225   (positive, Hebrew — stored as-is)
    "strong:G2316"  → -2316  (negative, Greek — negated)
    "strong:H976"   → 976    (NT file uses H-prefix for Greek numbers, which
                              are stored as *negative* ints in bible_strongs;
                              the NT file lemmas must be negated for lookup)

For the NT Elberfelder source the caller passes ``negate=True`` so all
numerics become negative to match the ``bible_strongs`` negative-Greek
convention.  For OT morphhb and OT Elberfelder, ``negate=False``.

Idempotency
-----------
Uses PostgreSQL ``ON CONFLICT DO NOTHING`` on the composite primary key
``(strongs_id, word_id, word_end_id)``.  Safe to re-run.
"""

import logging
import re
import sys
from pathlib import Path
from typing import Generator
from xml.etree import ElementTree as ET

# Ensure project root on sys.path so ``from extensions import db`` resolves
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

# OSIS namespace used by both morphhb and Elberfelder sources
_OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'
_W_TAG = f'{{{_OSIS_NS}}}w'
_VERSE_TAG = f'{{{_OSIS_NS}}}verse'

# Pre-compiled patterns for lemma parsing
# Matches a leading integer (with optional trailing letter qualifier)
_LEADING_INT_RE = re.compile(r'^(\d+)')
# Matches ``strong:H<n>`` or ``strong:G<n>``
_STRONG_PREFIXED_RE = re.compile(r'strong:([HG])(\d+)', re.IGNORECASE)

# Morphological prefix codes used by morphhb compound lemmas (before ``/``).
# These are inseparable Hebrew particles — NOT Strong's numbers — and are
# intentionally discarded during lemma parsing.
#   b = בְּ (bet)   "in/with/by"
#   c = וְ (waw)    "and/but"
#   d = הַ (he)     "the" (definite article)
#   i = הֲ (he)    interrogative marker
#   k = כְּ (kaf)   "as/like"
#   l = לְ (lamed)  "to/for"
#   m = מִ (mem)    "from"
#   s = שֶׁ (shin)  "which/that"
_MORPHHB_PREFIX_CODES: frozenset[str] = frozenset('bcdiklms')

# morphhb OT book filenames map directly to BibleBook abbreviations
# (file stem == abbreviation for all 39 OT books)
_MORPHHB_OT_BOOKS: frozenset[str] = frozenset({
    'Gen', 'Exod', 'Lev', 'Num', 'Deut', 'Josh', 'Judg', 'Ruth',
    '1Sam', '2Sam', '1Kgs', '2Kgs', '1Chr', '2Chr', 'Ezra', 'Neh',
    'Esth', 'Job', 'Ps', 'Prov', 'Eccl', 'Song', 'Isa', 'Jer',
    'Lam', 'Ezek', 'Dan', 'Hos', 'Joel', 'Amos', 'Obad', 'Jonah',
    'Mic', 'Nah', 'Hab', 'Zeph', 'Hag', 'Zech', 'Mal',
})

# NT book abbreviations (for filtering Elberfelder by testament)
_NT_BOOKS: frozenset[str] = frozenset({
    'Matt', 'Mark', 'Luke', 'John', 'Acts', 'Rom', '1Cor', '2Cor',
    'Gal', 'Eph', 'Phil', 'Col', '1Thess', '2Thess', '1Tim', '2Tim',
    'Titus', 'Phlm', 'Heb', 'Jas', '1Pet', '2Pet', '1John', '2John',
    '3John', 'Jude', 'Rev',
})


# ---------------------------------------------------------------------------
# Public helper: lemma parser
# ---------------------------------------------------------------------------

def _parse_lemma(lemma_str: str, negate: bool = False) -> list[int]:
    """
    Extract Strong's integer IDs from a raw OSIS lemma attribute string.

    Handles three source formats:

    1. **morphhb format** — bare numeric strings with optional morphological
       prefix codes (before ``/``) and trailing root-sense qualifiers
       (letter after a space)::

           "b/7225"   → [7225]   prefix "b" (bet = "in") discarded
           "c/d/776"  → [776]    prefixes "c" (waw) + "d" (article) discarded
           "1254 a"   → [1254]   trailing qualifier "a" discarded
           "5921 a"   → [5921]
           "430"      → [430]    plain Strong's number
           "430b"     → [430]    trailing qualifier attached without space

       Prefix codes before ``/`` are morphological particles defined in
       ``_MORPHHB_PREFIX_CODES`` (b, c, d, k, l, m, s).  They are NOT
       Strong's numbers and are intentionally discarded.  An unrecognised
       prefix code triggers a WARNING log so format changes are visible.

       Trailing letter qualifiers disambiguate roots that share a Strong's
       number (e.g. H1254a = "create", H1254b = "cut down"); the integer
       part is the canonical DB key in ``bible_strongs``.

    2. **osmhb / SWORD format** — ``strong:H<n>`` or ``strong:G<n>`` tokens
       (possibly with leading zeros, possibly multiple per attribute)::

           "strong:H7225"               → [7225]
           "strong:H0430"               → [430]   leading zeros stripped
           "strong:G2316"               → [-2316]
           "strong:H1722 strong:H1064"  → [1722, 1064]

    3. **Elberfelder NT format** — same ``strong:`` prefix syntax as above;
       NT books use ``strong:H<n>`` for Greek concordance entries
       (stored as negative ints in ``bible_strongs``).  Pass ``negate=True``
       from the caller to convert H-prefixed NT lemmas to negative.

    Args:
        lemma_str: Raw value of the ``lemma`` XML attribute.
        negate: When True, all extracted integers are negated.  Use this for
            NT sources where numeric IDs correspond to Greek (negative) entries
            in ``bible_strongs``.  Does not affect ``strong:G<n>`` tokens,
            which are always negated regardless of this flag.

    Returns:
        List of integer Strong's IDs.  Empty list if no valid numbers found.
    """
    if not lemma_str:
        return []

    results: list[int] = []

    # --- SWORD / osmhb / Elberfelder ``strong:X<n>`` format ---
    if 'strong:' in lemma_str.lower():
        for match in _STRONG_PREFIXED_RE.finditer(lemma_str):
            prefix_char = match.group(1).upper()  # 'H' or 'G'
            # int() strips any leading zeros in the numeric portion
            number = int(match.group(2))
            if prefix_char == 'G':
                # Greek concordance: always negative in our schema
                results.append(-number)
            else:
                # Hebrew (positive) unless caller requests negation (NT usage)
                results.append(-number if negate else number)
        return results

    # --- morphhb format: may have ``prefix/`` part and trailing qualifiers ---
    # Strip all leading morphological prefix segments (e.g. "b/", "c/d/", "d/").
    # Prefix codes are inseparable Hebrew particles — NOT Strong's numbers.
    raw = lemma_str
    if '/' in raw:
        # Validate each prefix code before the final slash-separated segment
        parts = raw.split('/')
        for prefix_code in parts[:-1]:
            if prefix_code and prefix_code.lower() not in _MORPHHB_PREFIX_CODES:
                logger.warning(
                    "_parse_lemma: unrecognised morphhb prefix code %r in %r "
                    "(expected one of %s); discarding",
                    prefix_code, lemma_str,
                    ', '.join(sorted(_MORPHHB_PREFIX_CODES)),
                )
        # Keep only the numeric tail after the last ``/``
        raw = parts[-1]

    # Each space-separated token may be:
    #   - a plain integer ("430")
    #   - an integer with attached trailing letter ("430b")
    #   - an integer + space + letter qualifier ("1254 a") → two tokens;
    #     the letter-only token is skipped below
    #   - a pure letter qualifier ("a", "b") → skipped
    for token in raw.split():
        m = _LEADING_INT_RE.match(token)
        if m:
            number = int(m.group(1))
            results.append(-number if negate else number)
        # Pure letter tokens are alternate-root qualifiers — intentionally skipped

    return results


# ---------------------------------------------------------------------------
# Internal: verse-level Strong's extraction
# ---------------------------------------------------------------------------

VerseStrongsMap = dict[str, list[int]]
"""Mapping of osisID → ordered list of Strong's IDs (one per ``<w>`` element)."""


def _extract_verse_strongs_from_file(
    xml_path: Path,
    book_filter: frozenset[str] | None,
    negate: bool,
) -> Generator[tuple[str, list[int]], None, None]:
    """
    Parse an OSIS XML file and yield ``(osisID, [strongs_id, ...])`` tuples.

    Each tuple represents one verse; the list contains one Strong's ID per
    ``<w>`` element that carries a parseable ``lemma`` attribute, in document
    order.  ``<w>`` elements whose lemma parses to zero results are counted as
    position placeholders with an empty list so the caller can align
    positions correctly — actually, they are *skipped* here; the caller
    must be aware that not every KJV word will have a source match.

    Args:
        xml_path: Absolute path to the OSIS XML source file.
        book_filter: When provided, only yield verses from books in this set
            (matched against the book portion of the ``osisID``).
        negate: Passed through to :func:`_parse_lemma`.

    Yields:
        Tuple of ``(osisID, ordered_strongs_list)`` where ``osisID`` is like
        ``"Gen.1.1"`` and ``ordered_strongs_list`` is the ordered Strong's
        IDs from all ``<w>`` elements with valid lemmas in that verse.
    """
    try:
        tree = ET.parse(str(xml_path))
    except ET.ParseError as exc:
        logger.error("XML parse error in %s: %s", xml_path, exc)
        return

    root = tree.getroot()

    for verse_el in root.iter(_VERSE_TAG):
        osis_id: str = verse_el.get('osisID', '')
        if not osis_id:
            continue

        # Book filter: osisID starts with "Book.chapter.verse"
        if book_filter is not None:
            book_part = osis_id.split('.')[0]
            if book_part not in book_filter:
                continue

        # Collect Strong's IDs in element order
        strongs_list: list[int] = []
        for w_el in verse_el.iter(_W_TAG):
            lemma_raw = w_el.get('lemma', '')
            if not lemma_raw:
                continue
            ids = _parse_lemma(lemma_raw, negate=negate)
            strongs_list.extend(ids)

        if strongs_list:
            yield osis_id, strongs_list


# ---------------------------------------------------------------------------
# Importer
# ---------------------------------------------------------------------------

class StrongsJunctionImporter(BaseImporter):
    """
    Import Strong's-to-word-position mappings into ``strongs_word_junction``.

    For each verse, aligns the ordered Strong's IDs from the source XML with
    the ordered ``BibleWord`` rows for that verse.  Each alignment produces
    one ``strongs_word_junction`` row per (strongs_id, word_id) pair.

    Two passes are made:
    1. OT pass — reads all 39 ``.xml`` files from the morphhb WLC directory.
    2. NT pass — reads NT books from ``elb1871strnt.xml``.

    Both passes are controlled by the ``testament`` kwarg.

    Args:
        source_path: For OT: path to the ``morphhb/wlc/`` directory.
            For NT the path is resolved relative to the same
            ``sourceMaterials/`` parent.
        dry_run: When True, count records without writing to the database.
        testament: ``'OT'``, ``'NT'``, or ``'both'`` (default ``'both'``).
        version_abbr: Bible version abbreviation for ``BibleVersion`` lookup
            (default ``'KJV'``).

    Returns:
        :class:`ImportResult` with inserted/skipped/error counts.
    """

    @property
    def name(self) -> str:
        return 'strongs_junction'

    @property
    def description(self) -> str:
        return "Map Strong's numbers to KJV word positions in strongs_word_junction"

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the Strong's junction import.

        Args:
            source_path: Path to the ``morphhb/wlc/`` directory (OT source).
                The NT source (``elb1871strnt.xml``) is located automatically
                relative to this path's ancestor ``sourceMaterials/`` directory.
            dry_run: Parse and count without writing to the database.
            **kwargs:
                testament (str): ``'OT'``, ``'NT'``, or ``'both'``
                    (default ``'both'``).
                version_abbr (str): Bible version abbreviation (default
                    ``'KJV'``).

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.

        Raises:
            FileNotFoundError: When ``source_path`` does not exist.
            ValueError: When the specified Bible version is not in the DB.
        """
        result = ImportResult()
        testament: str = kwargs.get('testament', 'both').upper()
        version_abbr: str = kwargs.get('version_abbr', 'KJV')

        if not source_path.exists():
            raise FileNotFoundError(f"Source path not found: {source_path}")

        # Resolve NT source relative to sourceMaterials/
        # source_path is expected to be e.g. .../sourceMaterials/morphhb/wlc/
        # NT file lives at .../sourceMaterials/osis-bibles/de/elb1871strnt.xml
        source_materials_dir = source_path
        # Walk up until we find the sourceMaterials directory
        for ancestor in [source_path, *source_path.parents]:
            if ancestor.name == 'sourceMaterials':
                source_materials_dir = ancestor
                break

        nt_source_path = (
            source_materials_dir / 'osis-bibles' / 'de' / 'elb1871strnt.xml'
        )

        if not dry_run:
            from extensions import db
            from modules.bible_study.models import (
                BibleVersion,
                BibleBook,
                BibleWord,
                StrongsWordJunction,
            )

            version = BibleVersion.query.filter_by(
                abbreviation=version_abbr
            ).first()
            if version is None:
                raise ValueError(
                    f"BibleVersion {version_abbr!r} not found in database. "
                    "Run bible_words importer first."
                )
            version_id: int = version.id

            # Build book abbreviation → id lookup (covers all 66 books)
            book_abbr_to_id: dict[str, int] = {
                b.abbreviation: b.id
                for b in BibleBook.query.all()
            }

            # Build set of valid strongs_id values to guard FK constraint
            from modules.bible_study.models import BibleStrongs
            valid_strongs_ids: frozenset[int] = frozenset(
                row[0] for row in db.session.query(BibleStrongs.strongs_id).all()
            )
        else:
            # Dry-run mode: DB objects not needed; set sentinel values
            db = None
            BibleWord = None
            StrongsWordJunction = None
            version_id = -1
            book_abbr_to_id = {}
            valid_strongs_ids = frozenset()

        # OT pass
        if testament in ('OT', 'BOTH'):
            self._import_ot(
                source_path=source_path,
                result=result,
                dry_run=dry_run,
                version_id=version_id,
                book_abbr_to_id=book_abbr_to_id,
                valid_strongs_ids=valid_strongs_ids,
                db=db,
                BibleWord=BibleWord,
                StrongsWordJunction=StrongsWordJunction,
            )

        # NT pass
        if testament in ('NT', 'BOTH'):
            if not nt_source_path.exists():
                msg = f"NT source not found: {nt_source_path}"
                logger.warning(msg)
                result.errors.append(msg)
            else:
                self._import_nt(
                    nt_path=nt_source_path,
                    result=result,
                    dry_run=dry_run,
                    version_id=version_id,
                    book_abbr_to_id=book_abbr_to_id,
                    valid_strongs_ids=valid_strongs_ids,
                    db=db,
                    BibleWord=BibleWord,
                    StrongsWordJunction=StrongsWordJunction,
                )

        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _import_ot(
        self,
        source_path: Path,
        result: ImportResult,
        dry_run: bool,
        version_id: int,
        book_abbr_to_id: dict[str, int],
        valid_strongs_ids: frozenset,
        db,
        BibleWord,
        StrongsWordJunction,
    ) -> None:
        """
        Import OT Strong's junctions from morphhb WLC XML files.

        Args:
            source_path: Directory containing ``.xml`` files (one per OT book).
            result: Mutated in place with insert/skip/error counts.
            dry_run: When True, skip DB writes.
            version_id: Database ID for the target Bible version.
            book_abbr_to_id: Maps BibleBook abbreviation → integer PK.
            db: Flask-SQLAlchemy ``db`` object (None in dry-run).
            BibleWord: ORM model class (None in dry-run).
            StrongsWordJunction: ORM model class (None in dry-run).
        """
        xml_files = sorted(source_path.glob('*.xml'))
        if not xml_files:
            logger.warning("No .xml files found in %s", source_path)
            return

        batch: list[dict] = []

        for xml_file in xml_files:
            book_abbr = xml_file.stem  # "Gen", "Exod", etc.
            if book_abbr not in _MORPHHB_OT_BOOKS:
                logger.debug("Skipping non-OT file: %s", xml_file.name)
                continue

            if not dry_run:
                book_id = book_abbr_to_id.get(book_abbr)
                if book_id is None:
                    logger.warning(
                        "Book %r not found in database, skipping %s",
                        book_abbr, xml_file.name,
                    )
                    result.skipped += 1
                    continue

            logger.info("OT: parsing %s", xml_file.name)

            for osis_id, strongs_list in _extract_verse_strongs_from_file(
                xml_path=xml_file,
                book_filter=None,  # single-book files; no filter needed
                negate=False,      # OT = positive Hebrew IDs
            ):
                if dry_run:
                    result.skipped += len(strongs_list)
                    continue

                # Parse chapter and verse from osisID "Gen.1.1"
                chapter_num, verse_num = _parse_osis_id(osis_id)
                if chapter_num is None:
                    result.skipped += len(strongs_list)
                    continue

                # Fetch ordered word IDs for this verse
                kjv_word_ids = _fetch_verse_word_ids(
                    db=db,
                    BibleWord=BibleWord,
                    version_id=version_id,
                    book_id=book_id,
                    chapter=chapter_num,
                    verse=verse_num,
                )

                if not kjv_word_ids:
                    result.skipped += len(strongs_list)
                    continue

                # KNOWN LIMITATION: Hebrew word position i does not correspond
                # to KJV English word position i.  Compound Hebrew words (e.g.,
                # b/7225 = "in [the] beginning") expand to multiple English
                # words, Hebrew VSO word order differs from English SVO, and
                # untranslated function words (e.g., H853 direct-object marker)
                # consume Hebrew positions with no KJV equivalent.  This
                # position-based mapping is a best-effort approximation that
                # will produce incorrect Strong's→word links for most verses.
                #
                # For semantically correct alignment, replace this importer
                # with one that consumes a KJV+Strong's tagged source where
                # English words are already annotated with their Strong's
                # numbers (e.g., Crosswire SWORD KJVS module, eBible KJV USFM,
                # or STEPBible TOTHT/TNTG datasets).
                # See: 2026_03_12_strongs_mapping_evaluation.md, Section 6.
                for pos, strongs_id in enumerate(strongs_list):
                    if pos >= len(kjv_word_ids):
                        break
                    if strongs_id not in valid_strongs_ids:
                        result.skipped += 1
                        continue
                    word_id = kjv_word_ids[pos]
                    batch.append({
                        'strongs_id': strongs_id,
                        'word_id': word_id,
                        'word_end_id': word_id,  # single-word mapping
                    })

                    if len(batch) >= self.BATCH_SIZE:
                        inserted = _flush_junction_batch(
                            db, StrongsWordJunction, batch
                        )
                        result.inserted += inserted
                        result.skipped += len(batch) - inserted
                        batch = []

        if not dry_run and batch:
            inserted = _flush_junction_batch(db, StrongsWordJunction, batch)
            result.inserted += inserted
            result.skipped += len(batch) - inserted

    def _import_nt(
        self,
        nt_path: Path,
        result: ImportResult,
        dry_run: bool,
        version_id: int,
        book_abbr_to_id: dict[str, int],
        valid_strongs_ids: frozenset,
        db,
        BibleWord,
        StrongsWordJunction,
    ) -> None:
        """
        Import NT Strong's junctions from the Elberfelder 1871 OSIS file.

        The file contains all 66 books; only NT books are processed.  The
        ``elb1871strnt.xml`` source uses ``strong:H<n>`` notation for Greek
        numbers in most NT verses (mirroring a transposition table from the
        original Strongs numbering to a unified H-based scheme) and
        ``strong:G<n>`` in Revelation and some later epistles.

        Because ``strong:H<n>`` in NT context represents *Greek* concordance
        entries (stored as *negative* integers in ``bible_strongs``), we rely
        on ``_parse_lemma`` with the ``strong:G``/``strong:H`` prefix logic:
        ``strong:G`` → negated; ``strong:H`` → positive (these match the
        H-numbered NT entries in the DB which are *also* positive).

        .. note::
            ``elb1871strnt.xml`` tags Greek concordance entries with
            ``strong:H<n>`` (not ``strong:G<n>``) for Matthew through Jude.
            We pass ``negate=True`` so H-prefixed lemmas become negative,
            matching Greek entries in ``bible_strongs``.  ``strong:G<n>``
            tokens (Revelation) are already negated by :func:`_parse_lemma`
            and are unaffected by the ``negate`` flag.

        Args:
            nt_path: Path to ``elb1871strnt.xml``.
            result: Mutated in place.
            dry_run: When True, skip DB writes.
            version_id: Target BibleVersion database ID.
            book_abbr_to_id: BibleBook abbreviation → PK map.
            db: Flask-SQLAlchemy db object.
            BibleWord: ORM model class.
            StrongsWordJunction: ORM model class.
        """
        logger.info("NT: parsing %s", nt_path.name)
        batch: list[dict] = []

        for osis_id, strongs_list in _extract_verse_strongs_from_file(
            xml_path=nt_path,
            book_filter=_NT_BOOKS,
            # elb1871strnt uses strong:H#### for Greek concordance numbers
            # throughout Matthew–Jude (only Revelation uses strong:G####).
            # negate=True converts all H-prefixed lemmas to negative so they
            # match the Greek entries stored as negative ints in bible_strongs.
            # strong:G#### lemmas are already negated inside _parse_lemma and
            # negating again would make them positive — but _parse_lemma
            # handles G-prefix by hardcoding negative, so the negate flag only
            # affects H-prefix tokens.  This is the correct behaviour here.
            negate=True,
        ):
            if dry_run:
                result.skipped += len(strongs_list)
                continue

            book_part = osis_id.split('.')[0]
            book_id = book_abbr_to_id.get(book_part)
            if book_id is None:
                result.skipped += len(strongs_list)
                continue

            chapter_num, verse_num = _parse_osis_id(osis_id)
            if chapter_num is None:
                result.skipped += len(strongs_list)
                continue

            kjv_word_ids = _fetch_verse_word_ids(
                db=db,
                BibleWord=BibleWord,
                version_id=version_id,
                book_id=book_id,
                chapter=chapter_num,
                verse=verse_num,
            )

            if not kjv_word_ids:
                result.skipped += len(strongs_list)
                continue

            for pos, strongs_id in enumerate(strongs_list):
                if pos >= len(kjv_word_ids):
                    break
                if strongs_id not in valid_strongs_ids:
                    result.skipped += 1
                    continue
                word_id = kjv_word_ids[pos]
                batch.append({
                    'strongs_id': strongs_id,
                    'word_id': word_id,
                    'word_end_id': word_id,
                })

                if len(batch) >= self.BATCH_SIZE:
                    inserted = _flush_junction_batch(
                        db, StrongsWordJunction, batch
                    )
                    result.inserted += inserted
                    result.skipped += len(batch) - inserted
                    batch = []

        if not dry_run and batch:
            inserted = _flush_junction_batch(db, StrongsWordJunction, batch)
            result.inserted += inserted
            result.skipped += len(batch) - inserted


# ---------------------------------------------------------------------------
# Module-level utilities
# ---------------------------------------------------------------------------

def _parse_osis_id(osis_id: str) -> tuple[int | None, int | None]:
    """
    Parse chapter and verse numbers from an OSIS verse ID.

    Args:
        osis_id: String like ``"Gen.1.1"`` or ``"1Cor.15.22"``.

    Returns:
        ``(chapter_num, verse_num)`` as integers, or ``(None, None)`` if
        the ID cannot be parsed.
    """
    parts = osis_id.rsplit('.', 2)
    if len(parts) != 3:
        return None, None
    try:
        return int(parts[1]), int(parts[2])
    except (ValueError, IndexError):
        return None, None


def _fetch_verse_word_ids(
    db,
    BibleWord,
    version_id: int,
    book_id: int,
    chapter: int,
    verse: int,
) -> list[int]:
    """
    Return the ordered list of ``bible_word.id`` values for one verse.

    Queries the ``bible_word`` table for all words in the specified verse,
    sorted by ``word_position`` ascending.

    Args:
        db: Flask-SQLAlchemy ``db`` object.
        BibleWord: The ``BibleWord`` ORM model class.
        version_id: Foreign key to ``bible_version``.
        book_id: Foreign key to ``bible_book``.
        chapter: Chapter number (1-based).
        verse: Verse number (1-based).

    Returns:
        List of integer ``bible_word.id`` PKs in word-position order.
        Returns an empty list if the verse is not found.
    """
    rows = (
        db.session.query(BibleWord.id)
        .filter_by(
            version_id=version_id,
            book_id=book_id,
            chapter=chapter,
            verse=verse,
        )
        .order_by(BibleWord.word_position)
        .all()
    )
    return [row[0] for row in rows]


def _flush_junction_batch(db, StrongsWordJunction, batch: list[dict]) -> int:
    """
    Insert a batch of junction rows using ``ON CONFLICT DO NOTHING``.

    Args:
        db: Flask-SQLAlchemy ``db`` object.
        StrongsWordJunction: ORM model class with ``__table__`` attribute.
        batch: List of dicts with keys ``strongs_id``, ``word_id``,
            ``word_end_id``.

    Returns:
        Number of rows actually inserted (conflicts are excluded).
    """
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    stmt = (
        pg_insert(StrongsWordJunction.__table__)
        .values(batch)
        .on_conflict_do_nothing()
    )
    result = db.session.execute(stmt)
    db.session.commit()
    # rowcount is -1 for some drivers when ON CONFLICT DO NOTHING is used;
    # fall back to len(batch) as an upper bound in that case.
    return result.rowcount if result.rowcount >= 0 else len(batch)
