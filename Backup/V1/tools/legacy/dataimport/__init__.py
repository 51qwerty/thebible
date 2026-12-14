"""
Data Import Package for QuietPlace Bible Study.

Provides a registry-based system for importing reference data (Strong's
Concordance, Bible word-level data, Webster's Dictionary) into the
Flask-SQLAlchemy database.

Usage::

    from pathlib import Path
    from scripts.dataimport import ImportRegistry

    registry = ImportRegistry()
    print(registry.names())
    # ['strongs_hebrew', 'strongs_greek', 'bible_words', 'websters', 'websters_junction']

    result = registry.run(
        'strongs_hebrew',
        Path('sourceMaterials/HebrewLexicon/sinri/json/StrongHebrewDictionary.json'),
        dry_run=False,
    )
    print(result)   # inserted=8674, skipped=0, errors=0
"""

import sys
from pathlib import Path

# Ensure the project root is on sys.path so that ``from app import create_app``
# and ``from extensions import db`` work when this package is imported from
# within the scripts/ directory tree.
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from scripts.dataimport.base import BaseImporter, BaseParser, ImportResult
from scripts.dataimport.importers.strongs_hebrew import StrongsHebrewImporter
from scripts.dataimport.importers.strongs_greek import StrongsGreekImporter
from scripts.dataimport.importers.bible_words import BibleWordsImporter
from scripts.dataimport.importers.websters import WebstersImporter
from scripts.dataimport.importers.websters_junction import WebstersJunctionImporter
from scripts.dataimport.importers.strongs_junction import StrongsJunctionImporter
from scripts.dataimport.importers.stepbible_strongs import StepBibleStrongsImporter
from scripts.dataimport.importers.stepbible_alignment import StepBibleAlignmentImporter
from scripts.dataimport.importers.commentary_mhenry import MHenryCommentaryImporter
from scripts.dataimport.importers.morphhb_hebrew import MorphhbHebrewImporter
from scripts.dataimport.importers.macula_greek import MaculaGreekImporter
from scripts.dataimport.importers.lexicon.dodson import DodsonImporter
from scripts.dataimport.importers.lexicon.abbott_smith import AbbottSmithImporter
from scripts.dataimport.importers.lexicon.morphhb_lex import MorphhbLexImporter
from scripts.dataimport.importers.lexicon.nestle1904 import Nestle1904Importer
from scripts.dataimport.importers.lexicon.byzantine import ByzantineImporter
from scripts.dataimport.importers.lexicon.macula_greek_lex import MaculaGreekLexImporter
from scripts.dataimport.importers.lexicon.levinsohn import LevinsohnImporter
from scripts.dataimport.importers.bible_book_names import BibleBookNamesImporter
from scripts.dataimport.importers.omw import OmwImporter
from scripts.dataimport.importers.tagged_osis import TaggedOsisImporter


class ImportRegistry:
    """
    Central registry of all available importers.

    Importers are registered by their ``name`` property.  Use
    :meth:`names` to enumerate available importers, :meth:`get` to
    retrieve one by name, and :meth:`run` to execute an import.

    Example::

        registry = ImportRegistry()
        result = registry.run('websters', Path('dictionary.json'))
        print(f"Inserted {result.inserted} entries")
    """

    _IMPORTER_CLASSES: list[type[BaseImporter]] = [
        StrongsHebrewImporter,
        StrongsGreekImporter,
        BibleWordsImporter,
        WebstersImporter,
        WebstersJunctionImporter,
        StrongsJunctionImporter,
        # StepBibleStrongsImporter is intentionally excluded from --all because
        # it is an optional replacement for StrongsJunctionImporter, not a
        # supplementary step.  Run it explicitly:
        #   python scripts/run_import.py stepbible_strongs [--replace]
        StepBibleStrongsImporter,
        # StepBibleAlignmentImporter is intentionally excluded from --all for
        # the same reason as StepBibleStrongsImporter — run explicitly:
        #   python scripts/run_import.py stepbible_alignment
        StepBibleAlignmentImporter,
        MHenryCommentaryImporter,
        # MorphhbHebrewImporter is intentionally excluded from --all because
        # it is a supplementary high-quality OT source that should be run
        # explicitly after stepbible_alignment:
        #   python scripts/run_import.py morphhb_hebrew
        MorphhbHebrewImporter,
        # MaculaGreekImporter is intentionally excluded from --all because it
        # is a stub pending full Phase 2 implementation.  Run explicitly:
        #   python scripts/run_import.py macula_greek
        MaculaGreekImporter,
        DodsonImporter,
        AbbottSmithImporter,
        MorphhbLexImporter,
        Nestle1904Importer,
        ByzantineImporter,
        MaculaGreekLexImporter,
        # LevinsohnImporter is intentionally excluded from --all because it
        # requires a separate download step.  Run explicitly:
        #   python scripts/run_import.py lexicon/levinsohn
        LevinsohnImporter,
        BibleBookNamesImporter,
        # OmwImporter is intentionally excluded from --all because each
        # language pack is a separate download.  Run explicitly:
        #   python scripts/run_import.py omw sourceMaterials/.../omw-el-2.0.tar.xz
        OmwImporter,
        # TaggedOsisImporter is intentionally excluded from --all because each
        # tagged bible is a separate explicit run:
        #   python scripts/run_import.py tagged_osis                                  (default: elb1905str)
        #   python scripts/run_import.py tagged_osis --file sourceMaterials/osis-bibles/de/elb1871strnt.xml
        #   python scripts/run_import.py tagged_osis --file sourceMaterials/osis-bibles/ru/rusvzh.xml
        TaggedOsisImporter,
    ]

    def __init__(self) -> None:
        self._importers: dict[str, BaseImporter] = {}
        for cls in self._IMPORTER_CLASSES:
            inst = cls()
            self._importers[inst.name] = inst

    def names(self) -> list[str]:
        """Return a sorted list of registered importer names."""
        return list(self._importers.keys())

    def get(self, name: str) -> BaseImporter:
        """
        Retrieve an importer by name.

        Args:
            name: The importer's ``name`` property value.

        Returns:
            The matching :class:`BaseImporter` instance.

        Raises:
            KeyError: When *name* is not registered.
        """
        if name not in self._importers:
            raise KeyError(
                f"Unknown importer: {name!r}. "
                f"Available: {self.names()}"
            )
        return self._importers[name]

    def run(
        self,
        name: str,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the named importer against *source_path*.

        Args:
            name: Registered importer name.
            source_path: Path to the source data file.
            dry_run: Parse without writing to the database.
            **kwargs: Passed through to the importer's ``run()`` method.

        Returns:
            :class:`ImportResult` with inserted/skipped/error counts.

        Raises:
            KeyError: When *name* is not registered.
        """
        return self.get(name).run(source_path, dry_run=dry_run, **kwargs)


__all__ = [
    'ImportRegistry',
    'BaseImporter',
    'BaseParser',
    'ImportResult',
]
