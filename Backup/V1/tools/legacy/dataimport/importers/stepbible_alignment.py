"""
STEPBible Original Word Alignment importer.

Populates the ``original_word_alignment`` table by reading STEPBible
TAHOT (Translators Amalgamated Hebrew OT) and TAGNT (Translators
Amalgamated Greek NT) tab-separated files.

Unlike :class:`StepBibleStrongsImporter`, this importer does **not** look up
KJV word IDs.  Instead it stores the word position directly from the ``#NN``
part of the reference field, along with the normalised English gloss.  This
produces a version-independent alignment table that
:meth:`BibleStrongsService.get_strongs_for_verse_word` can query for any
Bible translation.

Sources
-------
Same files as ``StepBibleStrongsImporter``::

    TAHOT Gen-Deu - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Jos-Est - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Job-Sng - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAHOT Isa-Mal - Translators Amalgamated Hebrew OT - STEPBible.org CC BY.txt
    TAGNT Mat-Jhn - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt
    TAGNT Act-Rev - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt

Column layout
-------------
TAHOT (tab-separated):
    col[0]  Reference e.g. ``Gen.1.1#01=L``  → position = 1
    col[3]  English gloss ``in/ beginning``
    col[8]  Root Strong's ``H7225G``

TAGNT (tab-separated):
    col[0]  Reference e.g. ``Mat.1.1#03=NKO`` → position = 3
    col[9]  Clean English gloss ``book``
    col[11] Root Strong's ``G0976``

Idempotency
-----------
Uses PostgreSQL/SQLite ``ON CONFLICT DO NOTHING`` on the
``(book_id, chapter, verse, position, strongs_id)`` unique constraint.
Safe to re-run without any ``--replace`` flag.

CC BY licence
-------------
STEPBible data is published under CC BY 4.0 by Tyndale House Cambridge.
See https://github.com/STEPBible for terms.
"""

import logging
import re
import sys
from pathlib import Path
from typing import Iterator

# Ensure project root on sys.path so ``from extensions import db`` resolves.
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult
# Re-use parsing helpers from StepBibleStrongsImporter (no duplication).
from scripts.dataimport.importers.stepbible_strongs import (
    STEPBIBLE_TO_OSIS,
    _DATA_ROW_RE,
    _extract_ot_gloss,
    _extract_nt_gloss,
    _parse_ot_strongs,
    _parse_nt_strongs,
    _OT_REF_COL,
    _OT_ENGLISH_COL,
    _OT_ROOT_COL,
    _OT_MIN_COLS,
    _NT_REF_COL,
    _NT_GLOSS_COL,
    _NT_STRONGS_COL,
    _NT_MIN_COLS,
)

logger = logging.getLogger(__name__)

# Regex to extract the two-digit position from the reference field.
# e.g. 'Gen.1.1#03=L' → '03' → 3
_POSITION_RE = re.compile(r'#(\d+)')


def _extract_position(ref_field: str) -> int | None:
    """Extract the 1-based word position from a STEPBible reference field.

    The position is encoded as ``#NN`` immediately after the verse number.

    Examples::

        _extract_position('Gen.1.1#01=L')    # → 1
        _extract_position('Mat.1.1#05=NKO')  # → 5
        _extract_position('Gen.1.1')          # → None

    Args:
        ref_field: col[0] string from a TAHOT or TAGNT data row.

    Returns:
        Integer position (1-based), or ``None`` if the field has no ``#NN``.
    """
    m = _POSITION_RE.search(ref_field)
    return int(m.group(1)) if m else None


def _iter_tahot_alignment(
    file_path: Path,
    book_abbr_to_id: dict[str, int],
) -> Iterator[tuple[int, int, int, int, int, str]]:
    """Yield ``(book_id, chapter, verse, position, strongs_id, gloss)`` from TAHOT.

    Skips rows that are missing a valid Strong's number, an extractable gloss,
    a recognisable book abbreviation, or a ``#NN`` position tag.

    Args:
        file_path:        Path to the TAHOT ``.txt`` file.
        book_abbr_to_id:  Maps OSIS abbreviation → ``BibleBook.id``.

    Yields:
        ``(book_id, chapter, verse, position, strongs_id, gloss)``
    """
    _warned: set[str] = set()

    with open(file_path, encoding='utf-8-sig') as fh:
        for line in fh:
            cols = line.rstrip('\n').split('\t')

            if len(cols) < _OT_MIN_COLS:
                continue
            ref_field = cols[_OT_REF_COL]
            if not _DATA_ROW_RE.match(ref_field):
                continue

            # Parse book / chapter / verse
            dot_parts = ref_field.split('.')
            if len(dot_parts) < 3:
                continue
            step_book = dot_parts[0]
            try:
                chapter = int(dot_parts[1])
                verse   = int(dot_parts[2].split('#')[0])
            except (ValueError, IndexError):
                continue

            osis_abbr = STEPBIBLE_TO_OSIS.get(step_book, step_book)
            book_id = book_abbr_to_id.get(osis_abbr)
            if book_id is None:
                if osis_abbr not in _warned:
                    logger.warning(
                        "Unrecognised book %r (OSIS: %r) in %s — skipping",
                        step_book, osis_abbr, file_path.name,
                    )
                    _warned.add(osis_abbr)
                continue

            position = _extract_position(ref_field)
            if position is None:
                continue

            strongs_id = _parse_ot_strongs(cols[_OT_ROOT_COL])
            if strongs_id is None:
                continue

            gloss = _extract_ot_gloss(cols[_OT_ENGLISH_COL])
            if gloss is None:
                continue

            yield book_id, chapter, verse, position, strongs_id, gloss


def _iter_tagnt_alignment(
    file_path: Path,
    book_abbr_to_id: dict[str, int],
) -> Iterator[tuple[int, int, int, int, int, str]]:
    """Yield ``(book_id, chapter, verse, position, strongs_id, gloss)`` from TAGNT.

    Args:
        file_path:        Path to the TAGNT ``.txt`` file.
        book_abbr_to_id:  Maps OSIS abbreviation → ``BibleBook.id``.

    Yields:
        ``(book_id, chapter, verse, position, strongs_id, gloss)``
    """
    _warned: set[str] = set()

    with open(file_path, encoding='utf-8-sig') as fh:
        for line in fh:
            cols = line.rstrip('\n').split('\t')

            if len(cols) < _NT_MIN_COLS:
                continue
            ref_field = cols[_NT_REF_COL]
            if not _DATA_ROW_RE.match(ref_field):
                continue

            dot_parts = ref_field.split('.')
            if len(dot_parts) < 3:
                continue
            step_book = dot_parts[0]
            try:
                chapter = int(dot_parts[1])
                verse   = int(dot_parts[2].split('#')[0])
            except (ValueError, IndexError):
                continue

            osis_abbr = STEPBIBLE_TO_OSIS.get(step_book, step_book)
            book_id = book_abbr_to_id.get(osis_abbr)
            if book_id is None:
                if osis_abbr not in _warned:
                    logger.warning(
                        "Unrecognised book %r (OSIS: %r) in %s — skipping",
                        step_book, osis_abbr, file_path.name,
                    )
                    _warned.add(osis_abbr)
                continue

            position = _extract_position(ref_field)
            if position is None:
                continue

            strongs_id = _parse_nt_strongs(cols[_NT_STRONGS_COL])
            if strongs_id is None:
                continue

            gloss = _extract_nt_gloss(cols[_NT_GLOSS_COL])
            if gloss is None:
                continue

            yield book_id, chapter, verse, position, strongs_id, gloss


def _flush_alignment_batch(db, OriginalWordAlignment, batch: list[dict]) -> int:
    """Insert a batch of alignment rows using ``ON CONFLICT DO NOTHING``.

    Falls back to SQLite-compatible INSERT OR IGNORE when the PostgreSQL
    ``pg_insert`` dialect is unavailable (i.e. during tests using SQLite).

    Args:
        db:                    Flask-SQLAlchemy ``db`` object.
        OriginalWordAlignment: ORM model class.
        batch:                 List of dicts with keys matching table columns.

    Returns:
        Number of rows inserted (conflicts excluded).  Returns ``len(batch)``
        as an upper bound when the DBAPI reports ``-1``.
    """
    dialect = db.engine.dialect.name

    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = (
            pg_insert(OriginalWordAlignment.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
        proxy = db.session.execute(stmt)
        db.session.commit()
        return proxy.rowcount if proxy.rowcount >= 0 else len(batch)
    else:
        # SQLite (and other non-PG dialects used in tests)
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        stmt = (
            sqlite_insert(OriginalWordAlignment.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
        proxy = db.session.execute(stmt)
        db.session.commit()
        return proxy.rowcount if proxy.rowcount >= 0 else len(batch)


class StepBibleAlignmentImporter(BaseImporter):
    """Import original-word alignment data from STEPBible TAHOT/TAGNT files.

    Populates ``original_word_alignment`` with one row per Hebrew/Greek word
    token, keyed by ``(book_id, chapter, verse, position, strongs_id)``.
    The normalised English gloss is stored for use by
    :meth:`BibleStrongsService.get_strongs_for_verse_word`.

    Unlike :class:`StepBibleStrongsImporter`, this importer requires no KJV
    word lookup; it is therefore faster and works even when the ``bible_word``
    table is empty.

    Usage::

        from pathlib import Path
        from scripts.dataimport.importers.stepbible_alignment import (
            StepBibleAlignmentImporter,
        )

        importer = StepBibleAlignmentImporter()
        result = importer.run(
            Path('sourceMaterials/STEPBible/Translators Amalgamated OT+NT'),
            dry_run=False,
        )
        print(result)   # inserted=..., skipped=..., errors=[]
    """

    TAHOT_PATTERN: str = 'TAHOT*.txt'
    TAGNT_PATTERN: str = 'TAGNT*.txt'

    @property
    def name(self) -> str:
        return 'stepbible_alignment'

    @property
    def description(self) -> str:
        return (
            'Import original-word alignment (position + gloss) from STEPBible '
            'TAHOT/TAGNT into original_word_alignment table'
        )

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """Execute the alignment import.

        Args:
            source_path: Directory containing the TAHOT/TAGNT ``.txt`` files.
            dry_run:     When ``True``, count records without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.

        Raises:
            FileNotFoundError: When ``source_path`` does not exist.
        """
        result = ImportResult()

        if not source_path.exists():
            raise FileNotFoundError(f"Source path not found: {source_path}")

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

        from extensions import db
        from modules.bible_study.models import BibleBook, BibleStrongs, OriginalWordAlignment

        # Book lookup and Strong's IDs are read-only; load them in both modes
        # so the file iterators can resolve book abbreviations.
        valid_strongs_ids: frozenset[int] = frozenset(
            row[0] for row in db.session.query(BibleStrongs.strongs_id).all()
        )
        book_abbr_to_id: dict[str, int] = {
            b.abbreviation: b.id for b in BibleBook.query.all()
        }
        logger.info(
            "Loaded %d valid Strong's IDs and %d books (dry_run=%s)",
            len(valid_strongs_ids), len(book_abbr_to_id), dry_run,
        )

        if dry_run:
            # In dry_run we still want to COUNT rows — just don't write.
            # Re-assign to sentinels so _process_file() skips the flush.
            db_for_flush = None
            OWA_for_flush = None
        else:
            db_for_flush = db
            OWA_for_flush = OriginalWordAlignment

        # ── OT (TAHOT) ────────────────────────────────────────────────────────
        for tahot_file in tahot_files:
            logger.info("OT alignment: processing %s", tahot_file.name)
            ins, skp = self._process_file(
                row_iter=_iter_tahot_alignment(tahot_file, book_abbr_to_id),
                valid_strongs_ids=valid_strongs_ids,
                db=db_for_flush,
                OriginalWordAlignment=OWA_for_flush,
                dry_run=dry_run,
                result=result,
            )
            logger.info("OT alignment: %s — inserted=%d skipped=%d",
                        tahot_file.name, ins, skp)

        # ── NT (TAGNT) ────────────────────────────────────────────────────────
        for tagnt_file in tagnt_files:
            logger.info("NT alignment: processing %s", tagnt_file.name)
            ins, skp = self._process_file(
                row_iter=_iter_tagnt_alignment(tagnt_file, book_abbr_to_id),
                valid_strongs_ids=valid_strongs_ids,
                db=db_for_flush,
                OriginalWordAlignment=OWA_for_flush,
                dry_run=dry_run,
                result=result,
            )
            logger.info("NT alignment: %s — inserted=%d skipped=%d",
                        tagnt_file.name, ins, skp)

        return result

    def _process_file(
        self,
        row_iter: Iterator[tuple[int, int, int, int, int, str]],
        valid_strongs_ids: frozenset[int],
        db,
        OriginalWordAlignment,
        dry_run: bool,
        result: ImportResult,
    ) -> tuple[int, int]:
        """Consume one file's iterator and flush alignment rows in batches.

        In dry-run mode all rows are counted as ``skipped`` (no DB write).

        Args:
            row_iter:             Iterator of ``(book_id, chapter, verse,
                                  position, strongs_id, gloss)`` tuples.
            valid_strongs_ids:    FK guard — frozenset of known strongs_ids.
            db:                   Flask-SQLAlchemy db (``None`` in dry-run).
            OriginalWordAlignment: ORM model class (``None`` in dry-run).
            dry_run:              Count but do not write when ``True``.
            result:               :class:`ImportResult` mutated in place.

        Returns:
            ``(file_inserted, file_skipped)`` for this file.
        """
        batch: list[dict] = []
        file_inserted = 0
        file_skipped = 0

        for book_id, chapter, verse, position, strongs_id, gloss in row_iter:
            if dry_run:
                result.skipped += 1
                file_skipped += 1
                continue

            # FK guard
            if strongs_id not in valid_strongs_ids:
                result.skipped += 1
                file_skipped += 1
                continue

            batch.append({
                'book_id':    book_id,
                'chapter':    chapter,
                'verse':      verse,
                'position':   position,
                'strongs_id': strongs_id,
                'gloss':      gloss,
            })

            if len(batch) >= self.BATCH_SIZE:
                inserted = _flush_alignment_batch(db, OriginalWordAlignment, batch)
                conflicts = len(batch) - max(inserted, 0)
                result.inserted += inserted
                result.skipped  += conflicts
                file_inserted   += inserted
                file_skipped    += conflicts
                batch = []

        if not dry_run and batch:
            inserted = _flush_alignment_batch(db, OriginalWordAlignment, batch)
            conflicts = len(batch) - max(inserted, 0)
            result.inserted += inserted
            result.skipped  += conflicts
            file_inserted   += inserted
            file_skipped    += conflicts

        return file_inserted, file_skipped
