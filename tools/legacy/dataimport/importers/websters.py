"""
Webster's Dictionary importer.

Reads ``dictionary.json`` (public domain 1828 Webster's) and populates
the ``websters_dictionary`` table.

Source format::

    {
        "grace": "Unmerited divine assistance ...",
        "mercy": "Compassion shown to an offender ...",
        ...
    }

Notes:
    - ``WebstersDictionary.id`` has ``autoincrement=False``.  This importer
      finds the current maximum id and assigns sequential integers from
      ``max_id + 1``.
    - Words are truncated to 45 characters; definitions to 2000 characters.
    - Duplicate words (case-insensitive) are skipped on subsequent runs.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult


class WebstersImporter(BaseImporter):
    """
    Import the 1828 Webster's English Dictionary into ``websters_dictionary``.

    Because ``WebstersDictionary.id`` uses ``autoincrement=False``, this
    importer queries the current maximum ID and assigns sequential IDs
    starting at ``max_id + 1``.

    Args:
        source_path: Path to ``dictionary.json``.
        dry_run: Parse without writing to the database.

    Returns:
        ImportResult with inserted/skipped counts.
    """

    @property
    def name(self) -> str:
        return 'websters'

    @property
    def description(self) -> str:
        return "Import 1828 Webster's English Dictionary into websters_dictionary"

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the Webster's dictionary import.

        Args:
            source_path: Path to the Webster's JSON file.
            dry_run: Parse without writing to the database.
            **kwargs: Unused.

        Returns:
            ImportResult with counts of inserted and skipped records.

        Raises:
            FileNotFoundError: When source_path does not exist.
            ValueError: When the file is not valid JSON.
        """
        result = ImportResult()

        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {source_path}")

        try:
            with open(source_path, encoding='utf-8') as fh:
                data: dict = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {source_path}: {exc}") from exc

        if not isinstance(data, dict):
            raise ValueError(
                f"Expected top-level dict in {source_path}, "
                f"got {type(data).__name__}"
            )

        if dry_run:
            result.skipped = len(data)
            return result

        from sqlalchemy import func
        from extensions import db
        from modules.bible_study.models import WebstersDictionary

        # Find the current max ID so we can assign sequential IDs
        max_id: int = db.session.query(
            func.max(WebstersDictionary.id)
        ).scalar() or 0
        next_id = max_id + 1

        # Build a set of existing (lowercased) words to detect duplicates
        existing_words: set[str] = {
            row.word.lower()
            for row in WebstersDictionary.query.with_entities(
                WebstersDictionary.word
            ).all()
            if row.word
        }

        batch: list[WebstersDictionary] = []

        for raw_word, raw_def in data.items():
            word_key = (raw_word[:45]).lower()

            if word_key in existing_words:
                result.skipped += 1
                continue

            word = raw_word[:45]
            definition = str(raw_def)[:2000] if raw_def else ''

            batch.append(
                WebstersDictionary(
                    id=next_id,
                    word=word,
                    definition=definition,
                )
            )
            existing_words.add(word_key)
            next_id += 1

            if len(batch) >= self.BATCH_SIZE:
                db.session.bulk_save_objects(batch)
                db.session.commit()
                result.inserted += len(batch)
                batch = []

        if batch:
            db.session.bulk_save_objects(batch)
            db.session.commit()
            result.inserted += len(batch)

        return result
