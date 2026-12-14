"""
Plain-text file parser for the dataimport system.

Yields one dict per non-empty line with the line number and stripped text.
"""

from pathlib import Path
from typing import Iterator

from scripts.dataimport.base import BaseParser


class TxtParser(BaseParser):
    """
    Parse a plain-text file into a stream of line dicts.

    Blank lines (after stripping) are silently skipped.

    Each yielded record has the form::

        {'line_number': 3, 'line': 'some text content'}

    Raises:
        FileNotFoundError: When the file does not exist.
    """

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        """Return supported file extensions."""
        return ('.txt',)

    def parse(self, file_path: Path) -> Iterator[dict]:
        """
        Yield one dict per non-empty line in the file.

        Args:
            file_path: Path to the plain-text source file.

        Yields:
            dict: ``{'line_number': int, 'line': str}`` for each non-blank line.

        Raises:
            FileNotFoundError: When *file_path* does not exist.
        """
        if not file_path.exists():
            raise FileNotFoundError(
                f"Text source file not found: {file_path}"
            )

        line_number = 0
        with open(file_path, encoding='utf-8') as fh:
            for raw_line in fh:
                line_number += 1
                stripped = raw_line.strip()
                if stripped:
                    yield {'line_number': line_number, 'line': stripped}
