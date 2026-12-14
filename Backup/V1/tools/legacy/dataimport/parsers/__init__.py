"""
Parsers sub-package for the dataimport system.

Available parsers:
- JsonParser  — parses JSON files (flat dict or dict-of-dicts)
- XmlParser   — parses generic XML files
- TxtParser   — parses plain-text files (one record per line)
"""

from .json_parser import JsonParser
from .xml_parser import XmlParser
from .txt_parser import TxtParser

__all__ = ['JsonParser', 'XmlParser', 'TxtParser']
