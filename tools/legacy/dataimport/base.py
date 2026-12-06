"""
Base abstractions for the QuietPlace data import system.

Provides:
- ImportResult: dataclass tracking inserted/skipped/error counts
- BaseParser: ABC for file parsers that yield raw record dicts
- BaseImporter: ABC for importers that persist records to the database
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator


@dataclass
class ImportResult:
    """
    Aggregated outcome of a single import run.

    Attributes:
        inserted: Number of new rows committed to the database.
        skipped: Number of records skipped (already existed, invalid, etc.).
        errors: List of error message strings encountered during import.
    """

    inserted: int = 0
    skipped: int = 0
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def __str__(self) -> str:
        parts = [
            f"inserted={self.inserted}",
            f"skipped={self.skipped}",
            f"errors={len(self.errors)}",
        ]
        if self.warnings:
            parts.append(f"warnings={len(self.warnings)}")
        return ", ".join(parts)


class BaseParser(ABC):
    """
    Abstract base class for file parsers.

    Each concrete parser handles one or more file formats and yields raw
    record dicts that importers can consume.

    Subclass responsibilities:
    - Implement ``parse()`` to yield one dict per logical record.
    - Declare ``supported_extensions`` to advertise which file types are
      understood.

    Example::

        class JsonParser(BaseParser):
            @property
            def supported_extensions(self) -> tuple[str, ...]:
                return ('.json',)

            def parse(self, file_path: Path) -> Iterator[dict]:
                with open(file_path, encoding='utf-8') as fh:
                    data = json.load(fh)
                for key, value in data.items():
                    yield {'key': key, 'value': value}
    """

    @abstractmethod
    def parse(self, file_path: Path) -> Iterator[dict]:
        """
        Parse *file_path* and yield one dict per logical record.

        Args:
            file_path: Absolute path to the source file.

        Yields:
            dict: One record per logical data unit in the file.

        Raises:
            FileNotFoundError: When *file_path* does not exist.
            ValueError: When the file content cannot be parsed.
        """
        ...

    @property
    @abstractmethod
    def supported_extensions(self) -> tuple[str, ...]:
        """
        Return the file extensions this parser understands.

        Returns:
            tuple: e.g. ``('.json',)`` or ``('.xml', '.osis')``
        """
        ...


class BaseImporter(ABC):
    """
    Abstract base class for database importers.

    Each concrete importer reads from a source file, transforms the data,
    and persists it within the Flask application context.

    Class attributes:
        BATCH_SIZE: Number of records between intermediate commits.

    Subclass responsibilities:
    - Implement ``run()`` to orchestrate parse + transform + persist.
    - Declare ``name`` for CLI registration.
    - Declare ``description`` for --help output.

    Example::

        class StrongsHebrewImporter(BaseImporter):
            @property
            def name(self) -> str:
                return 'strongs_hebrew'

            @property
            def description(self) -> str:
                return 'Import Hebrew Strong\\'s Concordance'

            def run(self, source_path: Path, dry_run: bool = False,
                    **kwargs) -> ImportResult:
                result = ImportResult()
                # ... parse, transform, persist ...
                return result
    """

    BATCH_SIZE: int = 500

    @abstractmethod
    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the import from *source_path*.

        Args:
            source_path: Path to the source data file.
            dry_run: When True, parse and validate but do not write to the DB.
            **kwargs: Importer-specific keyword arguments (e.g. version_abbr).

        Returns:
            ImportResult with inserted/skipped/error counts.
        """
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Short kebab/snake_case name used for CLI registration."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """One-line description shown in the CLI --help output."""
        ...
