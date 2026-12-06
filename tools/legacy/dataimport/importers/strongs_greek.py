"""
Greek Strong's Concordance importer.

Reads ``strongs-greek-dictionary.js`` and populates the ``bible_strongs``
table with negative integer IDs (G1 → -1, G5624 → -5624).

The source file is a JavaScript file embedding JSON; extraction uses the
first ``{`` and last ``}`` to isolate the JSON object.

Source format::

    var strongs = {
        "G1615": {
            "lemma": "ἐκτελέω",
            "strongs_def": "to complete fully",
            "kjv_def": "finish",
            "translit": "ekteléō",
            "derivation": "from G1537 and G5055"
        },
        ...
    };
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult


class StrongsGreekImporter(BaseImporter):
    """
    Import Greek Strong's Concordance entries into ``bible_strongs``.

    Strong's IDs are stored as negative integers:
        G1 → strongs_id = -1
        G5624 → strongs_id = -5624

    Args:
        source_path: Path to ``strongs-greek-dictionary.js``.
        dry_run: When True, parse and count without writing to the DB.

    Returns:
        ImportResult with inserted/skipped counts.
    """

    @property
    def name(self) -> str:
        return 'strongs_greek'

    @property
    def description(self) -> str:
        return "Import Greek Strong's Concordance into bible_strongs (negative IDs)"

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the Greek Strong's import.

        Args:
            source_path: Path to the Greek Strong's JS file.
            dry_run: Parse and validate without writing to the database.
            **kwargs: Unused.

        Returns:
            ImportResult with counts of inserted and skipped records.

        Raises:
            FileNotFoundError: When source_path does not exist.
            ValueError: When the JSON cannot be extracted from the JS file.
        """
        result = ImportResult()

        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {source_path}")

        with open(source_path, encoding='utf-8') as fh:
            content = fh.read()

        start = content.find('{')
        end = content.rfind('}')
        if start == -1 or end == -1 or end <= start:
            raise ValueError(
                f"Could not locate JSON object in {source_path}"
            )

        try:
            entries: dict = json.loads(content[start:end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON extracted from {source_path}: {exc}"
            ) from exc

        if dry_run:
            result.inserted = 0
            result.skipped = len(entries)
            return result

        from extensions import db
        from modules.bible_study.models import BibleStrongs

        from sqlalchemy.dialects.postgresql import insert as pg_insert

        batch: list[dict] = []

        for raw_key, entry in entries.items():
            # Parse numeric ID: "G1" → -1
            if not raw_key.startswith('G'):
                result.skipped += 1
                continue

            try:
                strongs_id = -int(raw_key[1:])
            except ValueError:
                result.skipped += 1
                continue

            if strongs_id == 0:
                result.skipped += 1
                continue

            word            = entry.get('lemma', '')
            transliteration = entry.get('translit', '')
            pronunciation   = entry.get('pron', '')
            derivation      = entry.get('derivation', '')
            strongs_def_raw = entry.get('strongs_def', '') or ''
            kjv_def_raw     = entry.get('kjv_def', '') or ''

            definition = strongs_def_raw[:2000]

            batch.append({
                'strongs_id':      strongs_id,
                'word':            word[:45] if word else None,
                'definition':      definition or None,
                'transliteration': transliteration[:100] if transliteration else None,
                'pronunciation':   pronunciation[:100] if pronunciation else None,
                'part_of_speech':  None,
                'derivation':      derivation[:500] if derivation else None,
                'strongs_def':     strongs_def_raw[:2000] if strongs_def_raw else None,
                'kjv_def':         kjv_def_raw[:500] if kjv_def_raw else None,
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
