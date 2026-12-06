#!/usr/bin/env python3
"""
OSIS XML to JSON Converter

Converts OSIS XML Bible files to a compact JSON format using sparse representation.
Handles all OSIS elements including verses, Strong's numbers, notes, titles,
translator additions, cross-references, and poetry formatting.

Output Format (sparse representation):
- Verse text is stored as a plain string
- Annotations (Strong's numbers, morphology, etc.) are only stored when present
- Position-based annotations reference word indices in the text
- Empty fields are omitted to minimize file size

Example verse output:
    {
        "type": "verse",
        "osisID": "Gen.1.1",
        "text": "In the beginning God created the heaven and the earth.",
        "annotations": [
            {"pos": 0, "lemma": ["strong:H7225"]},
            {"pos": 2, "lemma": ["strong:H430"]}
        ]
    }

Usage:
    python scripts/convert_osis_to_json.py [--single FILE] [--validate-only]

Options:
    --single FILE     Convert a single file instead of all files
    --validate-only   Only validate XML files, don't convert
    --verbose         Show detailed progress
    --minify          Output minified JSON (no indentation) for smaller files
"""

import argparse
import io
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

# OSIS namespace
OSIS_NS = 'http://www.bibletechnologies.net/2003/OSIS/namespace'
NS = {'osis': OSIS_NS}

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OSISConverter:
    """Converts OSIS XML files to JSON format."""

    def __init__(self, verbose: bool = False, minify: bool = False):
        self.verbose = verbose
        self.minify = minify
        self.errors: list[dict[str, Any]] = []
        self.stats = {
            'files_processed': 0,
            'files_failed': 0,
            'total_books': 0,
            'total_chapters': 0,
            'total_verses': 0
        }

    def convert_file(self, xml_path: Path, output_path: Path) -> bool:
        """
        Convert a single OSIS XML file to JSON.

        Args:
            xml_path: Path to the OSIS XML file
            output_path: Path for the output JSON file

        Returns:
            True if conversion succeeded, False otherwise
        """
        try:
            if self.verbose:
                logger.info(f"Processing: {xml_path}")

            # Parse XML; retry with null-byte stripping if initial parse fails
            try:
                tree = ET.parse(xml_path)
            except ET.ParseError:
                raw = xml_path.read_bytes().replace(b'\x00', b'')
                tree = ET.parse(io.BytesIO(raw))

            root = tree.getroot()

            # Extract data
            json_data = self._extract_bible_data(root, xml_path)

            if json_data is None:
                return False

            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write JSON with proper encoding
            with open(output_path, 'w', encoding='utf-8') as f:
                indent = None if self.minify else 2
                json.dump(json_data, f, ensure_ascii=False, indent=indent, separators=(',', ':') if self.minify else None)

            self.stats['files_processed'] += 1
            return True

        except ET.ParseError as e:
            self._log_error(xml_path, f"XML parse error: {e}")
            return False
        except Exception as e:
            self._log_error(xml_path, f"Conversion error: {e}")
            return False

    def _extract_bible_data(self, root: ET.Element, xml_path: Path) -> dict | None:
        """Extract all Bible data from OSIS XML root element."""
        # Find osisText element
        osis_text = root.find('osis:osisText', NS)
        if osis_text is None:
            # Try without namespace (some files might not use it properly)
            osis_text = root.find('.//osisText')
            if osis_text is None:
                self._log_error(xml_path, "Could not find osisText element")
                return None

        # Extract work metadata
        work_data = self._extract_work_metadata(osis_text, xml_path)

        # Extract books
        books = self._extract_books(osis_text)

        return {
            'work': work_data,
            'books': books
        }

    def _extract_work_metadata(self, osis_text: ET.Element, xml_path: Path) -> dict:
        """Extract work metadata from header."""
        work_data = {
            'osisID': osis_text.get('osisIDWork', ''),
            'type': 'Bible'
        }

        # Try to find header/work element
        header = osis_text.find('osis:header', NS)
        if header is None:
            header = osis_text.find('header')

        if header is not None:
            work = header.find('osis:work', NS)
            if work is None:
                work = header.find('work')

            if work is not None:
                # Extract additional metadata
                for child in work:
                    tag = child.tag.replace(f'{{{OSIS_NS}}}', '')
                    text = self._get_element_text(child)
                    if text:
                        if tag == 'title':
                            work_data['title'] = text
                        elif tag == 'description':
                            work_data['description'] = text
                        elif tag == 'rights':
                            work_data['rights'] = text
                        elif tag == 'language':
                            work_data['language'] = text
                        elif tag == 'publisher':
                            work_data['publisher'] = text
                        elif tag == 'date':
                            work_data['date'] = text
                        elif tag == 'creator':
                            if 'creators' not in work_data:
                                work_data['creators'] = []
                            work_data['creators'].append(text)
                        elif tag == 'source':
                            work_data['source'] = text
                        elif tag == 'identifier':
                            work_data['identifier'] = text
                        elif tag == 'scope':
                            work_data['scope'] = text

        # Get language from osisText attribute if not in work
        if 'language' not in work_data:
            lang = osis_text.get('{http://www.w3.org/XML/1998/namespace}lang')
            if lang:
                work_data['language'] = lang

        return work_data

    def _extract_books(self, osis_text: ET.Element) -> list:
        """Extract all books from the OSIS text."""
        books = []

        # Find all book divs
        for div in osis_text.findall('.//osis:div[@type="book"]', NS):
            book = self._extract_book(div)
            if book:
                books.append(book)
                self.stats['total_books'] += 1

        # Try without namespace if no books found
        if not books:
            for div in osis_text.findall('.//div[@type="book"]'):
                book = self._extract_book(div)
                if book:
                    books.append(book)
                    self.stats['total_books'] += 1

        return books

    def _extract_book(self, book_div: ET.Element) -> dict | None:
        """Extract a single book's data."""
        osis_id = book_div.get('osisID')
        if not osis_id:
            return None

        book_data = {
            'osisID': osis_id,
            'chapters': []
        }

        # Extract chapters
        for chapter in book_div.findall('osis:chapter', NS):
            chapter_data = self._extract_chapter(chapter)
            if chapter_data:
                book_data['chapters'].append(chapter_data)
                self.stats['total_chapters'] += 1

        # Try without namespace
        if not book_data['chapters']:
            for chapter in book_div.findall('chapter'):
                chapter_data = self._extract_chapter(chapter)
                if chapter_data:
                    book_data['chapters'].append(chapter_data)
                    self.stats['total_chapters'] += 1

        return book_data

    def _extract_chapter(self, chapter_elem: ET.Element) -> dict | None:
        """Extract a single chapter's data."""
        osis_id = chapter_elem.get('osisID')
        if not osis_id:
            return None

        chapter_data = {
            'osisID': osis_id,
            'content': []
        }

        # Process all child elements in order
        for elem in chapter_elem:
            content_items = self._process_element(elem)
            chapter_data['content'].extend(content_items)

        return chapter_data

    def _process_element(self, elem: ET.Element) -> list:
        """Process an element and return content items."""
        tag = elem.tag.replace(f'{{{OSIS_NS}}}', '')
        items = []

        if tag == 'verse':
            verse_data = self._extract_verse(elem)
            if verse_data:
                items.append(verse_data)
                self.stats['total_verses'] += 1

        elif tag == 'title':
            text = self._get_element_text(elem)
            if text:
                items.append({
                    'type': 'title',
                    'text': text
                })

        elif tag == 'p':
            # Paragraph - can contain verses
            items.append({'type': 'milestone', 'marker': 'paragraph_start'})
            for child in elem:
                items.extend(self._process_element(child))
            items.append({'type': 'milestone', 'marker': 'paragraph_end'})

        elif tag == 'lg':
            # Line group (poetry)
            items.append({'type': 'milestone', 'marker': 'poetry_start'})
            for child in elem:
                items.extend(self._process_element(child))
            items.append({'type': 'milestone', 'marker': 'poetry_end'})

        elif tag == 'l':
            # Poetry line
            text = self._get_element_text(elem)
            if text:
                items.append({
                    'type': 'line',
                    'text': text
                })

        elif tag == 'div':
            # Nested div - process children
            for child in elem:
                items.extend(self._process_element(child))

        return items

    def _extract_verse(self, verse_elem: ET.Element) -> dict | None:
        """
        Extract a verse using sparse representation.

        Returns a verse with:
        - text: plain text string of the verse
        - annotations: array of position-based annotations (only where data exists)
        - notes: array of notes (only if present)
        - quotes: array of quote ranges (only if present)
        """
        osis_id = verse_elem.get('osisID')
        if not osis_id:
            return None

        # Collect text parts and annotations
        text_parts = []
        annotations = []
        notes = []
        quotes = []
        word_pos = 0

        self._process_verse_element(
            verse_elem, text_parts, annotations, notes, quotes,
            word_pos_ref=[word_pos]
        )

        # Build verse data with only non-empty fields
        verse_data = {
            'type': 'verse',
            'osisID': osis_id,
            'text': ' '.join(text_parts)
        }

        if annotations:
            verse_data['annotations'] = annotations
        if notes:
            verse_data['notes'] = notes
        if quotes:
            verse_data['quotes'] = quotes

        return verse_data

    def _process_verse_element(
        self,
        elem: ET.Element,
        text_parts: list,
        annotations: list,
        notes: list,
        quotes: list,
        word_pos_ref: list,
        current_attrs: dict | None = None
    ) -> None:
        """
        Recursively process verse element content.

        Args:
            elem: XML element to process
            text_parts: list to append text words to
            annotations: list to append annotations to
            notes: list to append notes to
            quotes: list to append quote ranges to
            word_pos_ref: mutable reference to current word position [pos]
            current_attrs: attributes to apply to words (italic, divineName, etc.)
        """
        if current_attrs is None:
            current_attrs = {}

        # Process leading text
        if elem.text:
            text = elem.text.strip()
            if text:
                self._add_text_with_attrs(
                    text, text_parts, annotations, word_pos_ref, current_attrs
                )

        # Process child elements
        for child in elem:
            tag = child.tag.replace(f'{{{OSIS_NS}}}', '')

            if tag == 'w':
                # Word with Strong's numbers
                self._process_word_element(
                    child, text_parts, annotations, word_pos_ref, current_attrs
                )

            elif tag == 'note':
                # Footnote or cross-reference - store with current position
                note_data = self._extract_note_sparse(child, word_pos_ref[0])
                if note_data:
                    notes.append(note_data)

            elif tag == 'transChange':
                # Translator addition - mark as italic/added
                change_type = child.get('type', 'added')
                child_attrs = {**current_attrs, 'italic': True, 'transChange': change_type}
                self._process_verse_element(
                    child, text_parts, annotations, notes, quotes,
                    word_pos_ref, child_attrs
                )
                # Also handle direct text in transChange
                direct_text = child.text
                if direct_text and direct_text.strip() and not list(child):
                    self._add_text_with_attrs(
                        direct_text.strip(), text_parts, annotations,
                        word_pos_ref, child_attrs
                    )

            elif tag == 'q':
                # Quotation (often red letter) - track as range
                start_pos = word_pos_ref[0]
                who = child.get('who', '')
                q_type = child.get('type', '')

                # Process quote content
                self._process_verse_element(
                    child, text_parts, annotations, notes, quotes,
                    word_pos_ref, current_attrs
                )

                end_pos = word_pos_ref[0] - 1
                if end_pos >= start_pos:
                    quote_data = {'start': start_pos, 'end': end_pos}
                    if who:
                        quote_data['who'] = who
                    if q_type:
                        quote_data['type'] = q_type
                    quotes.append(quote_data)

            elif tag == 'reference':
                # Cross-reference in text
                ref_text = self._get_element_text(child)
                if ref_text:
                    start_pos = word_pos_ref[0]
                    self._add_text_with_attrs(
                        ref_text, text_parts, annotations, word_pos_ref, current_attrs
                    )
                    end_pos = word_pos_ref[0] - 1
                    osisRef = child.get('osisRef', '')
                    if osisRef and end_pos >= start_pos:
                        # Add reference annotation to each word in range
                        for pos in range(start_pos, end_pos + 1):
                            self._add_annotation(annotations, pos, {'reference': osisRef})

            elif tag == 'seg':
                # Text segment
                seg_type = child.get('type', '')
                child_attrs = {**current_attrs}
                if seg_type:
                    child_attrs['segType'] = seg_type
                self._process_verse_element(
                    child, text_parts, annotations, notes, quotes,
                    word_pos_ref, child_attrs
                )

            elif tag == 'catchWord':
                # Highlighted keyword
                child_attrs = {**current_attrs, 'catchWord': True}
                text = self._get_element_text(child)
                if text:
                    self._add_text_with_attrs(
                        text, text_parts, annotations, word_pos_ref, child_attrs
                    )

            elif tag == 'hi':
                # Highlighted/formatted text
                hi_type = child.get('type', 'italic')
                child_attrs = {**current_attrs, 'italic': hi_type == 'italic'}
                if hi_type != 'italic':
                    child_attrs['highlightType'] = hi_type
                text = self._get_element_text(child)
                if text:
                    self._add_text_with_attrs(
                        text, text_parts, annotations, word_pos_ref, child_attrs
                    )

            elif tag == 'divineName':
                # Divine name (LORD, etc.)
                child_attrs = {**current_attrs, 'divineName': True}
                text = self._get_element_text(child)
                if text:
                    self._add_text_with_attrs(
                        text, text_parts, annotations, word_pos_ref, child_attrs
                    )

            else:
                # Unknown element - extract text content
                text = self._get_element_text(child)
                if text:
                    self._add_text_with_attrs(
                        text, text_parts, annotations, word_pos_ref, current_attrs
                    )

            # Process trailing text after this element
            if child.tail:
                text = child.tail.strip()
                if text:
                    self._add_text_with_attrs(
                        text, text_parts, annotations, word_pos_ref, current_attrs
                    )

    def _add_text_with_attrs(
        self,
        text: str,
        text_parts: list,
        annotations: list,
        word_pos_ref: list,
        attrs: dict
    ) -> None:
        """Add plain text words, creating annotations only if attrs exist."""
        words = text.split()
        for word in words:
            if word:
                text_parts.append(word)
                if attrs:
                    self._add_annotation(annotations, word_pos_ref[0], attrs.copy())
                word_pos_ref[0] += 1

    def _add_annotation(self, annotations: list, pos: int, attrs: dict) -> None:
        """Add or merge annotation at position."""
        # Check if annotation already exists at this position
        for ann in annotations:
            if ann.get('pos') == pos:
                # Merge attributes
                ann.update(attrs)
                return
        # Create new annotation
        annotations.append({'pos': pos, **attrs})

    def _process_word_element(
        self,
        word_elem: ET.Element,
        text_parts: list,
        annotations: list,
        word_pos_ref: list,
        current_attrs: dict
    ) -> None:
        """Process a <w> element with potential Strong's numbers and morphology."""
        text = self._get_element_text(word_elem)
        if not text:
            return

        # Add each word from the element
        words = text.split()
        for i, word in enumerate(words):
            if not word:
                continue

            text_parts.append(word)
            pos = word_pos_ref[0]

            # Build annotation only if there's actual data
            ann_data = {}

            # Inherit current attributes
            if current_attrs:
                ann_data.update(current_attrs)

            # Only add lemma/morph to first word (they apply to the phrase)
            if i == 0:
                # Parse lemma (Strong's numbers)
                lemma = word_elem.get('lemma')
                if lemma:
                    lemma_parts = [p for p in lemma.split() if p]
                    if lemma_parts:
                        ann_data['lemma'] = lemma_parts

                # Parse morphology
                morph = word_elem.get('morph')
                if morph:
                    morph_parts = [p for p in morph.split() if p]
                    if morph_parts:
                        ann_data['morph'] = morph_parts

                # Check for gloss
                gloss = word_elem.get('gloss')
                if gloss:
                    ann_data['gloss'] = gloss

            # Only create annotation if there's actual data
            if ann_data:
                self._add_annotation(annotations, pos, ann_data)

            word_pos_ref[0] += 1

    def _extract_note_sparse(self, note_elem: ET.Element, position: int) -> dict | None:
        """Extract a note with only non-empty fields."""
        note_data = {'pos': position}

        # Only add fields that have values
        osis_id = note_elem.get('osisID')
        if osis_id:
            note_data['osisID'] = osis_id

        note_type = note_elem.get('type')
        if note_type:
            note_data['noteType'] = note_type

        osis_ref = note_elem.get('osisRef')
        if osis_ref:
            note_data['osisRef'] = osis_ref

        content = self._get_element_text(note_elem)
        if content:
            note_data['content'] = content

        # Only return if there's meaningful content beyond position
        if len(note_data) > 1:
            return note_data
        return None

    def _get_element_text(self, elem: ET.Element) -> str:
        """Get all text content from an element, including nested elements."""
        return ''.join(elem.itertext()).strip()

    def _log_error(self, file_path: Path, message: str):
        """Log an error for a file."""
        self.errors.append({
            'file': str(file_path),
            'error': message
        })
        self.stats['files_failed'] += 1
        logger.error(f"{file_path}: {message}")

    def validate_file(self, xml_path: Path) -> bool:
        """Validate an OSIS XML file without converting."""
        try:
            try:
                tree = ET.parse(xml_path)
            except ET.ParseError:
                raw = xml_path.read_bytes().replace(b'\x00', b'')
                tree = ET.parse(io.BytesIO(raw))
            root = tree.getroot()

            # Check for required structure
            osis_text = root.find('osis:osisText', NS)
            if osis_text is None:
                osis_text = root.find('.//osisText')

            if osis_text is None:
                logger.warning(f"{xml_path}: Missing osisText element")
                return False

            # Count books and verses
            books = osis_text.findall('.//osis:div[@type="book"]', NS)
            if not books:
                books = osis_text.findall('.//div[@type="book"]')

            if not books:
                logger.warning(f"{xml_path}: No books found")
                return False

            verse_count = len(osis_text.findall('.//osis:verse', NS))
            if verse_count == 0:
                verse_count = len(osis_text.findall('.//verse'))

            logger.info(f"{xml_path}: Valid - {len(books)} books, {verse_count} verses")
            return True

        except ET.ParseError as e:
            logger.error(f"{xml_path}: Invalid XML - {e}")
            return False
        except Exception as e:
            logger.error(f"{xml_path}: Validation error - {e}")
            return False

    def get_report(self) -> dict:
        """Get a summary report of the conversion."""
        return {
            'stats': self.stats,
            'errors': self.errors
        }


def find_osis_files(source_dir: Path) -> list[tuple[Path, str, str]]:
    """
    Find all OSIS XML files and determine their output paths.

    Returns:
        List of tuples: (xml_path, language_code, version_name)
    """
    files = []

    for lang_dir in source_dir.iterdir():
        if not lang_dir.is_dir() or lang_dir.name.startswith('.'):
            continue

        language = lang_dir.name

        for xml_file in lang_dir.glob('*.xml'):
            version = xml_file.stem
            files.append((xml_file, language, version))

    return sorted(files)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Convert OSIS XML Bible files to JSON format'
    )
    parser.add_argument(
        '--single',
        type=str,
        help='Convert a single file instead of all files'
    )
    parser.add_argument(
        '--validate-only',
        action='store_true',
        help='Only validate XML files, do not convert'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Show detailed progress'
    )
    parser.add_argument(
        '--source-dir',
        type=str,
        default='sourceMaterials/osis-bibles',
        help='Source directory containing OSIS XML files'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='convertedJson/bibles',
        help='Output directory for JSON files'
    )
    parser.add_argument(
        '--minify',
        action='store_true',
        help='Output minified JSON (no indentation) for smaller file sizes'
    )

    args = parser.parse_args()

    # Get project root (script is in scripts/ directory)
    script_dir = Path(__file__).parent
    project_root = script_dir.parent

    source_dir = project_root / args.source_dir
    output_dir = project_root / args.output_dir

    if not source_dir.exists():
        logger.error(f"Source directory not found: {source_dir}")
        sys.exit(1)

    converter = OSISConverter(verbose=args.verbose, minify=args.minify)

    if args.single:
        # Convert single file
        xml_path = Path(args.single)
        if not xml_path.is_absolute():
            xml_path = project_root / xml_path

        if not xml_path.exists():
            logger.error(f"File not found: {xml_path}")
            sys.exit(1)

        if args.validate_only:
            success = converter.validate_file(xml_path)
        else:
            # Determine output path
            rel_path = xml_path.relative_to(source_dir)
            output_path = output_dir / rel_path.parent / f"{xml_path.stem}.json"
            success = converter.convert_file(xml_path, output_path)
            if success:
                logger.info(f"Output written to: {output_path}")
    else:
        # Process all files
        files = find_osis_files(source_dir)
        logger.info(f"Found {len(files)} OSIS XML files to process")

        for xml_path, language, version in files:
            if args.validate_only:
                converter.validate_file(xml_path)
            else:
                output_path = output_dir / language / f"{version}.json"
                converter.convert_file(xml_path, output_path)

    # Print report
    report = converter.get_report()
    print("\n" + "=" * 60)
    print("Conversion Report")
    print("=" * 60)
    print(f"Files processed: {report['stats']['files_processed']}")
    print(f"Files failed: {report['stats']['files_failed']}")
    print(f"Total books: {report['stats']['total_books']}")
    print(f"Total chapters: {report['stats']['total_chapters']}")
    print(f"Total verses: {report['stats']['total_verses']}")

    if report['errors']:
        print(f"\nErrors ({len(report['errors'])}):")
        for error in report['errors']:
            print(f"  - {error['file']}: {error['error']}")

    # Write report to file
    report_path = output_dir / 'conversion_report.json'
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to: {report_path}")

    # Exit with error code if there were failures
    if report['stats']['files_failed'] > 0:
        sys.exit(1)


if __name__ == '__main__':
    main()
