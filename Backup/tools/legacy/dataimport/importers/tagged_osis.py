"""
Tagged OSIS importer — exact-tier word alignment from Strong's-tagged bibles.

Reads an OSIS XML file whose verses carry <w lemma='strong:…'> markup
(Elberfelder 1905/1871-NT German, Synodal Russian, and any future tagged
text) and produces:

1. bible_version + bible_verse rows (delegated to OsisVerseImporter),
2. bible_word rows for EVERY word of every verse (tagged or not), so the
   widget's click-to-lexicon and aligned tiles share one tokenization,
3. version_word_alignment rows (source='tagged', confidence=1.0) by joining
   each tagged word group to STEPBible canonical positions
   (original_word_alignment) with the shared nth-occurrence rule.

Format facts (verified against the elb/rusvzh files):
- The 'H' Strong's prefix is used for BOTH testaments; the book's testament
  decides the sign (NT → negative/Greek, OT → positive/Hebrew).
- Lexical ranges: Hebrew 1-8674, Greek 1-5624. Larger numbers are TVM
  grammar codes and are dropped.
- A <w> element may contain several words; they share its lemma and form one
  trans range. Untagged words appear as bare text/tails between <w> elements.

Verses with no canonical (OWA) rows at the same coordinates are skipped —
they render as the widget's honest canonical-line fallback. Synodal Psalms
(Septuagint versification) largely fall into this bucket; a versification
map is future work.

Spec: docs/superpowers/specs/2026-06-11-bible-widget-alignment-design.md
"""

import logging
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult
from scripts.dataimport.alignment_util import nth_occurrence_align
from scripts.dataimport.importers.osis_verse import OsisVerseImporter, _tag

logger = logging.getLogger(__name__)

HEBREW_LEXICAL_MAX = 8674   # Strong's H1..H8674; beyond = TVM grammar codes
GREEK_LEXICAL_MAX = 5624    # Strong's G1..G5624; beyond = TVM grammar codes


class TaggedOsisImporter(BaseImporter):
    """Import tagged-OSIS word alignments into version_word_alignment."""

    BATCH_SIZE = 500

    @property
    def name(self) -> str:
        return 'tagged_osis'

    @property
    def description(self) -> str:
        return ("Import Strong's-tagged OSIS bible as exact word alignment "
                "(verses + bible_word + version_word_alignment)")

    # ------------------------------------------------------------------
    # Pure parsing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_strongs_tokens(lemma: str, testament: str) -> list[int]:
        """Extract signed lexical Strong's IDs from a lemma attribute.

        The sign comes from *testament* ('NT' → negative/Greek), never from
        the H/G letter — these files tag Greek words with H prefixes.
        TVM grammar codes (beyond the lexical ranges) are dropped.
        """
        ids: list[int] = []
        lexical_max = GREEK_LEXICAL_MAX if testament == 'NT' else HEBREW_LEXICAL_MAX
        for token in lemma.split():
            if not token.startswith('strong:'):
                continue
            raw = token[len('strong:'):]
            if not raw or raw[0].upper() not in ('H', 'G'):
                continue
            digits = raw[1:].lstrip('0') or '0'
            try:
                num = int(digits)
            except ValueError:
                continue
            if num < 1 or num > lexical_max:
                continue
            ids.append(-num if testament == 'NT' else num)
        return ids

    @staticmethod
    def _verse_tokens(verse_el: ET.Element) -> list[tuple[str, str | None, int | None]]:
        """Walk a <verse> element in document order.

        Returns [(word, lemma_or_None, group_or_None), ...] where each
        whitespace-separated word of the verse appears once, in reading
        order. Words inside a <w> element carry its lemma attribute and a
        1-based group id unique to that <w> ELEMENT — adjacent <w> elements
        with equal lemma strings are distinct occurrences and must keep
        distinct groups (the nth-occurrence join depends on it). Bare text
        and tails carry (None, None).
        """
        tokens: list[tuple[str, str | None, int | None]] = []
        group = 0

        def _add(text: str | None, lemma: str | None, grp: int | None) -> None:
            for word in (text or '').split():
                tokens.append((word, lemma, grp))

        _add(verse_el.text, None, None)
        for child in verse_el:
            if child.tag == _tag('w'):
                group += 1
                _add(''.join(child.itertext()), child.get('lemma'), group)
            else:
                _add(''.join(child.itertext()), None, None)
            _add(child.tail, None, None)
        return tokens

    # ------------------------------------------------------------------
    # Import pipeline
    # ------------------------------------------------------------------

    def run(self, file_path: Path, dry_run: bool = False, **kwargs) -> ImportResult:
        """Import verses, words and tagged alignment from one OSIS file.

        Counts: inserted = version_word_alignment rows written;
        skipped = verses with no canonical OWA rows at the same coordinates
        plus verses with no tagged words; warnings collect dropped-Strong's
        notes.
        """
        from extensions import db
        from modules.bible_study.models import (
            BibleBook, BibleStrongs, BibleVersion, BibleWord,
            OriginalWordAlignment, VersionWordAlignment,
        )

        result = ImportResult()
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f'Source path not found: {file_path}')

        # 1. Verses + version (delegated). In dry-run delegate too (it
        #    writes nothing) just to validate the file parses.
        verse_result = OsisVerseImporter().run(file_path, dry_run=dry_run, **kwargs)
        result.warnings.extend(verse_result.warnings)
        if dry_run:
            # Without a persisted version/verses we cannot meaningfully
            # count alignment rows; report parse stats only.
            result.skipped = verse_result.inserted + verse_result.skipped
            return result

        # 2. Re-read the file for the word/alignment pass.
        tree = ET.parse(file_path)
        osis_text_el = tree.getroot().find(f'.//{_tag("osisText")}')
        if osis_text_el is None:
            raise ValueError('No <osisText> element found')
        # OsisVerseImporter normalizes abbreviations to upper case.
        abbreviation = (kwargs.get('abbreviation')
                        or osis_text_el.get('osisIDWork', '')).upper()
        version = BibleVersion.query.filter_by(abbreviation=abbreviation).one()

        book_rows = db.session.query(
            BibleBook.abbreviation, BibleBook.id, BibleBook.testament).all()
        book_map = {abbr: (bid, testament) for abbr, bid, testament in book_rows}
        valid_strongs = frozenset(
            row[0] for row in db.session.query(BibleStrongs.strongs_id).all())

        dropped_strongs = 0
        for verse_el in osis_text_el.iter(_tag('verse')):
            parts = verse_el.get('osisID', '').split('.')
            if len(parts) != 3 or parts[0] not in book_map:
                continue
            book_id, testament = book_map[parts[0]]
            try:
                chapter, verse = int(parts[1]), int(parts[2])
            except ValueError:
                continue

            tokens = self._verse_tokens(verse_el)
            if not tokens:
                continue

            # 2a. BibleWord backfill for every word (tagged or not).
            word_rows = [
                dict(version_id=version.id, book_id=book_id,
                     chapter=chapter, verse=verse,
                     word_position=i, text=word[:30])
                for i, (word, _lemma, _grp) in enumerate(tokens, start=1)
            ]
            self._upsert_words(db, BibleWord, word_rows)

            # 2b. Tagged groups -> entries for the nth-occurrence join.
            #     Words sharing one <w> element share a group id and form
            #     one trans range; adjacent <w> elements with equal lemmas
            #     stay distinct occurrences (distinct group ids).
            entries: list[tuple[int, int, int]] = []
            i = 0
            while i < len(tokens):
                _word, lemma, grp = tokens[i]
                if grp is None:
                    i += 1
                    continue
                j = i
                while j + 1 < len(tokens) and tokens[j + 1][2] == grp:
                    j += 1
                strongs_ids = self._parse_strongs_tokens(lemma, testament)
                strongs_ids = [s for s in strongs_ids if s in valid_strongs]
                if not strongs_ids:
                    dropped_strongs += 1
                else:
                    # First lexical Strong's anchors the group.
                    entries.append((strongs_ids[0], i + 1, j + 1))
                i = j + 1

            if not entries:
                result.skipped += 1
                continue

            owa = (db.session.query(OriginalWordAlignment.position,
                                    OriginalWordAlignment.strongs_id)
                   .filter_by(book_id=book_id, chapter=chapter, verse=verse)
                   .order_by(OriginalWordAlignment.position).all())
            if not owa:
                result.skipped += 1
                continue

            aligned, untranslated = nth_occurrence_align(entries, owa)
            new_rows = [
                dict(version_id=version.id, book_id=book_id,
                     chapter=chapter, verse=verse,
                     orig_start=pos, orig_end=pos,
                     trans_start=t_start, trans_end=t_end,
                     source='tagged', confidence=1.0)
                for pos, t_start, t_end in aligned
            ] + [
                dict(version_id=version.id, book_id=book_id,
                     chapter=chapter, verse=verse,
                     orig_start=pos, orig_end=pos,
                     trans_start=None, trans_end=None,
                     source='tagged', confidence=1.0)
                for pos in untranslated
            ]
            (VersionWordAlignment.query
             .filter_by(version_id=version.id, book_id=book_id,
                        chapter=chapter, verse=verse, source='tagged')
             .delete(synchronize_session=False))
            db.session.bulk_insert_mappings(VersionWordAlignment, new_rows)
            db.session.commit()
            result.inserted += len(new_rows)

        if dropped_strongs:
            result.warnings.append(
                f'{dropped_strongs} tagged word group(s) dropped — Strong\'s '
                f'ID unknown or grammar-code-only')
        db.session.commit()
        return result

    @staticmethod
    def _upsert_words(db, BibleWord, word_rows: list[dict]) -> None:
        """Insert word rows, ignoring duplicates on _word_unique (idempotent
        rerun). Dialect-aware like OsisVerseImporter._flush_batch."""
        if not word_rows:
            return
        if db.engine.dialect.name == 'postgresql':
            from sqlalchemy.dialects.postgresql import insert as insert_fn
        else:
            from sqlalchemy.dialects.sqlite import insert as insert_fn
        stmt = insert_fn(BibleWord.__table__).values(word_rows)
        stmt = stmt.on_conflict_do_nothing()
        db.session.execute(stmt)
        db.session.flush()
