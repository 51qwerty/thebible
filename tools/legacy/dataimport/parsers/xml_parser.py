"""
XML/OSIS file parser for the dataimport system.

Yields one dict per XML element in the tree (depth-first).  Each dict
contains the element's tag, attrib dict, and text content.  This generic
parser is suitable for exploratory use; importers that need structured
OSIS data should parse the XML directly.
"""

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterator

from scripts.dataimport.base import BaseParser


class XmlParser(BaseParser):
    """
    Parse an XML (or OSIS) file into a stream of element dicts.

    Each element in the XML tree yields a record with:
    - ``tag``: The element tag (namespace-stripped for readability).
    - ``attrib``: The element's attribute dict.
    - ``text``: Stripped text content, or empty string.
    - ``tail``: Stripped tail text after the element, or empty string.

    Example record for ``<item id="1">content</item>``::

        {
            'tag': 'item',
            'attrib': {'id': '1'},
            'text': 'content',
            'tail': '',
        }

    Raises:
        FileNotFoundError: When the file does not exist.
        ValueError: When the file content is not valid XML.
    """

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        """Return supported file extensions."""
        return ('.xml', '.osis')

    def parse(self, file_path: Path) -> Iterator[dict]:
        """
        Yield one dict per XML element (depth-first traversal).

        Args:
            file_path: Path to the .xml or .osis source file.

        Yields:
            dict: One record per element with tag, attrib, text, tail.

        Raises:
            FileNotFoundError: When *file_path* does not exist.
            ValueError: When the file is not valid XML.
        """
        if not file_path.exists():
            raise FileNotFoundError(
                f"XML source file not found: {file_path}"
            )

        try:
            tree = ET.parse(str(file_path))
        except ET.ParseError as exc:
            raise ValueError(
                f"Invalid XML in {file_path}: {exc}"
            ) from exc

        root = tree.getroot()
        yield from self._iter_elements(root)

    def _iter_elements(self, element: ET.Element) -> Iterator[dict]:
        """Recursively yield dicts for *element* and all its descendants."""
        # Strip namespace prefix from tag for cleaner keys
        tag = element.tag
        if '}' in tag:
            tag = tag.split('}', 1)[1]

        yield {
            'tag': tag,
            'attrib': dict(element.attrib),
            'text': (element.text or '').strip(),
            'tail': (element.tail or '').strip(),
        }

        for child in element:
            yield from self._iter_elements(child)
