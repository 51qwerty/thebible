"""Open Multilingual Wordnet (OMW) importer.

Reads a WN-LMF 1.4 XML file (or a .tar.xz archive containing one) and
populates the ``dictionary_entry`` table.

Source format (WN-LMF 1.4):

    <LexicalResource>
      <Lexicon id="omw-el" language="el" ...>
        <LexicalEntry id="...">
          <Lemma writtenForm="θεός" partOfSpeech="n"/>
          <Sense synset="omw-el-00001740-n"/>
        </LexicalEntry>
        ...
        <Synset id="omw-el-00001740-n" ili="i66786" partOfSpeech="n">
          <Definition>a supreme being</Definition>
        </Synset>
      </Lexicon>
    </LexicalResource>

Each (writtenForm, Synset) pair becomes one DictionaryEntry row.
Words with multiple senses produce multiple rows (one per ILI concept).

Download OMW language packs from https://omwn.org/omw1.html
    e.g.  wget https://lr.soh.ntu.edu.sg/omw/public/omw2/omw-el-2.0.tar.xz

Usage::

    python scripts/run_import.py omw \\
        sourceMaterials/multi-language-dictionary/omw-el-2.0.tar.xz
    # or an extracted XML directly:
    python scripts/run_import.py omw \\
        sourceMaterials/multi-language-dictionary/omw-el.xml
"""

import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterator

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

# OMW WN-LMF XML namespace (some packs include it, some don't)
_NS_MAP = {
    'dc': 'http://purl.org/dc/elements/1.1/',
}


def _find_xml_in_archive(archive_path: Path) -> Path:
    """Extract the first .xml file from a tar.xz archive into a temp dir."""
    tmp = Path(tempfile.mkdtemp(prefix='omw_'))
    with tarfile.open(archive_path, 'r:xz') as tf:
        xml_members = [m for m in tf.getmembers() if m.name.endswith('.xml')]
        if not xml_members:
            raise ValueError(f"No .xml file found in {archive_path}")
        tf.extract(xml_members[0], path=tmp, filter='data')
        return tmp / xml_members[0].name


def _iter_entries(xml_path: Path) -> Iterator[dict]:
    """
    Yield one dict per (LexicalEntry, Synset) pair.

    Keys: language_code, word, part_of_speech, definition, ili, source
    """
    tree = ET.parse(xml_path)
    root = tree.getroot()

    # Support both namespaced and non-namespaced roots
    lexicons = root.findall('Lexicon')
    if not lexicons:
        lexicons = root.findall('{*}Lexicon')

    for lexicon in lexicons:
        lang   = lexicon.get('language', '')
        source = lexicon.get('id', 'omw')

        if not lang:
            continue

        # ── Build synset_id → (ili, definition, pos) map ──────────────────
        synset_map: dict[str, tuple[str | None, str | None, str | None]] = {}
        for synset in lexicon.findall('Synset'):
            sid   = synset.get('id', '')
            ili   = synset.get('ili')
            pos   = synset.get('partOfSpeech')
            if ili == 'in':   # WN-LMF sentinel: "in progress" / no ILI yet
                ili = None
            defn_el = synset.find('Definition')
            defn    = defn_el.text.strip() if defn_el is not None and defn_el.text else None
            synset_map[sid] = (ili, defn, pos)

        # ── Yield one record per (LexicalEntry × Sense) ───────────────────
        for entry in lexicon.findall('LexicalEntry'):
            lemma_el = entry.find('Lemma')
            if lemma_el is None:
                continue

            written_form = (lemma_el.get('writtenForm') or '').strip()
            pos          = lemma_el.get('partOfSpeech') or None
            if not written_form:
                continue

            senses = entry.findall('Sense')
            if not senses:
                # Entry with no senses: yield without definition
                yield {
                    'language_code':  lang,
                    'word':           written_form,
                    'part_of_speech': pos,
                    'definition':     None,
                    'ili':            None,
                    'source':         source,
                }
                continue

            for sense in senses:
                synset_id = sense.get('synset', '')
                ili, defn, s_pos = synset_map.get(synset_id, (None, None, None))
                yield {
                    'language_code':  lang,
                    'word':           written_form,
                    'part_of_speech': pos or s_pos,
                    'definition':     defn,
                    'ili':            ili,
                    'source':         source,
                }


class OmwImporter(BaseImporter):
    """Import an OMW WN-LMF 1.4 language pack into ``dictionary_entry``.

    Accepts:
    - A ``.tar.xz`` archive (e.g. ``omw-el-2.0.tar.xz``)
    - An extracted ``.xml`` file
    - A directory containing exactly one ``.xml`` file

    Duplicate rows (same language_code + word + ili) are skipped on
    re-import using a pre-built existence set.
    """

    @property
    def name(self) -> str:
        return 'omw'

    @property
    def description(self) -> str:
        return 'Import an OMW WN-LMF 1.4 language pack into dictionary_entry'

    def run(
        self,
        source_path: Path,
        dry_run: bool = False,
        **kwargs,
    ) -> ImportResult:
        """
        Execute the OMW dictionary import.

        Args:
            source_path: Path to a ``.tar.xz`` archive, ``.xml`` file,
                         or directory containing the XML.
            dry_run: Parse without writing to the database.
            **kwargs: Unused.

        Returns:
            ImportResult with inserted/skipped/error counts.
        """
        result = ImportResult()

        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {source_path}")

        # ── Resolve XML path ───────────────────────────────────────────────
        xml_path: Path
        if source_path.suffix == '.xz':
            xml_path = _find_xml_in_archive(source_path)
        elif source_path.suffix == '.xml':
            xml_path = source_path
        elif source_path.is_dir():
            xmls = list(source_path.glob('*.xml'))
            if not xmls:
                raise ValueError(f"No .xml file found in {source_path}")
            xml_path = xmls[0]
        else:
            raise ValueError(
                f"Unsupported source: {source_path}. "
                "Expected .tar.xz, .xml, or a directory."
            )

        # ── Dry run: count only ────────────────────────────────────────────
        if dry_run:
            for _ in _iter_entries(xml_path):
                result.skipped += 1
            return result

        # ── Live run ───────────────────────────────────────────────────────
        from extensions import db
        from modules.bible_study.models import DictionaryEntry

        # Pre-build existence key set: (lang, word, ili_or_empty)
        existing: set[tuple[str, str, str]] = {
            (row.language_code, row.word.lower(), row.ili or '')
            for row in DictionaryEntry.query
            .with_entities(
                DictionaryEntry.language_code,
                DictionaryEntry.word,
                DictionaryEntry.ili,
            )
            .all()
        }

        batch: list[DictionaryEntry] = []

        for rec in _iter_entries(xml_path):
            key = (rec['language_code'], rec['word'].lower(), rec['ili'] or '')
            if key in existing:
                result.skipped += 1
                continue

            entry = DictionaryEntry(
                language_code  = rec['language_code'],
                word           = rec['word'][:200],
                part_of_speech = (rec['part_of_speech'] or '')[:5] or None,
                definition     = rec['definition'],
                ili            = (rec['ili'] or '')[:20] or None,
                source         = rec['source'][:30],
            )
            batch.append(entry)
            existing.add(key)

            if len(batch) >= self.BATCH_SIZE:
                db.session.bulk_save_objects(batch)
                db.session.commit()
                result.inserted += len(batch)
                batch = []

        if batch:
            db.session.bulk_save_objects(batch)
            db.session.commit()
            result.inserted += len(batch)

        return result


if __name__ == '__main__':
    import argparse
    from pathlib import Path as _Path

    parser = argparse.ArgumentParser(description=OmwImporter().description)
    parser.add_argument('source', type=_Path,
                        help='Path to OMW .tar.xz archive or .xml file')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    from app import create_app
    app = create_app()
    with app.app_context():
        result = OmwImporter().run(args.source, dry_run=args.dry_run)
        print(result)
