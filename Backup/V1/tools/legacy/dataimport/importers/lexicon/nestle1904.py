"""Nestle1904 lexicon entry importer.

Populates lexicon_entry rows (source_name='Nestle1904') with one row per
unique Strong's number found in the Nestle1904 morphological CSV file.

Source: sourceMaterials/Nestle1904/Nestle1904.csv
        Downloaded from: biblicalhumanities/Nestle1904 (GitHub) morph/Nestle1904.csv

CSV columns (tab-separated, with BOM):
    BCV      — book-chapter-verse reference (e.g. "Matt 1:1")
    text     — inflected Greek form
    func_morph  — morphological parsing code (functional)
    form_morph  — morphological parsing code (formal)
    strongs  — bare positive integer Strong's number (all Greek for NT)
    lemma    — Greek lemma
    normalized — normalized Greek form

Strong's IDs are stored as negative integers in the DB (convention:
positive = Hebrew, negative = Greek).

One entry per unique Strong's ID; morph codes collected and summarised
in entry_text alongside the lemma.
"""
import csv
import logging
import sys
from collections import defaultdict
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_DEFAULT_SOURCE_FILE = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'Nestle1904' / 'Nestle1904.csv'
)

_SOURCE_NAME = 'Nestle1904'


def _parse_strongs_id(raw: str) -> Optional[int]:
    """Convert a bare numeric Strong's ID to a negative integer (Greek convention).

    Args:
        raw: String such as ``'976'`` or ``'2316'``.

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


class Nestle1904Importer(BaseImporter):
    """Import Nestle1904 morphological data into lexicon_entry (source_name='Nestle1904').

    Source file: ``sourceMaterials/Nestle1904/Nestle1904.csv``
    (Tab-delimited, ~137 000 token rows, NT Greek text).

    One lexicon_entry row per unique Strong's ID.  Entry text records the
    lemma and a sample of attested morphological parse codes.

    Idempotent via ``ON CONFLICT DO NOTHING`` on the unique constraint
    ``(strongs_id, source_name)``.
    """

    @property
    def name(self) -> str:
        return 'lexicon/nestle1904'

    @property
    def description(self) -> str:
        return 'Nestle1904 NT Greek morphological CSV — lexicon entries (one per Strong\'s ID)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """Execute the Nestle1904 lexicon import.

        Args:
            source_path: Path to ``Nestle1904.csv`` or its parent directory.
                         Defaults to ``sourceMaterials/Nestle1904/Nestle1904.csv``.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db

        result = ImportResult()

        # Resolve source file
        src_file = source_path if source_path else _DEFAULT_SOURCE_FILE
        if src_file.is_dir():
            src_file = src_file / 'Nestle1904.csv'

        if not src_file.exists():
            result.errors.append(f'File not found: {src_file}')
            return result

        # Pass 1: scan CSV and collect lemma + morph codes per Strong's ID
        lemma_by_strongs: dict[int, str] = {}
        morph_by_strongs: dict[int, set] = defaultdict(set)

        try:
            with open(src_file, newline='', encoding='utf-8-sig') as fh:
                reader = csv.DictReader(fh, delimiter='\t')
                for row in reader:
                    raw_strong = (row.get('strongs') or '').strip()
                    if not raw_strong:
                        result.skipped += 1
                        continue
                    strongs_id = _parse_strongs_id(raw_strong)
                    if strongs_id is None:
                        result.skipped += 1
                        continue

                    if strongs_id not in lemma_by_strongs:
                        lemma = (row.get('lemma') or '').strip()
                        if lemma:
                            lemma_by_strongs[strongs_id] = lemma

                    morph = (row.get('func_morph') or '').strip()
                    if morph:
                        morph_by_strongs[strongs_id].add(morph)
        except (OSError, csv.Error) as exc:
            result.errors.append(f'CSV read error: {exc}')
            return result

        if not lemma_by_strongs and not morph_by_strongs:
            result.errors.append('No Strong\'s data found in CSV')
            return result

        # Collect all unique strongs IDs
        all_ids = set(lemma_by_strongs.keys()) | set(morph_by_strongs.keys())

        batch: list[dict] = []
        for strongs_id in all_ids:
            lemma = lemma_by_strongs.get(strongs_id, '')
            morph_codes = morph_by_strongs.get(strongs_id, set())

            parts = []
            if lemma:
                parts.append(f'Lemma: {lemma}')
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
