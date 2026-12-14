"""
Commentary Markdown Parser — Layer 1 (format-agnostic).

Parses Markdown commentary files structured as:
- Optional YAML frontmatter between --- delimiters
- Body split on ## headings into sections
- Each section has a heading and body text

Returns CommentaryChapter objects containing CommentarySection dataclasses.
This layer knows nothing about Matthew Henry specifically — that is Layer 2.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


VERSE_RANGE_RE = re.compile(
    r'[Vv]erses?\s+'
    r'(?P<start>\d+)'
    r'(?:[,\s]*[-\u2013\u2014]\s*(?P<end>\d+))?'
)


@dataclass
class CommentarySection:
    """One parsed section of a commentary chapter."""
    section_title:  str
    verse_start:    Optional[int]
    verse_end:      Optional[int]
    content:        str
    content_format: str = 'plaintext'


@dataclass
class CommentaryChapter:
    """One parsed chapter file."""
    book_slug:   str
    chapter:     int
    frontmatter: dict
    sections:    list[CommentarySection] = field(default_factory=list)


class CommentaryMarkdownParser:
    """
    Format-agnostic parser for Markdown commentary files.

    Each file represents one chapter. Sections are delimited by ## headings.
    Returns a CommentaryChapter with zero or more CommentarySection entries.
    """

    def parse_file(self, path: str | Path) -> CommentaryChapter:
        """Parse a single Markdown file. Raises ValueError on malformed input."""
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Commentary file not found: {p}")
        text = p.read_text(encoding='utf-8')
        # Derive book_slug and chapter from path (e.g. volume-1/genesis/chapter-1.md)
        book_slug, chapter = self._path_info(p)
        return self.parse_string(text, book_slug=book_slug, chapter=chapter)

    def parse_string(self, text: str, book_slug: str = '',
                     chapter: int = 0) -> CommentaryChapter:
        """Parse raw Markdown text. Useful for unit testing."""
        frontmatter, body = self._split_frontmatter(text)
        raw_sections = self._split_sections(body)
        sections = []
        for heading, content in raw_sections:
            verse_start, verse_end = self._parse_verse_range(heading)
            sections.append(CommentarySection(
                section_title=heading,
                verse_start=verse_start,
                verse_end=verse_end,
                content=content,
                content_format='plaintext',
            ))
        return CommentaryChapter(
            book_slug=book_slug,
            chapter=chapter,
            frontmatter=frontmatter,
            sections=sections,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    _PATH_RE = re.compile(r'volume-\d+/(?P<slug>[^/]+)/chapter-(?P<ch>\d+)\.md$')

    def _path_info(self, path: Path) -> tuple[str, int]:
        m = self._PATH_RE.search(path.as_posix())
        if not m:
            return path.parent.name, 0
        return m.group('slug'), int(m.group('ch'))

    def _split_frontmatter(self, text: str) -> tuple[dict, str]:
        """Extract YAML frontmatter (between --- delimiters) and return (meta, body)."""
        if not text.startswith('---'):
            return {}, text
        end = text.find('\n---', 3)
        if end == -1:
            return {}, text
        fm_text = text[3:end].strip()
        body = text[end + 4:].lstrip('\n')
        meta: dict = {}
        for line in fm_text.splitlines():
            if ':' in line:
                k, _, v = line.partition(':')
                meta[k.strip()] = v.strip()
        return meta, body

    def _split_sections(self, body: str) -> list[tuple[str, str]]:
        """Split body on ## headings. Returns list of (heading, content) tuples."""
        sections: list[tuple[str, str]] = []
        current_heading = ''
        current_lines: list[str] = []

        for line in body.splitlines(keepends=True):
            if line.startswith('## '):
                if current_lines or current_heading:
                    sections.append((current_heading, ''.join(current_lines).strip()))
                current_heading = line[3:].strip().rstrip('.')
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines or current_heading:
            sections.append((current_heading, ''.join(current_lines).strip()))

        return sections

    def _parse_verse_range(self, heading: str) -> tuple[Optional[int], Optional[int]]:
        """Parse verse range from a section heading. Returns (start, end) or (None, None)."""
        m = VERSE_RANGE_RE.search(heading)
        if not m:
            return None, None
        start = int(m.group('start'))
        end = int(m.group('end')) if m.group('end') else start
        return start, end
