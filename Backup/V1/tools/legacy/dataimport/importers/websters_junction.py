"""
Webster's word junction importer.

Queries the ``bible_word`` table and attempts to match each unique word text
(case-insensitive) against ``websters_dictionary``.  For each match, a
``WebstersWordJunction`` row is created linking the dictionary entry to the
word occurrence.

Prerequisites:
    - ``bible_word`` must be populated (run the ``bible_words`` importer first).
    - ``websters_dictionary`` must be populated (run the ``websters`` importer first).

Design notes:
    - Matching is case-insensitive (lowercased comparison).
    - Punctuation is NOT re-stripped here; the ``bible_words`` importer
      already produces clean tokens.
    - Duplicate (websters_id, word_id) pairs are silently skipped.
    - The ``source_path`` argument is accepted for interface compliance but
      is not used (data comes from the database, not a file).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult


class WebstersJunctionImporter(BaseImporter):
    """
    Create ``websters_word_junction`` rows by matching bible words to dictionary entries.

    Iterates over every ``BibleWord`` row and performs a case-insensitive
    lookup against ``WebstersDictionary.word``.  Matching pairs are inserted
    as ``WebstersWordJunction`` records.

    Args:
        source_path: Ignored (data is read from the database).
        dry_run: Count potential matches without inserting rows.

    Returns:
        ImportResult with inserted/skipped counts.
    """

    @property
    def name(self) -> str:
        return 'websters_junction'

    @property
    def description(self) -> str:
        return (
            "Link bible_word occurrences to websters_dictionary entries "
            "via websters_word_junction"
        )

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the junction table population.

        Args:
            source_path: Not used; present for interface compliance.
            dry_run: Count matches without writing to the database.
            **kwargs: Unused.

        Returns:
            ImportResult with inserted and skipped counts.
        """
        result = ImportResult()

        from extensions import db
        from modules.bible_study.models import (
            BibleWord, WebstersDictionary, WebstersWordJunction,
        )

        # Build a case-insensitive lookup: lowercase word → WebstersDictionary.id
        dict_lookup: dict[str, int] = {
            row.word.lower(): row.id
            for row in WebstersDictionary.query.with_entities(
                WebstersDictionary.id, WebstersDictionary.word
            ).all()
            if row.word
        }

        if not dict_lookup:
            # Nothing to link — websters table is empty
            return result

        # Collect existing (websters_id, word_id) pairs to detect duplicates
        existing_pairs: set[tuple[int, int]] = {
            (j.websters_id, j.word_id)
            for j in WebstersWordJunction.query.with_entities(
                WebstersWordJunction.websters_id,
                WebstersWordJunction.word_id,
            ).all()
        }

        batch: list[WebstersWordJunction] = []

        for word_row in BibleWord.query.with_entities(
            BibleWord.id, BibleWord.text
        ).all():
            word_id: int = word_row.id
            clean = (word_row.text or '').lower()
            websters_id = dict_lookup.get(clean)

            if websters_id is None:
                continue

            pair = (websters_id, word_id)
            if pair in existing_pairs:
                result.skipped += 1
                continue

            if dry_run:
                result.skipped += 1
                continue

            batch.append(
                WebstersWordJunction(
                    websters_id=websters_id,
                    word_id=word_id,
                )
            )
            existing_pairs.add(pair)

            if len(batch) >= self.BATCH_SIZE:
                db.session.bulk_save_objects(batch)
                db.session.commit()
                result.inserted += len(batch)
                batch = []

        if not dry_run and batch:
            db.session.bulk_save_objects(batch)
            db.session.commit()
            result.inserted += len(batch)

        return result
