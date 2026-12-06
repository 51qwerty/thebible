"""Macula-Greek lexicon entry importer.

Populates lexicon_entry rows (source_name='Macula-Greek') with one row per
unique Strong's number found in the Macula-Greek Nestle1904 syntax-tree node
files.

Source: sourceMaterials/macula-greek/Nestle1904/nodes/*.xml
Element: <Node> leaf elements (those with xml:id, StrongNumber, Gloss)
Key attributes:
  - StrongNumber : bare positive integer (e.g. "976") → negate for Greek DB convention
  - Gloss        : English gloss phrase (e.g. "[The] book")
  - UnicodeLemma : Greek lemma form

Each unique Strong's ID produces exactly one row.  If multiple tokens share
the same ID, the first-seen Gloss is used.
"""
import glob
import logging
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_XML_NS = 'http://www.w3.org/XML/1998/namespace'
_DEFAULT_SOURCE_DIR = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'macula-greek' / 'Nestle1904' / 'nodes'
)


class MaculaGreekLexImporter(BaseImporter):
    """Insert Macula-Greek gloss entries into lexicon_entry (source_name='Macula-Greek')."""

    @property
    def name(self) -> str:
        return 'lexicon/macula_greek_lex'

    @property
    def description(self) -> str:
        return 'Macula-Greek Nestle1904 syntax nodes — Greek lexicon entries (one per Strong\'s ID)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """Execute the Macula-Greek lexicon import.

        Args:
            source_path: Directory containing Macula-Greek ``*.xml`` node files,
                         or any path — falls back to ``_DEFAULT_SOURCE_DIR`` if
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

        xml_files = sorted(src_dir.glob('*.xml'))
        if not xml_files:
            result.errors.append(f'No .xml files found in: {src_dir}')
            return result

        # Pass 1: scan all XML files and collect gloss + lemma per unique Strong's ID
        # Use negative integers for Greek (positive = Hebrew convention)
        gloss_by_strongs: dict[int, str] = {}
        lemma_by_strongs: dict[int, str] = {}

        for xml_path in xml_files:
            try:
                tree = ET.parse(str(xml_path))
            except (OSError, ET.ParseError) as exc:
                logger.warning('Skipping malformed XML %s: %s', xml_path.name, exc)
                continue

            for node in tree.getroot().iter('Node'):
                raw_strong = node.get('StrongNumber', '').strip()
                if not raw_strong:
                    continue
                try:
                    strongs_id = -int(raw_strong)
                except ValueError:
                    continue
                if strongs_id == 0:
                    continue

                if strongs_id not in gloss_by_strongs:
                    gloss = node.get('Gloss', '').strip()
                    lemma = node.get('UnicodeLemma', '').strip()
                    if gloss:
                        gloss_by_strongs[strongs_id] = gloss
                    if lemma:
                        lemma_by_strongs[strongs_id] = lemma

        if not gloss_by_strongs:
            logger.warning('No Macula-Greek entries found in %s', src_dir)
            result.errors.append(f'No entries extracted from {src_dir}')
            return result

        # Pass 2: look up BibleStrongs entries and build lexicon_entry rows
        strongs_map = {
            s.strongs_id: s
            for s in BibleStrongs.query.filter(BibleStrongs.strongs_id < 0).all()
        }

        batch: list[dict] = []
        for strongs_id, gloss in gloss_by_strongs.items():
            s = strongs_map.get(strongs_id)

            # Build entry_text from gloss + optional BibleStrongs definition
            lemma = lemma_by_strongs.get(strongs_id, '')
            definition = ''
            if s is not None:
                definition = (
                    getattr(s, 'strongs_def', None)
                    or getattr(s, 'definition', None)
                    or ''
                )

            parts = []
            if lemma:
                parts.append(f'Lemma: {lemma}')
            parts.append(f'Gloss: {gloss}')
            if definition:
                parts.append(f'Definition: {definition}')
            entry_text = '\n'.join(parts)

            batch.append({
                'strongs_id':  strongs_id,
                'source_name': 'Macula-Greek',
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
