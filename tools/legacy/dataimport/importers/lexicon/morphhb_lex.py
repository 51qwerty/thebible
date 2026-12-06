"""morphhb lexical entry importer.

Populates lexicon_entry rows (source_name='morphhb') with one row per unique
Strong's number found in the morphhb WLC XML, recording morphological parse
codes encountered for that lexeme.

Unlike morphhb_hebrew.py (which populates original_word_alignment per token),
this importer produces one entry per Strong's ID — a summary of the morphological
forms attested in the corpus.

Source: sourceMaterials/morphhb/wlc/*.xml  (already available from Phase 1)
"""
import logging
import sys
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult
from scripts.dataimport.importers.morphhb_hebrew import _parse_lemma

logger = logging.getLogger(__name__)

_OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'
_DEFAULT_SOURCE_DIR = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'morphhb' / 'wlc'
)


class MorphhbLexImporter(BaseImporter):
    """Insert morphhb morphological summary entries into lexicon_entry."""

    @property
    def name(self) -> str:
        return 'lexicon/morphhb_lex'

    @property
    def description(self) -> str:
        return 'morphhb WLC Hebrew OT — morphological lexicon entries (one per Strong\'s ID)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """Execute the morphhb lexicon import.

        Args:
            source_path: Directory containing morphhb WLC ``.xml`` files, or
                         any path — falls back to ``_DEFAULT_SOURCE_DIR`` if
                         the given path is not a directory with ``.xml`` files.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db
        from modules.bible_study.models import BibleStrongs

        result = ImportResult()

        # Resolve source directory
        src_dir = source_path
        if not src_dir.is_dir() or not list(src_dir.glob('*.xml')):
            src_dir = _DEFAULT_SOURCE_DIR

        if not src_dir.exists():
            result.errors.append(f'Source dir missing: {src_dir}')
            return result

        tag_w = f'{{{_OSIS_NS}}}w'
        morph_by_strongs: dict[int, set] = defaultdict(set)

        # Pass 1: scan all XML files and collect morph codes per Strong's ID
        for xml_path in sorted(src_dir.glob('*.xml')):
            try:
                tree = ET.parse(str(xml_path))
            except ET.ParseError as exc:
                logger.warning('Skipping malformed XML %s: %s', xml_path.name, exc)
                continue
            for w in tree.getroot().iter(tag_w):
                sid = _parse_lemma(w.get('lemma', ''))
                if sid is None:
                    continue
                morph = w.get('morph', '').strip()
                if morph:
                    morph_by_strongs[sid].add(morph)

        if not morph_by_strongs:
            logger.warning('No Strong\'s IDs found in %s', src_dir)
            return result

        # Pass 2: look up BibleStrongs entries and build lexicon_entry rows
        # Bulk-load all Hebrew BibleStrongs to avoid N+1 queries
        strongs_map = {
            s.strongs_id: s
            for s in BibleStrongs.query.filter(BibleStrongs.strongs_id > 0).all()
        }

        batch: list[dict] = []
        for strongs_id, morph_codes in morph_by_strongs.items():
            s = strongs_map.get(strongs_id)
            if s is None:
                result.skipped += 1
                continue

            # Use whichever definition field is populated
            definition = (
                getattr(s, 'strongs_def', None)
                or getattr(s, 'definition', None)
                or ''
            )
            entry_text = (
                f'Word: {s.word or ""}\n'
                f'Transliteration: {s.transliteration or ""}\n'
                f'Morphological forms: {", ".join(sorted(morph_codes))}\n'
                f'Definition: {definition}'
            ).strip()

            batch.append({
                'strongs_id':  strongs_id,
                'source_name': 'morphhb',
                'language':    'HEB',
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
