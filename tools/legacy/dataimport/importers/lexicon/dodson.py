"""Dodson Greek Lexicon importer.

Populates lexicon_entry rows with source_name='Dodson' for each Greek Strong's
number in the Dodson CSV file.

Source: github.com/biblicalhumanities/Dodson-Greek-Lexicon
Expected file: sourceMaterials/Dodson-Greek-Lexicon/dodson.csv

The file uses TAB delimiters despite the .csv extension.  Columns (row 0 = header):

    Strong's                    Bare numeric ID, e.g. "0001" (all are Greek)
    Goodrick-Kohlenberger       (ignored)
    Greek Word                  Greek script word (ignored — not stored here)
    English Definition (brief)  Short gloss
    English Definition (longer) Full definition text (used as entry_text)

Strong's IDs are stored as negative integers in the DB (convention: positive =
Hebrew, negative = Greek).

Note: the spec mentioned a ``strongs`` column with ``G``-prefixed IDs and a
``pos`` (part-of-speech) column.  The actual Dodson file has neither; the
``_parse_strongs_id`` helper therefore accepts both formats for test compatibility.
"""
import csv
import logging
import re
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_DEFAULT_SOURCE_FILE = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'Dodson-Greek-Lexicon' / 'dodson.csv'
)
BATCH_SIZE = 500


def _parse_strongs_id(raw: str) -> Optional[int]:
    """Convert a Dodson Strong's identifier to a negative integer.

    Accepts two formats:
    - Bare numeric (as found in dodson.csv): ``'0001'`` → ``-1``
    - G-prefixed (spec format):              ``'G2316'`` → ``-2316``

    Returns ``None`` for empty strings, Hebrew IDs (``H``-prefixed), or
    any other non-Greek input.
    """
    if not raw:
        return None
    raw = raw.strip()
    # G-prefixed format: G0001, G2316
    m = re.match(r'^G(\d+)$', raw, re.IGNORECASE)
    if m:
        return -int(m.group(1))
    # Bare numeric format (all entries in dodson.csv are Greek)
    if re.match(r'^\d+$', raw):
        return -int(raw)
    return None


class DodsonImporter(BaseImporter):
    """Import Dodson Greek Lexicon into lexicon_entry (source_name='Dodson').

    Source file: ``sourceMaterials/Dodson-Greek-Lexicon/dodson.csv``
    (TAB-delimited despite the .csv extension, 5408 vocabulary entries).

    Idempotent via ``ON CONFLICT DO NOTHING`` on the unique constraint
    ``(strongs_id, source_name)``.
    """

    @property
    def name(self) -> str:
        return 'lexicon/dodson'

    @property
    def description(self) -> str:
        return 'Dodson Greek Lexicon (NT Greek vocabulary, ~5408 entries)'

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """Execute the Dodson lexicon import.

        Args:
            source_path: Path to ``dodson.csv`` or its parent directory.
                         Defaults to ``sourceMaterials/Dodson-Greek-Lexicon/dodson.csv``.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db
        from modules.bible_study.models import LexiconEntry

        result = ImportResult()
        src_file = source_path or _DEFAULT_SOURCE_FILE
        # Accept a directory — look for dodson.csv inside it
        if src_file.is_dir():
            src_file = src_file / 'dodson.csv'

        if not src_file.exists():
            result.errors.append(f'File not found: {src_file}')
            return result

        batch: list[dict] = []

        with open(src_file, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                # Column name from actual file: "Strong's"
                strongs_id = _parse_strongs_id(
                    row.get("Strong's") or row.get('strongs') or ''
                )
                if strongs_id is None:
                    result.skipped += 1
                    continue

                # Prefer the longer definition; fall back to brief
                definition = (
                    (row.get('English Definition (longer)') or '').strip()
                    or (row.get('English Definition (brief)') or '').strip()
                    or (row.get('definition') or '').strip()
                    or (row.get('short_definition') or '').strip()
                )
                if not definition:
                    result.skipped += 1
                    continue

                batch.append({
                    'strongs_id':  strongs_id,
                    'source_name': 'Dodson',
                    'language':    'GRK',
                    'entry_text':  definition[:4000],
                })

                if len(batch) >= BATCH_SIZE:
                    result.inserted += _flush_batch(db, batch, dry_run)
                    if dry_run:
                        result.skipped += len(batch)
                    batch = []

        if batch:
            result.inserted += _flush_batch(db, batch, dry_run)
            if dry_run:
                result.skipped += len(batch)

        return result


def _flush_batch(db, batch: list, dry_run: bool) -> int:
    """Insert a batch of lexicon_entry rows with ON CONFLICT DO NOTHING.

    Falls back to SQLite-compatible INSERT OR IGNORE when PostgreSQL dialect
    is unavailable (e.g. during unit tests using SQLite in-memory).

    Args:
        db:      Flask-SQLAlchemy ``db`` object.
        batch:   List of column-value dicts.
        dry_run: When True, skip all DB writes and return 0.

    Returns:
        Number of rows inserted (0 in dry-run mode).
    """
    if dry_run:
        return 0
    dialect = db.engine.dialect.name
    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        from modules.bible_study.models import LexiconEntry
        stmt = (
            pg_insert(LexiconEntry.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
    else:
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        from modules.bible_study.models import LexiconEntry
        stmt = (
            sqlite_insert(LexiconEntry.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
    proxy = db.session.execute(stmt)
    db.session.commit()
    return proxy.rowcount if proxy.rowcount >= 0 else len(batch)
