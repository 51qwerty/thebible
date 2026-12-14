"""Levinsohn Greek Discourse Features importer.

Populates the ``discourse_feature`` table.  Each XML file in the
``LGNTDF/`` folder represents one discourse feature category (e.g.
*Historical Present*, *Focus+*).  Every ``<reference>`` element within
a file is one annotation anchored to a verse (or sub-verse word range)
in the Greek NT.

Source layout::

    sourceMaterials/Levinsohn/LGNTDF/Historical_Present.xml
    sourceMaterials/Levinsohn/LGNTDF/Focus+.xml
    ... (33 files total)

``osisRef`` format examples:

* Single word:  ``Matt.2.13!7``
* Word range:   ``Matt.5.36!10-Matt.5.36!11``
* Verse range:  ``Matt.5.4-Matt.5.5``  (rare)

Only the **book**, **chapter**, and **verse** components are stored; the
word-position suffix (``!N``) is discarded.  When the osisRef spans two
verses the lower verse is ``verse_start`` and the higher is ``verse_end``.

The ``feature`` column is taken from the ``<name>`` element in each
file's ``<header>`` block (e.g. ``"Historical Present"``).

``BibleBook`` lookup uses the ``abbreviation`` column, which already
matches the Levinsohn OSIS book prefixes (``Matt``, ``Mark``, …,
``Rev``).
"""
import logging
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_DEFAULT_SOURCE_DIR = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'Levinsohn' / 'LGNTDF'
)

# Regex to extract Book.Chapter.Verse from an osisRef component
# (strips word-position suffix like !7)
_OSIS_PAT = re.compile(r'^(?P<book>[^.]+)\.(?P<ch>\d+)\.(?P<vs>\d+)')


def _parse_osis_ref(osis_ref: str) -> tuple[str, int, int, int | None] | None:
    """Parse an osisRef into (book_abbr, chapter, verse_start, verse_end).

    Handles:
    - ``Matt.2.13!7``          → ('Matt', 2, 13, None)
    - ``Matt.5.36!10-Matt.5.36!11`` → ('Matt', 5, 36, None)  # same verse
    - ``Matt.5.4-Matt.5.5``   → ('Matt', 5, 4, 5)

    Returns ``None`` for malformed refs.
    """
    # Split on '-' that begins a new book segment (not part of a word-pos range)
    parts = osis_ref.split('-')
    m0 = _OSIS_PAT.match(parts[0])
    if not m0:
        return None
    book = m0.group('book')
    ch = int(m0.group('ch'))
    vs_start = int(m0.group('vs'))
    vs_end: int | None = None

    if len(parts) == 2:
        m1 = _OSIS_PAT.match(parts[1])
        if m1 and m1.group('book') == book and int(m1.group('ch')) == ch:
            vs2 = int(m1.group('vs'))
            if vs2 != vs_start:
                vs_end = vs2

    return book, ch, vs_start, vs_end


def _parse_feature_file(xml_path: Path) -> tuple[str, list[tuple[str, int, int, int | None]]]:
    """Parse one LGNTDF XML file and return (feature_name, [(book, ch, vs, vs_end), ...])."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    # Feature name from <header><name>; fall back to file stem
    feature_name = (root.findtext('.//name') or xml_path.stem).strip()

    rows: list[tuple[str, int, int, int | None]] = []
    for ref in root.findall('.//reference'):
        osis_ref = (ref.get('osisRef') or '').strip()
        if not osis_ref:
            continue
        parsed = _parse_osis_ref(osis_ref)
        if parsed is None:
            logger.debug('Skipping unparseable osisRef: %s in %s', osis_ref, xml_path.name)
            continue
        rows.append(parsed)

    return feature_name, rows


class LevinsohnImporter(BaseImporter):
    """Import Levinsohn Greek Discourse Features into ``discourse_feature``.

    Reads all 33 XML files from ``sourceMaterials/Levinsohn/LGNTDF/`` and
    inserts one row per ``<reference>`` element, keyed to the matching
    ``BibleBook`` via its ``abbreviation`` column.

    Idempotent: uses ``ON CONFLICT DO NOTHING`` on the composite index
    ``(book_id, chapter, verse_start, feature, source_name)`` when running
    against PostgreSQL; falls back to ORM-level duplicate skipping for
    SQLite (tests).
    """

    @property
    def name(self) -> str:
        return 'lexicon/levinsohn'

    @property
    def description(self) -> str:
        return 'Levinsohn Greek Discourse Features (33 NT feature categories, ~52k annotations)'

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """Execute the Levinsohn discourse features import.

        Args:
            source_path: Path to the ``LGNTDF/`` directory, or a parent
                         directory that contains it.  Defaults to
                         ``sourceMaterials/Levinsohn/LGNTDF/``.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db
        from modules.bible_study.models import BibleBook, DiscourseFeature

        result = ImportResult()

        # Resolve source directory
        src_dir = source_path if source_path and source_path.is_dir() else _DEFAULT_SOURCE_DIR
        # If caller passed the parent (e.g. sourceMaterials/Levinsohn/), descend
        if src_dir.is_dir() and not list(src_dir.glob('*.xml')):
            candidate = src_dir / 'LGNTDF'
            if candidate.is_dir():
                src_dir = candidate

        xml_files = sorted(src_dir.glob('*.xml')) if src_dir.is_dir() else []
        if not xml_files:
            result.errors.append(
                f'No XML files found in: {src_dir}. '
                'Run the Levinsohn download step first.'
            )
            return result

        # Build book abbreviation → id lookup
        books: dict[str, int] = {
            b.abbreviation: b.id
            for b in BibleBook.query.all()
            if b.abbreviation
        }

        batch: list[dict] = []

        for xml_path in xml_files:
            try:
                feature_name, rows = _parse_feature_file(xml_path)
            except ET.ParseError as exc:
                result.errors.append(f'XML parse error in {xml_path.name}: {exc}')
                continue

            for book_abbr, chapter, verse_start, verse_end in rows:
                book_id = books.get(book_abbr)
                if not book_id:
                    result.skipped += 1
                    continue

                batch.append({
                    'book_id':     book_id,
                    'chapter':     chapter,
                    'verse_start': verse_start,
                    'verse_end':   verse_end,
                    'feature':     feature_name[:2000],
                    'source_name': 'Levinsohn',
                })

                if len(batch) >= self.BATCH_SIZE:
                    result.inserted += _flush_batch(db, batch, dry_run)
                    if dry_run:
                        result.skipped += len(batch)
                    batch = []

        if batch:
            result.inserted += _flush_batch(db, batch, dry_run)
            if dry_run:
                result.skipped += len(batch)

        return result


def _flush_batch(db, batch: list[dict], dry_run: bool) -> int:
    """Insert a batch of discourse_feature rows with ON CONFLICT DO NOTHING.

    Falls back to SQLite-compatible ``INSERT OR IGNORE`` when PostgreSQL
    dialect is unavailable (e.g. unit tests using SQLite in-memory).

    Args:
        db:      Flask-SQLAlchemy ``db`` object.
        batch:   List of column-value dicts.
        dry_run: When ``True``, skip all DB writes and return 0.

    Returns:
        Number of rows inserted (0 in dry-run mode).
    """
    if dry_run:
        return 0

    from modules.bible_study.models import DiscourseFeature

    dialect = db.engine.dialect.name
    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = (
            pg_insert(DiscourseFeature.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
    else:
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        stmt = (
            sqlite_insert(DiscourseFeature.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )

    proxy = db.session.execute(stmt)
    db.session.commit()
    return proxy.rowcount if proxy.rowcount >= 0 else len(batch)
