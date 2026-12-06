"""Abbott-Smith Manual Greek Lexicon importer.

Populates lexicon_entry rows with source_name='Abbott-Smith' for each Greek
Strong's number in the Abbott-Smith TEI XML file.

Source: github.com/translatable-exegetical-tools/Abbott-Smith
Expected file: sourceMaterials/Abbott-Smith/abbott-smith.xml

The file is a TEI/XML document with a CrossWire TEIOSIS namespace.  Each
lexicon entry is an ``<entry>`` element whose ``n`` attribute encodes the
headword and Strong's number in the form ``'<greek>|G<digits>'``, e.g.
``'Ἀαρών|G2'``.

Definition text is extracted by concatenating all descendant text nodes of
each ``<entry>`` element (itertext), which captures glosses, sense notes, and
cross-references in readable prose form.

Strong's IDs are stored as negative integers in the DB (convention: positive =
Hebrew, negative = Greek).
"""
import logging
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent))
from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)

# CrossWire TEIOSIS namespace used throughout the file
_NS = 'http://www.crosswire.org/2013/TEIOSIS/namespace'
_ENTRY_TAG = f'{{{_NS}}}entry'

_DEFAULT_SOURCE_FILE = (
    Path(__file__).parent.parent.parent.parent.parent
    / 'sourceMaterials' / 'Abbott-Smith' / 'abbott-smith.xml'
)
BATCH_SIZE = 500


def _parse_strongs_id(raw: str) -> Optional[int]:
    """Convert an Abbott-Smith Strong's identifier to a negative integer.

    The ``n`` attribute on each ``<entry>`` element looks like one of:
    - ``'α|G1'``       — pipe-separated headword + G-prefixed number
    - ``'Ἀαρών|G2'``  — same pattern with a Greek headword
    - ``'G2316'``      — bare G-prefixed number (test compatibility)
    - ``'2316'``       — bare numeric (test compatibility)

    Returns ``None`` for entries with no parseable Strong's ID or for
    H-prefixed Hebrew IDs.
    """
    if not raw:
        return None
    raw = raw.strip()
    # Extract the G-number from pipe-delimited format: 'headword|G<digits>'
    m = re.search(r'G(\d+)', raw, re.IGNORECASE)
    if m:
        return -int(m.group(1))
    # Bare numeric format (all entries in this file are Greek)
    if re.match(r'^\d+$', raw):
        return -int(raw)
    return None


class AbbottSmithImporter(BaseImporter):
    """Import Abbott-Smith Manual Greek Lexicon into lexicon_entry.

    source_name='Abbott-Smith', language='GRK'.

    Source file: ``sourceMaterials/Abbott-Smith/abbott-smith.xml``
    (TEI/XML, CrossWire TEIOSIS namespace, ~6153 lexicon entries).

    Idempotent via ``ON CONFLICT DO NOTHING`` on the unique constraint
    ``(strongs_id, source_name)``.
    """

    @property
    def name(self) -> str:
        return 'lexicon/abbott_smith'

    @property
    def description(self) -> str:
        return 'Abbott-Smith Manual Greek Lexicon (NT Greek, ~6153 entries)'

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """Execute the Abbott-Smith lexicon import.

        Args:
            source_path: Path to ``abbott-smith.xml`` or its parent directory.
                         Defaults to ``sourceMaterials/Abbott-Smith/abbott-smith.xml``.
            dry_run:     When ``True``, parse and count without writing to DB.
            **kwargs:    Reserved for future use.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.
        """
        from extensions import db
        from modules.bible_study.models import LexiconEntry  # noqa: F401

        result = ImportResult()
        src_file = source_path or _DEFAULT_SOURCE_FILE
        # Accept a directory — look for abbott-smith.xml inside it
        if src_file.is_dir():
            src_file = src_file / 'abbott-smith.xml'

        if not src_file.exists():
            result.errors.append(f'File not found: {src_file}')
            return result

        try:
            tree = ET.parse(str(src_file))
        except ET.ParseError as exc:
            result.errors.append(f'XML parse error: {exc}')
            return result

        root = tree.getroot()
        batch: list[dict] = []

        for entry in root.iter(_ENTRY_TAG):
            n_attr = entry.get('n', '')
            strongs_id = _parse_strongs_id(n_attr)
            if strongs_id is None:
                result.skipped += 1
                continue

            # Concatenate all descendant text nodes to form the definition
            entry_text = ' '.join(
                t.strip() for t in entry.itertext() if t.strip()
            )
            if not entry_text:
                result.skipped += 1
                continue

            batch.append({
                'strongs_id':  strongs_id,
                'source_name': 'Abbott-Smith',
                'language':    'GRK',
                'entry_text':  entry_text[:4000],
            })

            if len(batch) >= BATCH_SIZE:
                result.inserted += _flush_batch(db, batch, dry_run)
                if dry_run:
                    result.skipped += len(batch)
                batch = []

        if batch:
            result.inserted += _flush_batch(db, batch, dry_run)
            if dry_run:
                result.skipped += len(batch)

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
