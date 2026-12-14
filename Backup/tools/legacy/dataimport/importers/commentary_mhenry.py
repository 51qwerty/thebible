"""
Matthew Henry Commentary Importer — Layer 2 (MH-specific).

Walks sourceMaterials/mhenry-complete/, parses each Markdown file via
CommentaryMarkdownParser, and bulk-inserts Commentary rows into the DB.

Idempotent: skips rows where (source_id, book_id, chapter, verse_start, section_title) already exists.
"""

from __future__ import annotations

import logging
from pathlib import Path

from scripts.dataimport.base import BaseImporter, ImportResult
from scripts.dataimport.parsers.commentary_markdown_parser import (
    CommentaryMarkdownParser, CommentarySection,
)

logger = logging.getLogger(__name__)

BOOK_SLUG_MAP: dict[str, str] = {
    'genesis':         'Genesis',
    'exodus':          'Exodus',
    'leviticus':       'Leviticus',
    'numbers':         'Numbers',
    'deuteronomy':     'Deuteronomy',
    'joshua':          'Joshua',
    'judges':          'Judges',
    'ruth':            'Ruth',
    '1-samuel':        '1 Samuel',
    '2-samuel':        '2 Samuel',
    '1-kings':         '1 Kings',
    '2-kings':         '2 Kings',
    '1-chronicles':    '1 Chronicles',
    '2-chronicles':    '2 Chronicles',
    'ezra':            'Ezra',
    'nehemiah':        'Nehemiah',
    'esther':          'Esther',
    'job':             'Job',
    'psalms':          'Psalms',
    'proverbs':        'Proverbs',
    'ecclesiastes':    'Ecclesiastes',
    'song-of-solomon': 'Song of Solomon',
    'isaiah':          'Isaiah',
    'jeremiah':        'Jeremiah',
    'lamentations':    'Lamentations',
    'ezekiel':         'Ezekiel',
    'daniel':          'Daniel',
    'hosea':           'Hosea',
    'joel':            'Joel',
    'amos':            'Amos',
    'obadiah':         'Obadiah',
    'jonah':           'Jonah',
    'micah':           'Micah',
    'nahum':           'Nahum',
    'habakkuk':        'Habakkuk',
    'zephaniah':       'Zephaniah',
    'haggai':          'Haggai',
    'zechariah':       'Zechariah',
    'malachi':         'Malachi',
    'matthew':         'Matthew',
    'mark':            'Mark',
    'luke':            'Luke',
    'john':            'John',
    'acts':            'Acts',
    'romans':          'Romans',
    '1-corinthians':   '1 Corinthians',
    '2-corinthians':   '2 Corinthians',
    'galatians':       'Galatians',
    'ephesians':       'Ephesians',
    'philippians':     'Philippians',
    'colossians':      'Colossians',
    '1-thessalonians': '1 Thessalonians',
    '2-thessalonians': '2 Thessalonians',
    '1-timothy':       '1 Timothy',
    '2-timothy':       '2 Timothy',
    'titus':           'Titus',
    'philemon':        'Philemon',
    'hebrews':         'Hebrews',
    'james':           'James',
    '1-peter':         '1 Peter',
    '2-peter':         '2 Peter',
    '1-john':          '1 John',
    '2-john':          '2 John',
    '3-john':          '3 John',
    'jude':            'Jude',
    'revelation':      'Revelation',
}


class MHenryCommentaryImporter(BaseImporter):
    """
    Layer 2: Matthew Henry Complete Commentary importer.

    source_path should be the directory: sourceMaterials/mhenry-complete/
    """

    SLUG    = 'matthew_henry'
    AUTHOR  = 'Matthew Henry'
    PUB_YEAR = 1710

    @property
    def name(self) -> str:
        return 'commentary_mhenry'

    @property
    def description(self) -> str:
        return 'Matthew Henry Complete Commentary (Markdown source)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """
        Walk source_path directory, parse all .md files, insert Commentary rows.

        Args:
            source_path: Path to the mhenry-complete/ directory.
            dry_run: Parse without writing to DB.
        """
        from extensions import db
        from modules.bible_study.models import (
            BibleBook, Commentary, CommentarySource,
        )

        result = ImportResult()
        parser = CommentaryMarkdownParser()

        # Resolve or create the commentary_source row
        source_obj = CommentarySource.query.filter_by(slug=self.SLUG).first()
        if not source_obj:
            source_obj = CommentarySource(
                slug=self.SLUG,
                display_name='Matthew Henry Complete Commentary',
                author=self.AUTHOR,
                pub_year=self.PUB_YEAR,
                license='public_domain',
                content_format='plaintext',
            )
            if not dry_run:
                db.session.add(source_obj)
                db.session.commit()
            logger.info("Created commentary_source row for matthew_henry")

        # Build book name → id cache
        book_cache: dict[str, int] = {
            b.name: b.id for b in BibleBook.query.all()
        }
        if not book_cache:
            raise ValueError(
                "BibleBook table is empty. Run 'python scripts/import_bibles.py --all' first."
            )

        # Walk all .md files
        source_dir = Path(source_path)
        md_files = sorted(source_dir.rglob('chapter-*.md'))
        if not md_files:
            logger.warning(f"No chapter-*.md files found in {source_dir}")
            return result

        batch: list[Commentary] = []

        for md_path in md_files:
            try:
                chapter_data = parser.parse_file(md_path)
            except Exception as exc:
                logger.warning(f"Parse error {md_path}: {exc}")
                result.errors.append(f"{md_path}: {exc}")
                continue

            book_name = BOOK_SLUG_MAP.get(chapter_data.book_slug)
            if not book_name:
                logger.warning(f"Unknown book slug: {chapter_data.book_slug!r} ({md_path})")
                result.errors.append(f"Unknown slug: {chapter_data.book_slug}")
                continue

            book_id = book_cache.get(book_name)
            if not book_id:
                logger.warning(f"Book not in DB: {book_name!r}")
                result.errors.append(f"Book not in DB: {book_name}")
                continue

            for section in chapter_data.sections:
                # In dry_run mode, source_obj may not have an id yet (not committed).
                # Skip the DB existence check and count as skipped.
                if dry_run or source_obj.id is None:
                    result.skipped += 1
                    continue

                # Idempotency check
                exists = Commentary.query.filter_by(
                    source_id=source_obj.id,
                    book_id=book_id,
                    chapter=chapter_data.chapter,
                    verse_start=section.verse_start,
                    section_title=section.section_title,
                ).first()
                if exists:
                    result.skipped += 1
                    continue

                row = Commentary(
                    source_id=source_obj.id,
                    book_id=book_id,
                    chapter=chapter_data.chapter,
                    verse_start=section.verse_start,
                    verse_end=section.verse_end,
                    section_title=section.section_title,
                    content=section.content,
                    # Legacy columns — keep populated for any old code paths
                    author=self.AUTHOR,
                    source=self.SLUG,
                    pub_year=self.PUB_YEAR,
                    is_public_domain=True,
                )
                batch.append(row)

                if len(batch) >= self.BATCH_SIZE:
                    db.session.add_all(batch)
                    db.session.commit()
                    result.inserted += len(batch)
                    batch = []

        if batch and not dry_run:
            db.session.add_all(batch)
            db.session.commit()
            result.inserted += len(batch)

        return result
