"""Macula-Greek NT alignment importer (stub).

Full implementation is deferred until Phase 2. The data source is the
Clear-Bible Macula-Greek repository cloned to
``sourceMaterials/macula-greek/``.

When implemented, this importer will:
  - Read ``sourceMaterials/macula-greek/Nestle1904/nodes/*.xml``
  - Parse per-word ``<Node StrongNumber="976" ref="MAT 1:1!1" ...>`` elements
  - Negate the integer StrongNumber for Greek convention
    (e.g. ``StrongNumber="976"`` → strongs_id = -976)
  - Derive gloss from the ``Gloss`` attribute (English gloss is present
    inline — no BibleStrongs fallback needed)
  - Insert into ``original_word_alignment`` via ON CONFLICT DO NOTHING

Confidence level: rows inserted by this importer are ``high``-confidence
because Macula-Greek is ground-truth manuscript alignment (not positional).

Note on XML structure: the files use ``<Sentences>/<Sentence>/<Trees>/<Tree>/
<Node>`` nesting (no ``<w>`` elements).  Leaf ``<Node>`` elements carry word
attributes including ``ref``, ``StrongNumber``, ``UnicodeLemma``,
``NormalizedForm``, ``Unicode``, and ``Gloss``.

Example leaf node::

    <Node xml:id="n40001001001"
          ref="MAT 1:1!1"
          StrongNumber="976"
          UnicodeLemma="βίβλος"
          NormalizedForm="Βίβλος"
          Unicode="Βίβλος"
          Gloss="[The] book"
          Cat="noun" ... />
"""
import logging
from pathlib import Path

from scripts.dataimport.base import BaseImporter, ImportResult

logger = logging.getLogger(__name__)


class MaculaGreekImporter(BaseImporter):
    """Stub — not yet implemented. See module docstring."""

    SOURCE_DIR = Path(__file__).parent.parent.parent.parent / \
                 'sourceMaterials' / 'macula-greek' / 'Nestle1904' / 'nodes'

    @property
    def name(self) -> str:
        return 'macula_greek'

    @property
    def description(self) -> str:
        return 'Import Macula-Greek NT manuscript alignment (stub — not yet implemented)'

    def run(self, source_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        result = ImportResult()
        result.errors.append(
            'MaculaGreekImporter is not yet implemented. '
            'See scripts/dataimport/importers/macula_greek.py for the plan.'
        )
        logger.warning('MaculaGreekImporter.run() called but not implemented')
        return result
