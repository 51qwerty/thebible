"""
Hebrew Strong's Concordance importer.

Reads ``StrongHebrewDictionary.json`` and populates the ``bible_strongs``
table with positive integer IDs (H1 → 1, H8674 → 8674).

Source format::

    {
        "dict": {
            "H1": {
                "w": {"w": "אָב", "pron": "awb", "xlit": "ab", "pos": "n-m"},
                "source": "<source>...</source>",
                "meaning": "<meaning><def>father</def>...</meaning>",
                "usage": "<usage>...</usage>",
                "note": ""
            },
            ...
        },
        "mapping": {...}
    }
"""

import json
import re
import sys
from pathlib import Path

# Allow this module to be run from scripts/dataimport/ or from the project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

_TAG_RE = re.compile(r'<[^>]+>')


def _strip_tags(text: str) -> str:
    """Remove all XML/HTML tags from *text* and strip surrounding whitespace."""
    return _TAG_RE.sub('', text or '').strip()


class StrongsHebrewImporter(BaseImporter):
    """
    Import Hebrew Strong's Concordance entries into ``bible_strongs``.

    Strong's IDs are stored as positive integers:
        H1 → strongs_id = 1
        H8674 → strongs_id = 8674

    Args:
        source_path: Path to ``StrongHebrewDictionary.json``.
        dry_run: When True, parse and count without writing to the DB.

    Returns:
        ImportResult with inserted/skipped counts.
    """

    @property
    def name(self) -> str:
        return 'strongs_hebrew'

    @property
    def description(self) -> str:
        return "Import Hebrew Strong's Concordance into bible_strongs (positive IDs)"

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the Hebrew Strong's import.

        Args:
            source_path: Path to the Hebrew Strong's JSON file.
            dry_run: Parse and validate without writing to the database.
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
                raw = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {source_path}: {exc}") from exc

        entries: dict = raw.get('dict', {})

        if dry_run:
            result.inserted = 0
            result.skipped = len(entries)
            return result

        from extensions import db
        from modules.bible_study.models import BibleStrongs

        from sqlalchemy.dialects.postgresql import insert as pg_insert

        batch: list[dict] = []

        for raw_key, entry in entries.items():
            # Parse numeric ID: "H1" → 1
            if not raw_key.startswith('H'):
                result.skipped += 1
                continue

            try:
                strongs_id = int(raw_key[1:])
            except ValueError:
                result.skipped += 1
                continue

            word_obj = entry.get('w', {}) or {}
            if not isinstance(word_obj, dict):
                word_obj = {}

            word            = word_obj.get('w', '')
            transliteration = word_obj.get('xlit', '')
            pronunciation   = word_obj.get('pron', '')
            part_of_speech  = word_obj.get('pos', '')

            # Strip XML tags from tagged fields
            definition  = _strip_tags(entry.get('meaning', ''))[:2000]
            derivation  = _strip_tags(entry.get('source', ''))[:500]
            kjv_def     = _strip_tags(entry.get('usage', ''))[:500]
            strongs_def = definition

            batch.append({
                'strongs_id':      strongs_id,
                'word':            word[:45] if word else None,
                'definition':      definition or None,
                'transliteration': transliteration[:100] if transliteration else None,
                'pronunciation':   pronunciation[:100] if pronunciation else None,
                'part_of_speech':  part_of_speech[:50] if part_of_speech else None,
                'derivation':      derivation or None,
                'strongs_def':     strongs_def or None,
                'kjv_def':         kjv_def or None,
            })

            if len(batch) >= self.BATCH_SIZE:
                stmt = pg_insert(BibleStrongs.__table__).values(batch)
                stmt = stmt.on_conflict_do_nothing(index_elements=['strongs_id'])
                r = db.session.execute(stmt)
                db.session.commit()
                result.inserted += r.rowcount
                result.skipped += len(batch) - r.rowcount
                batch = []

        if batch:
            stmt = pg_insert(BibleStrongs.__table__).values(batch)
            stmt = stmt.on_conflict_do_nothing(index_elements=['strongs_id'])
            r = db.session.execute(stmt)
            db.session.commit()
            result.inserted += r.rowcount
            result.skipped += len(batch) - r.rowcount

        return result
