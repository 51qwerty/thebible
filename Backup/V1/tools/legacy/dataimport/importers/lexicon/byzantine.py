"""Byzantine Majority Text lexicon entry importer.

Populates lexicon_entry rows (source_name='Byzantine') with one row per
unique Strong's number found in the Byzantine Textform CSV files.

Source: sourceMaterials/Byzantine/strongs/*.csv
        Downloaded from: byztxt/byzantine-majority-text (GitHub)
        Path: csv-unicode/strongs/with-parsing/<BOOK>.csv

CSV format (comma-delimited, three columns):
    chapter, verse, text

The ``text`` column contains the full verse as space-delimited triplets:
    <greek_word> <strongs_number> {<morph_code>} <greek_word> ...

Example row (MAT 1:1):
    1,1,"βιβλος 976 {N-NSF} γενεσεως 1078 {N-GSF} ..."

Strong's IDs are stored as negative integers (NT Greek convention).
One lexicon_entry row per unique Strong's ID across all 27 NT books.
"""
import csv
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_DEFAULT_SOURCE_DIR = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'Byzantine' / 'strongs'
)

_SOURCE_NAME = 'Byzantine'

# Match a token triplet: word + strong_number + {morph}
# Example: "βιβλος 976 {N-NSF}"
_TOKEN_RE = re.compile(r'(\S+)\s+(\d+)\s+\{([^}]+)\}')


def _parse_strongs_id(raw: str) -> Optional[int]:
    """Convert a bare numeric Strong's ID to a negative integer (Greek convention).

    Args:
        raw: String such as ``'976'``.

    Returns:
        Negative integer, or ``None`` for empty / non-numeric input.
    """
    raw = raw.strip()
    if not raw:
        return None
    try:
        val = int(raw)
    except ValueError:
        return None
    if val <= 0:
        return None
    return -val


class ByzantineImporter(BaseImporter):
    """Import Byzantine Majority Text data into lexicon_entry (source_name='Byzantine').

    Source directory: ``sourceMaterials/Byzantine/strongs/``
    Contains 27 per-book CSV files (one per NT book) in the format:
        chapter, verse, text
    where ``text`` is a verse string of ``word N {morph}`` triplets.

    One lexicon_entry row per unique Strong's ID.  Entry text records the
    Greek word form and a sample of attested morphological parse codes.

    Idempotent via ``ON CONFLICT DO NOTHING`` on the unique constraint
    ``(strongs_id, source_name)``.
    """

    @property
    def name(self) -> str:
        return 'lexicon/byzantine'

    @property
    def description(self) -> str:
        return 'Byzantine Majority Text — Greek lexicon entries (one per Strong\'s ID)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """Execute the Byzantine lexicon import.

        Args:
            source_path: Directory containing per-book ``*.csv`` files, or
                         any path — falls back to ``_DEFAULT_SOURCE_DIR`` if
                         the given path is not a directory with ``.csv`` files.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db

        result = ImportResult()

        # Resolve source directory
        src_dir = source_path
        if not src_dir.is_dir() or not list(src_dir.glob('*.csv')):
            src_dir = _DEFAULT_SOURCE_DIR

        if not src_dir.exists():
            result.errors.append(f'Source dir missing: {src_dir}')
            return result

        csv_files = sorted(src_dir.glob('*.csv'))
        if not csv_files:
            result.errors.append(f'No .csv files found in: {src_dir}')
            return result

        # Pass 1: scan all CSV files and collect word + morph codes per Strong's ID
        word_by_strongs: dict[int, str] = {}
        morph_by_strongs: dict[int, set] = defaultdict(set)

        for csv_path in csv_files:
            try:
                with open(csv_path, newline='', encoding='utf-8') as fh:
                    reader = csv.DictReader(fh)
                    for row in reader:
                        verse_text = (row.get('text') or '').strip()
                        if not verse_text:
                            continue
                        for m in _TOKEN_RE.finditer(verse_text):
                            greek_word = m.group(1)
                            strongs_id = _parse_strongs_id(m.group(2))
                            morph = m.group(3).strip()
                            if strongs_id is None:
                                continue
                            if strongs_id not in word_by_strongs:
                                word_by_strongs[strongs_id] = greek_word
                            if morph:
                                morph_by_strongs[strongs_id].add(morph)
            except (OSError, csv.Error) as exc:
                logger.warning('Skipping %s: %s', csv_path.name, exc)
                result.errors.append(f'CSV read error ({csv_path.name}): {exc}')
                continue

        if not word_by_strongs:
            result.errors.append('No Strong\'s data found in CSV files')
            return result

        # Build lexicon_entry rows (no BibleStrongs join needed; data is self-contained)
        all_ids = set(word_by_strongs.keys()) | set(morph_by_strongs.keys())

        batch: list[dict] = []
        for strongs_id in all_ids:
            word = word_by_strongs.get(strongs_id, '')
            morph_codes = morph_by_strongs.get(strongs_id, set())

            parts = []
            if word:
                parts.append(f'Word: {word}')
            if morph_codes:
                parts.append(f'Morphological forms: {", ".join(sorted(morph_codes))}')
            entry_text = '\n'.join(parts)

            if not entry_text:
                result.skipped += 1
                continue

            batch.append({
                'strongs_id':  strongs_id,
                'source_name': _SOURCE_NAME,
                'language':    'GRK',
                'entry_text':  entry_text[:4000],
            })

            if len(batch) >= self.BATCH_SIZE:
                inserted = _flush_batch(db, batch, dry_run)
                if dry_run:
                    result.skipped += len(batch)
                else:
                    result.inserted += inserted
                batch = []

        if batch:
            inserted = _flush_batch(db, batch, dry_run)
            if dry_run:
                result.skipped += len(batch)
            else:
                result.inserted += inserted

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
