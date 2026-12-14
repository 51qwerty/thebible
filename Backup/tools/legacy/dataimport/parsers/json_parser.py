"""
JSON file parser for the dataimport system.

Handles both flat dicts ({"word": "definition", ...}) and dict-of-dicts
({"H1": {"word": "ab", ...}, "H2": {...}}), injecting each top-level key
as a "key" field in every yielded record.
"""

import json
from pathlib import Path
from typing import Iterator

from scripts.dataimport.base import BaseParser


class JsonParser(BaseParser):
    """
    Parse a JSON file into a stream of record dicts.

    The parser expects the top-level JSON value to be a ``dict``.  Each
    key-value pair in that dict becomes one yielded record with the
    top-level key injected as ``record['key']``.

    Supported JSON shapes
    ---------------------
    Flat dict (e.g. Webster's dictionary)::

        {"grace": "Unmerited favour.", "mercy": "Compassion."}

    Yields: ``{'key': 'grace', 'value': 'Unmerited favour.'}``

    Dict-of-dicts (e.g. Strong's)::

        {"H1": {"word": "ab", "def": "father"}, ...}

    Yields: ``{'key': 'H1', 'word': 'ab', 'def': 'father'}``

    Raises:
        FileNotFoundError: When the file does not exist.
        ValueError: When the file content is not valid JSON or the top-level
            value is not a dict.
    """

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        """Return supported file extensions."""
        return ('.json',)

    def parse(self, file_path: Path) -> Iterator[dict]:
        """
        Yield one dict per top-level entry in the JSON file.

        Args:
            file_path: Path to the .json source file.

        Yields:
            dict: One record per key-value pair, with 'key' always present.

        Raises:
            FileNotFoundError: When *file_path* does not exist.
            ValueError: When the file is not valid JSON or not a dict.
        """
        if not file_path.exists():
            raise FileNotFoundError(
                f"JSON source file not found: {file_path}"
            )

        try:
            with open(file_path, encoding='utf-8') as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON in {file_path}: {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise ValueError(
                f"Expected a top-level JSON object (dict), "
                f"got {type(data).__name__} in {file_path}"
            )

        for key, value in data.items():
            if isinstance(value, dict):
                # Dict-of-dicts: merge the nested dict with the key
                record = dict(value)
                record['key'] = key
            else:
                # Flat dict: wrap the scalar value
                record = {'key': key, 'value': value}
            yield record
