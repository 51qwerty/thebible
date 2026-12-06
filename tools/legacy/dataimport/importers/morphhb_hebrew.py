"""morphhb Hebrew OT alignment importer.

Populates ``original_word_alignment`` from the Westminster Leningrad Codex
XML files in ``sourceMaterials/morphhb/wlc/``.  Each file is one OT book
in OSIS XML format.  Word elements carry a ``lemma`` attribute encoding the
Strong's number (with optional prefix tokens and letter qualifiers).

Gloss is derived from the in-DB BibleStrongs entry (first comma/semicolon-
delimited phrase) since morphhb XML contains no English glosses.

Idempotent: skips rows that already exist via ON CONFLICT DO NOTHING.

OSIS namespace: ``http://www.bibletechnologies.net/2003/OSIS/namespace``

Morphhb book file stems match ``BibleBook.abbreviation`` directly
(e.g. ``Gen.xml`` → abbreviation='Gen').

Usage::

    from pathlib import Path
    from scripts.dataimport.importers.morphhb_hebrew import MorphhbHebrewImporter

    importer = MorphhbHebrewImporter()
    result = importer.run(
        Path('sourceMaterials/morphhb/wlc'),
        dry_run=False,
    )
    print(result)   # inserted=..., skipped=..., errors=[]
"""
import logging
import re
import sys
from pathlib import Path
from typing import Iterator, Optional, Tuple
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

_OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'

# Default source directory (project-relative)
_DEFAULT_SOURCE_DIR = (
    Path(__file__).parent.parent.parent.parent
    / 'sourceMaterials' / 'morphhb' / 'wlc'
)


def _parse_lemma(lemma_str: str) -> Optional[int]:
    """Extract the Strong's integer from a morphhb lemma attribute.

    Handles:
    - Bare numbers: ``'430'`` → 430
    - Prefix tokens separated by ``/``: ``'b/7225'`` → 7225,
      ``'c/d/776'`` → 776
    - Trailing letter qualifiers with space: ``'1254 a'`` → 1254
    - Trailing letter qualifiers without space: ``'8074b'`` → 8074

    Returns:
        Positive integer Strong's ID, or ``None`` if the lemma cannot be
        parsed to a valid integer.
    """
    if not lemma_str:
        return None
    # Take the last slash-separated segment (strips all prefix tokens)
    part = lemma_str.rsplit('/', 1)[-1].strip()
    # Strip trailing ` a` / ` b` qualifier (letter after whitespace)
    part = re.sub(r'\s+[a-zA-Z]$', '', part)
    # Strip trailing attached letter qualifier (e.g. '8074b' → '8074')
    part = re.sub(r'[a-zA-Z]+$', '', part).strip()
    # Strip trailing '+' suffix used on proper-noun Strong's numbers (e.g. '1008+' = H1008)
    part = part.rstrip('+')
    if not part or not part.isdigit():
        return None
    return int(part)


def _short_gloss(text: str) -> str:
    """Extract a short English gloss from a BibleStrongs definition string.

    Takes the text before the first comma or semicolon, strips parenthetical
    phrases, and truncates to 50 characters.

    Args:
        text: Raw definition string (e.g. ``'beginning, chiefest, first'``).

    Returns:
        Short gloss string (≤ 50 chars), or ``''`` for empty input.
    """
    if not text:
        return ''
    phrase = re.split(r'[,;]', text)[0]
    phrase = re.sub(r'\(.*?\)', '', phrase).strip()
    return phrase[:50]


def _iter_verse_words(
    xml_path: Path,
) -> Iterator[Tuple[str, int, int, int, int, str]]:
    """Yield ``(osis_book, chapter, verse, position, strongs_id, raw_text)`` tuples.

    Parses one morphhb WLC OSIS XML file and yields one tuple per ``<w>``
    element whose ``lemma`` attribute resolves to a positive integer.

    Position is 1-based within the verse (document order of ``<w>`` elements,
    including those whose lemma cannot be parsed — position counter always
    increments).  Skips ``<w>`` elements with unparseable lemmas.

    Args:
        xml_path: Absolute path to a morphhb OSIS XML file.

    Yields:
        ``(osis_book, chapter, verse, position, strongs_id, raw_text)``
    """
    try:
        tree = ET.parse(str(xml_path))
    except ET.ParseError as exc:
        logger.warning('Skipping malformed XML %s: %s', xml_path.name, exc)
        return  # empty generator — caller sees no words for this file
    root = tree.getroot()
    tag_verse = f'{{{_OSIS_NS}}}verse'
    tag_w = f'{{{_OSIS_NS}}}w'

    for verse_el in root.iter(tag_verse):
        osis_id = verse_el.get('osisID', '')
        parts = osis_id.split('.')
        if len(parts) != 3:
            continue
        osis_book = parts[0]
        try:
            chapter = int(parts[1])
            verse = int(parts[2])
        except ValueError:
            continue

        pos = 1
        for w_el in verse_el.iter(tag_w):
            lemma_str = w_el.get('lemma', '')
            strongs_id = _parse_lemma(lemma_str)
            if strongs_id is None:
                pos += 1
                continue
            raw_text = (w_el.text or '').replace('/', '').strip()
            yield osis_book, chapter, verse, pos, strongs_id, raw_text
            pos += 1


def _flush_batch(db, OriginalWordAlignment, batch: list, dry_run: bool) -> int:
    """Insert a batch of alignment rows with ON CONFLICT DO NOTHING.

    Falls back to SQLite-compatible INSERT OR IGNORE when PostgreSQL dialect
    is unavailable (e.g. during unit tests using SQLite in-memory).

    Args:
        db:                    Flask-SQLAlchemy ``db`` object.
        OriginalWordAlignment: ORM model class.
        batch:                 List of column-value dicts.
        dry_run:               When True, skip all DB writes and return 0.

    Returns:
        Number of rows inserted (0 in dry-run mode).
    """
    if dry_run:
        return 0
    dialect = db.engine.dialect.name
    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = (
            pg_insert(OriginalWordAlignment.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
    else:
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        stmt = (
            sqlite_insert(OriginalWordAlignment.__table__)
            .values(batch)
            .on_conflict_do_nothing()
        )
    proxy = db.session.execute(stmt)
    db.session.commit()
    return proxy.rowcount if proxy.rowcount >= 0 else len(batch)


class MorphhbHebrewImporter(BaseImporter):
    """Import morphhb WLC Hebrew OT word alignment into ``original_word_alignment``.

    Each morphhb XML file covers one OT book.  The importer extracts every
    ``<w>`` element whose ``lemma`` resolves to a positive Strong's integer,
    looks up the English gloss from the in-DB ``BibleStrongs`` entry, and
    upserts a row into ``original_word_alignment``.

    Source directory: ``sourceMaterials/morphhb/wlc/`` (39 ``.xml`` files).

    Idempotent via PostgreSQL ``ON CONFLICT DO NOTHING`` on the unique
    constraint ``_owa_unique (book_id, chapter, verse, position, strongs_id)``.
    """

    BATCH_SIZE = 500

    @property
    def name(self) -> str:
        return 'morphhb_hebrew'

    @property
    def description(self) -> str:
        return (
            'Import morphhb WLC Hebrew OT word alignment into '
            'original_word_alignment (high-confidence OT source)'
        )

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """Execute the morphhb OT alignment import.

        Args:
            source_path: Directory containing morphhb WLC ``.xml`` files.
                         Pass the project root or the wlc directory; if the
                         path is not a directory containing ``*.xml`` files,
                         the importer falls back to ``_DEFAULT_SOURCE_DIR``.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        result = ImportResult()

        # Resolve the actual wlc directory: use source_path if it contains
        # *.xml files, otherwise fall back to the embedded default.
        wlc_dir = source_path
        if not wlc_dir.is_dir() or not list(wlc_dir.glob('*.xml')):
            wlc_dir = _DEFAULT_SOURCE_DIR

        if not wlc_dir.exists():
            msg = f'morphhb wlc directory not found: {wlc_dir}'
            logger.error(msg)
            result.errors.append(msg)
            return result

        xml_files = sorted(wlc_dir.glob('*.xml'))
        if not xml_files:
            logger.warning('No XML files in %s', wlc_dir)
            return result

        from extensions import db
        from modules.bible_study.models import BibleBook, BibleStrongs, OriginalWordAlignment

        # Build book abbreviation → id lookup (morphhb stems match BibleBook.abbreviation)
        books: dict[str, int] = {
            b.abbreviation: b.id
            for b in BibleBook.query.all()
            if b.abbreviation
        }

        # Build Strong's id → short gloss lookup from DB entries
        strongs_glosses: dict[int, str] = {}
        for s in BibleStrongs.query.filter(BibleStrongs.strongs_id > 0).all():
            raw_def = (
                getattr(s, 'strongs_def', None)
                or getattr(s, 'definition', None)
                or ''
            )
            gloss = _short_gloss(raw_def)
            if gloss:
                strongs_glosses[s.strongs_id] = gloss

        batch: list[dict] = []

        for xml_path in xml_files:
            osis_book_key = xml_path.stem          # e.g. 'Gen', 'Exod'
            book_id = books.get(osis_book_key)
            if book_id is None:
                logger.debug('No DB match for OSIS book %r', osis_book_key)
                result.skipped += 1
                continue

            word_iter = _iter_verse_words(xml_path)

            for osis_book, chapter, verse, pos, strongs_id, _text in word_iter:
                if not (1 <= strongs_id <= 32767):
                    result.skipped += 1
                    continue

                gloss = strongs_glosses.get(strongs_id, '')
                if not gloss:
                    result.skipped += 1
                    continue

                batch.append({
                    'book_id':    book_id,
                    'chapter':    chapter,
                    'verse':      verse,
                    'position':   pos,
                    'strongs_id': strongs_id,
                    'gloss':      gloss,
                })

                if len(batch) >= self.BATCH_SIZE:
                    result.inserted += _flush_batch(
                        db, OriginalWordAlignment, batch, dry_run
                    )
                    if dry_run:
                        result.skipped += len(batch)
                    batch = []

        if batch:
            result.inserted += _flush_batch(
                db, OriginalWordAlignment, batch, dry_run
            )
            if dry_run:
                result.skipped += len(batch)

        return result
