"""
Bible word-level importer.

Reads a KJV-format JSON file (produced by convert_osis_to_json.py) and
populates the ``bible_word`` table with one row per token per verse.

Source format::

    {
        "work": {"osisID": "kjv", "title": "King James Version"},
        "books": [
            {
                "osisID": "Gen",
                "chapters": [
                    {
                        "osisID": "Gen.1",
                        "content": [
                            {
                                "type": "verse",
                                "osisID": "Gen.1.1",
                                "text": "In the beginning God created..."
                            },
                            ...
                        ]
                    },
                    ...
                ]
            },
            ...
        ]
    }

Word splitting:
    Each verse text is split on whitespace.  Punctuation characters from
    ``string.punctuation`` are stripped from both ends of each token.
    Empty tokens after stripping are discarded.  ``word_position`` is
    1-based within the verse.
"""

import json
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

# Set of punctuation characters for fast membership testing
_PUNCT_CHARS = set(string.punctuation)


def _tokenize(text: str) -> list[str]:
    """
    Split *text* on whitespace and strip punctuation from each token.

    Args:
        text: Raw verse text.

    Returns:
        List of cleaned tokens (max 30 chars each), empty tokens excluded.
    """
    tokens: list[str] = []
    for raw_word in text.split():
        cleaned = raw_word.strip(string.punctuation)
        if cleaned:
            tokens.append(cleaned[:30])
    return tokens


# OSIS book ID → BibleBook.abbreviation mapping (66 canonical books)
OSIS_TO_ABBR: dict[str, str] = {
    'Gen': 'Gen', 'Exod': 'Exod', 'Lev': 'Lev', 'Num': 'Num',
    'Deut': 'Deut', 'Josh': 'Josh', 'Judg': 'Judg', 'Ruth': 'Ruth',
    '1Sam': '1Sam', '2Sam': '2Sam', '1Kgs': '1Kgs', '2Kgs': '2Kgs',
    '1Chr': '1Chr', '2Chr': '2Chr', 'Ezra': 'Ezra', 'Neh': 'Neh',
    'Esth': 'Esth', 'Job': 'Job', 'Ps': 'Ps', 'Prov': 'Prov',
    'Eccl': 'Eccl', 'Song': 'Song', 'Isa': 'Isa', 'Jer': 'Jer',
    'Lam': 'Lam', 'Ezek': 'Ezek', 'Dan': 'Dan', 'Hos': 'Hos',
    'Joel': 'Joel', 'Amos': 'Amos', 'Obad': 'Obad', 'Jonah': 'Jonah',
    'Mic': 'Mic', 'Nah': 'Nah', 'Hab': 'Hab', 'Zeph': 'Zeph',
    'Hag': 'Hag', 'Zech': 'Zech', 'Mal': 'Mal',
    'Matt': 'Matt', 'Mark': 'Mark', 'Luke': 'Luke', 'John': 'John',
    'Acts': 'Acts', 'Rom': 'Rom', '1Cor': '1Cor', '2Cor': '2Cor',
    'Gal': 'Gal', 'Eph': 'Eph', 'Phil': 'Phil', 'Col': 'Col',
    '1Thess': '1Thess', '2Thess': '2Thess', '1Tim': '1Tim', '2Tim': '2Tim',
    'Titus': 'Titus', 'Phlm': 'Phlm', 'Heb': 'Heb', 'Jas': 'Jas',
    '1Pet': '1Pet', '2Pet': '2Pet', '1John': '1John', '2John': '2John',
    '3John': '3John', 'Jude': 'Jude', 'Rev': 'Rev',
}


def _flush_batch(db, model, batch: list[dict]) -> tuple[int, int]:
    """Insert *batch* using ON CONFLICT DO NOTHING.

    Returns:
        (inserted, skipped) counts for this batch.
    """
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    stmt = pg_insert(model.__table__).values(batch).on_conflict_do_nothing()
    result = db.session.execute(stmt)
    db.session.commit()
    inserted = max(0, result.rowcount)
    skipped = len(batch) - inserted
    return inserted, skipped


class BibleWordsImporter(BaseImporter):
    """
    Import word-level Bible data into ``bible_word``.

    Each verse text is tokenised; one ``BibleWord`` row is inserted per
    token.  Requires that ``BibleVersion`` and ``BibleBook`` rows exist
    before the import is run (use ``import_bibles.py`` first).

    Args:
        source_path: Path to the KJV JSON file.
        dry_run: Parse without writing to the database.
        version_abbr: BibleVersion abbreviation to look up (default 'KJV').

    Returns:
        ImportResult with inserted/skipped counts.
    """

    @property
    def name(self) -> str:
        return 'bible_words'

    @property
    def description(self) -> str:
        return 'Import word-level KJV text into bible_word table'

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the word-level Bible import.

        Args:
            source_path: Path to the KJV JSON file.
            dry_run: Parse without writing to the database.
            **kwargs:
                version_abbr (str): BibleVersion abbreviation (default 'KJV').

        Returns:
            ImportResult with inserted and skipped counts.

        Raises:
            FileNotFoundError: When source_path does not exist.
            ValueError: When the JSON is malformed or version/book not found.
        """
        result = ImportResult()
        version_abbr: str = kwargs.get('version_abbr', 'KJV').upper()

        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {source_path}")

        try:
            with open(source_path, encoding='utf-8') as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {source_path}: {exc}") from exc

        from extensions import db
        from modules.bible_study.models import BibleVersion, BibleBook, BibleWord

        # Resolve version
        version = BibleVersion.query.filter_by(abbreviation=version_abbr).first()
        if version is None:
            raise ValueError(
                f"BibleVersion with abbreviation={version_abbr!r} not found. "
                "Run import_bibles.py first."
            )
        version_id: int = version.id

        # Build book abbreviation → id lookup
        book_abbr_to_id: dict[str, int] = {
            b.abbreviation: b.id for b in BibleBook.query.all()
        }

        books = data.get('books', [])
        batch: list[dict] = []
        total_inserted = 0
        total_skipped = 0

        for book_node in books:
            osis_book_id: str = book_node.get('osisID', '')
            abbr = OSIS_TO_ABBR.get(osis_book_id)
            if abbr is None:
                result.skipped += 1
                continue

            book_id = book_abbr_to_id.get(abbr)
            if book_id is None:
                result.skipped += 1
                continue

            for chapter_node in book_node.get('chapters', []):
                # Parse chapter number from "Gen.1" → 1
                chapter_osis: str = chapter_node.get('osisID', '')
                try:
                    chapter_num = int(chapter_osis.rsplit('.', 1)[-1])
                except (ValueError, IndexError):
                    result.skipped += 1
                    continue

                for item in chapter_node.get('content', []):
                    if item.get('type') != 'verse':
                        continue

                    verse_osis: str = item.get('osisID', '')
                    try:
                        verse_num = int(verse_osis.rsplit('.', 1)[-1])
                    except (ValueError, IndexError):
                        result.skipped += 1
                        continue

                    verse_text: str = item.get('text', '')
                    tokens = _tokenize(verse_text)

                    for pos, token in enumerate(tokens, start=1):
                        if dry_run:
                            # Count as skipped in dry_run; nothing written
                            result.skipped += 1
                            continue

                        batch.append({
                            'version_id': version_id,
                            'book_id': book_id,
                            'chapter': chapter_num,
                            'verse': verse_num,
                            'word_position': pos,
                            'text': token,
                        })

                        if len(batch) >= self.BATCH_SIZE:
                            ins, skp = _flush_batch(db, BibleWord, batch)
                            total_inserted += ins
                            total_skipped += skp
                            batch = []

        if not dry_run:
            if batch:
                ins, skp = _flush_batch(db, BibleWord, batch)
                total_inserted += ins
                total_skipped += skp
            result.inserted = total_inserted
            result.skipped += total_skipped

        return result
