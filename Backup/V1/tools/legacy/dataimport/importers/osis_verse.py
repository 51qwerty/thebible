"""
OSIS XML Bible verse importer.

Reads a single OSIS XML file and populates bible_version + bible_verse tables.

Supported OSIS format::

    <osis xmlns='http://www.bibletechnologies.net/2003/OSIS/namespace'>
      <osisText osisIDWork='ASV' xml:lang='en'>
        <header><work><title>American Standard Version</title></work></header>
        <div type='book' osisID='Gen'>
          <chapter osisID='Gen.1'>
            <verse osisID='Gen.1.1'>In the beginning...</verse>
          </chapter>
        </div>
      </osisText>
    </osis>

Optional Strongs markup inside verse elements::

    <verse osisID='Matt.1.1'>
      <w lemma='strong:G976'>word</w> ...
    </verse>

When such markup is present, the version's ``has_strongs_native`` flag is
set to True. This importer does NOT write word-alignment rows; the
``tagged_osis`` importer is responsible for populating original-language
and translation word alignment tables.
"""

import logging
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'
_NS = {'o': OSIS_NS}

# Maps OSIS book abbreviations that differ from the abbreviations stored in bible_book.
# Applied to book_map at import time so no DB changes are needed for aliases.
OSIS_ABBR_ALIASES: dict[str, str] = {
    'Ez': 'Ezra',  # some OSIS files use Ez; DB stores 'Ezra'
}


def _tag(local: str) -> str:
    """Return Clark-notation qualified tag name."""
    return f'{{{OSIS_NS}}}{local}'


class OsisVerseImporter(BaseImporter):
    """
    Import Bible verses from a single OSIS XML file.

    Extracts version metadata from the <osisText> header and iterates all
    <verse osisID="Book.chapter.verse"> elements to populate bible_verse rows.

    Args (run kwargs):
        language_code: Override the xml:lang from the OSIS header.
        abbreviation:  Override the osisIDWork attribute.
        version_name:  Override the <title> element in the header.
    """

    BATCH_SIZE = 500

    @property
    def name(self) -> str:
        return 'osis_verse'

    @property
    def description(self) -> str:
        return 'Import Bible verses from a single OSIS XML file'

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Parse *source_path* and upsert BibleVersion + BibleVerse rows.

        Args:
            source_path: Path to a single OSIS XML file.
            dry_run: When True, parse and count without writing to the DB.
            **kwargs:
                abbreviation  (str) — override osisIDWork header value
                language_code (str) — override xml:lang header value
                version_name  (str) — override <title> header value

        Returns:
            ImportResult with inserted/skipped counts.

        Raises:
            FileNotFoundError: When source_path does not exist.
            ValueError: When the OSIS structure is missing <osisText>.
        """
        result = ImportResult()

        if not source_path.exists():
            raise FileNotFoundError(f"OSIS file not found: {source_path}")

        tree = ET.parse(str(source_path))
        root = tree.getroot()

        # ---------------------------------------------------------------
        # Locate <osisText>
        # ---------------------------------------------------------------
        osis_text_el = root.find(_tag('osisText'))
        if osis_text_el is None:
            raise ValueError(
                f"No <osisText> element found in {source_path}. "
                "Ensure this is a valid OSIS XML file."
            )

        # ---------------------------------------------------------------
        # Extract metadata from header (kwargs win over OSIS header)
        # ---------------------------------------------------------------
        abbreviation = (kwargs.get('abbreviation') or osis_text_el.get('osisIDWork', '')).upper()
        language_code = kwargs.get('language_code') or osis_text_el.get(
            '{http://www.w3.org/XML/1998/namespace}lang', 'en'
        )

        # Extract version name from <header>/<work>/<title>
        header_el = osis_text_el.find(_tag('header'))
        title_text = ''
        if header_el is not None:
            for work_el in header_el.findall(_tag('work')):
                title_el = work_el.find(_tag('title'))
                if title_el is not None and title_el.text:
                    title_text = title_el.text.strip()
                    break
        version_name = kwargs.get('version_name') or title_text or abbreviation

        # ---------------------------------------------------------------
        # Detect native Strongs markup in first <div type='book'>
        # ---------------------------------------------------------------
        has_strongs = self._detect_strongs(osis_text_el)

        if dry_run:
            # Count verses without writing anything
            verse_count = sum(
                1 for _ in osis_text_el.iter(_tag('verse'))
            )
            result.skipped = verse_count
            return result

        # ---------------------------------------------------------------
        # Database operations
        # ---------------------------------------------------------------
        from extensions import db
        from modules.bible_study.models import BibleVersion, BibleBook, BibleVerse
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        # Try PostgreSQL dialect first; fall back to SQLite (for tests)
        try:
            from sqlalchemy.dialects.postgresql import insert as pg_insert
            upsert_insert = pg_insert
        except ImportError:
            upsert_insert = sqlite_insert

        # Check for duplicate version (abbreviation already normalised to upper)
        existing = BibleVersion.query.filter_by(abbreviation=abbreviation).first()
        if existing:
            existing_count = BibleVerse.query.filter_by(version_id=existing.id).count()
            incoming_count = sum(
                1 for _ in osis_text_el.iter(_tag('verse'))
            )
            if existing_count != incoming_count:
                result.warnings.append(
                    f"Version {abbreviation!r} already exists "
                    f"(DB has {existing_count} verses, source has {incoming_count}). "
                    f"Re-run with --force to replace, or verify the source file."
                )
            result.skipped = 1
            return result

        # Create BibleVersion row
        version = BibleVersion(
            abbreviation=abbreviation,
            name=version_name,
            language=language_code,
            language_code=language_code,
            has_strongs_native=has_strongs,
            source_type='osis_local',
            is_public_domain=True,
        )
        db.session.add(version)
        db.session.flush()  # get version.id

        # Build book abbreviation → id lookup
        book_map: dict[str, int] = {
            b.abbreviation: b.id
            for b in BibleBook.query.all()
        }
        # Inject aliases so OSIS files that use non-standard abbreviations still resolve.
        for osis_abbr, db_abbr in OSIS_ABBR_ALIASES.items():
            if osis_abbr not in book_map and db_abbr in book_map:
                book_map[osis_abbr] = book_map[db_abbr]

        # Iterate verses and batch insert
        batch: list[dict] = []
        seen_keys: set[tuple] = set()

        for verse_el in osis_text_el.iter(_tag('verse')):
            osis_id = verse_el.get('osisID', '')
            parts = osis_id.split('.')
            if len(parts) != 3:
                result.skipped += 1
                continue

            book_abbr, chapter_str, verse_str = parts
            book_id = book_map.get(book_abbr)
            if book_id is None:
                logger.warning("Unknown book abbreviation '%s' — skipping %s", book_abbr, osis_id)
                result.skipped += 1
                continue

            try:
                chapter_num = int(chapter_str)
                verse_num = int(verse_str)
            except ValueError:
                result.skipped += 1
                continue

            # Deduplicate within a single run
            verse_key = (version.id, book_id, chapter_num, verse_num)
            if verse_key in seen_keys:
                result.skipped += 1
                continue
            seen_keys.add(verse_key)

            # Extract text (handles <w> sub-elements)
            verse_text = ''.join(verse_el.itertext()).strip()
            if not verse_text:
                result.skipped += 1
                continue

            batch.append({
                'version_id': version.id,
                'book_id': book_id,
                'chapter': chapter_num,
                'verse': verse_num,
                'text': verse_text,
            })

            if len(batch) >= self.BATCH_SIZE:
                inserted_before = result.inserted
                result.inserted += self._flush_batch(batch, BibleVerse, upsert_insert, db)
                result.skipped += len(batch) - (result.inserted - inserted_before)
                batch = []

        if batch:
            inserted = self._flush_batch(batch, BibleVerse, upsert_insert, db)
            result.inserted += inserted
            result.skipped += len(batch) - inserted

        db.session.commit()
        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _detect_strongs(self, osis_text_el: ET.Element) -> bool:
        """
        Return True if any <w lemma='strong:...'> element exists in the
        first book div (type='book').  Scanning only the first book keeps
        startup fast for large files.

        Falls back to the first <div> regardless of type when no
        ``type='book'`` div is present (graceful degradation for OSIS files
        that omit type attributes).
        """
        # Prefer the first <div type='book'> to skip front-matter divs
        # such as <div type='introduction'>.
        first_div: ET.Element | None = None
        for div_el in osis_text_el.findall(_tag('div')):
            if div_el.get('type') == 'book':
                first_div = div_el
                break
        # Graceful degradation: fall back to any first div
        if first_div is None:
            first_div = osis_text_el.find(_tag('div'))
        if first_div is None:
            return False
        for w_el in first_div.iter(_tag('w')):
            lemma = w_el.get('lemma', '')
            if lemma.startswith('strong:'):
                return True
        return False

    def _flush_batch(
        self,
        batch: list[dict],
        BibleVerse,
        insert_fn,
        db,
    ) -> int:
        """
        Insert *batch* with ON CONFLICT DO NOTHING.

        Works with both PostgreSQL (pg_insert) and SQLite (sqlite_insert)
        dialects.  Returns the number of rows actually inserted.
        """
        stmt = insert_fn(BibleVerse.__table__).values(batch)
        # Both pg and sqlite dialects support on_conflict_do_nothing
        stmt = stmt.on_conflict_do_nothing()
        r = db.session.execute(stmt)
        db.session.flush()
        return r.rowcount if r.rowcount is not None and r.rowcount >= 0 else len(batch)
