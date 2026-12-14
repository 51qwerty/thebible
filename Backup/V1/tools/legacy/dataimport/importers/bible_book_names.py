"""Seed localised Bible book names into the bible_book_name table.

Covers Greek (el), Hebrew (he), Latin (la), and Spanish (es).
Designed to be idempotent — uses INSERT … ON CONFLICT DO NOTHING.

Run via:
    python scripts/run_import.py --importer bible_book_names
or directly:
    python scripts/dataimport/importers/bible_book_names.py

Sources / authority:
  el  — Septuagint (LXX) / Greek NT manuscript traditions
  he  — Masoretic Text / traditional Hebrew Torah names
  la  — Vulgate (Jerome's Latin)
  es  — Spanish common Bible nomenclature (Reina-Valera tradition)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from scripts.dataimport.base import BaseImporter, ImportResult

# ---------------------------------------------------------------------------
# Seed data  key = canonical English abbreviation (matches BibleBook.abbreviation)
# Each entry: (language_code, localised_name, localised_abbreviation | None)
# ---------------------------------------------------------------------------
BOOK_NAMES: dict[str, list[tuple[str, str, str | None]]] = {
    # ── Genesis ──
    'Gen': [
        ('el', 'Γένεσις',             'Γεν'),
        ('he', 'בְּרֵאשִׁית',         'בר'),
        ('la', 'Genesis',              'Gen'),
        ('es', 'Génesis',              'Gén'),
    ],
    # ── Exodus ──
    'Exod': [
        ('el', 'Ἔξοδος',              'Εξ'),
        ('he', 'שְׁמוֹת',             'שמ'),
        ('la', 'Exodus',               'Exod'),
        ('es', 'Éxodo',                'Éx'),
    ],
    # ── Leviticus ──
    'Lev': [
        ('el', 'Λευϊτικόν',           'Λευ'),
        ('he', 'וַיִּקְרָא',          'ויק'),
        ('la', 'Leviticus',            'Lev'),
        ('es', 'Levítico',             'Lev'),
    ],
    # ── Numbers ──
    'Num': [
        ('el', 'Ἀριθμοί',             'Αρ'),
        ('he', 'בְּמִדְבַּר',         'במ'),
        ('la', 'Numeri',               'Num'),
        ('es', 'Números',              'Nm'),
    ],
    # ── Deuteronomy ──
    'Deut': [
        ('el', 'Δευτερονόμιον',       'Δτ'),
        ('he', 'דְּבָרִים',           'דב'),
        ('la', 'Deuteronomium',        'Deut'),
        ('es', 'Deuteronomio',         'Dt'),
    ],
    # ── Joshua ──
    'Josh': [
        ('el', 'Ἰησοῦς Ναυή',         'Ιησ'),
        ('he', 'יְהוֹשֻׁעַ',          'יהש'),
        ('la', 'Iosue',                'Ios'),
        ('es', 'Josué',                'Jos'),
    ],
    # ── Judges ──
    'Judg': [
        ('el', 'Κριταί',              'Κρ'),
        ('he', 'שׁוֹפְטִים',          'שפ'),
        ('la', 'Iudicum',              'Iud'),
        ('es', 'Jueces',               'Jue'),
    ],
    # ── Ruth ──
    'Ruth': [
        ('el', 'Ρούθ',                'Ρθ'),
        ('he', 'רוּת',                'רת'),
        ('la', 'Ruth',                 'Ruth'),
        ('es', 'Rut',                  'Rt'),
    ],
    # ── 1 Samuel ──
    '1Sam': [
        ('el', 'Αʹ Βασιλειῶν',        'Αʹ Βασ'),
        ('he', 'שְׁמוּאֵל אʹ',        'שמ א'),
        ('la', 'I Samuelis',           '1 Sam'),
        ('es', '1 Samuel',             '1 S'),
    ],
    # ── 2 Samuel ──
    '2Sam': [
        ('el', 'Βʹ Βασιλειῶν',        'Βʹ Βασ'),
        ('he', 'שְׁמוּאֵל בʹ',        'שמ ב'),
        ('la', 'II Samuelis',          '2 Sam'),
        ('es', '2 Samuel',             '2 S'),
    ],
    # ── 1 Kings ──
    '1Kgs': [
        ('el', 'Γʹ Βασιλειῶν',        'Γʹ Βασ'),
        ('he', 'מְלָכִים אʹ',         'מל א'),
        ('la', 'III Regum',            '3 Reg'),
        ('es', '1 Reyes',              '1 Re'),
    ],
    # ── 2 Kings ──
    '2Kgs': [
        ('el', 'Δʹ Βασιλειῶν',        'Δʹ Βασ'),
        ('he', 'מְלָכִים בʹ',         'מל ב'),
        ('la', 'IV Regum',             '4 Reg'),
        ('es', '2 Reyes',              '2 Re'),
    ],
    # ── 1 Chronicles ──
    '1Chr': [
        ('el', 'Αʹ Παραλειπομένων',   'Αʹ Παρ'),
        ('he', 'דִּבְרֵי הַיָּמִים אʹ', 'דה א'),
        ('la', 'I Paralipomenon',      '1 Par'),
        ('es', '1 Crónicas',           '1 Cr'),
    ],
    # ── 2 Chronicles ──
    '2Chr': [
        ('el', 'Βʹ Παραλειπομένων',   'Βʹ Παρ'),
        ('he', 'דִּבְרֵי הַיָּמִים בʹ', 'דה ב'),
        ('la', 'II Paralipomenon',     '2 Par'),
        ('es', '2 Crónicas',           '2 Cr'),
    ],
    # ── Ezra ──
    'Ezra': [
        ('el', 'Ἔσδρας',              'Εσδ'),
        ('he', 'עֶזְרָא',             'עז'),
        ('la', 'I Esdrae',             '1 Esd'),
        ('es', 'Esdras',               'Esd'),
    ],
    # ── Nehemiah ──
    'Neh': [
        ('el', 'Νεεμίας',             'Νεε'),
        ('he', 'נְחֶמְיָה',           'נח'),
        ('la', 'II Esdrae',            '2 Esd'),
        ('es', 'Nehemías',             'Ne'),
    ],
    # ── Esther ──
    'Esth': [
        ('el', 'Ἐσθήρ',               'Εσθ'),
        ('he', 'אֶסְתֵּר',            'אס'),
        ('la', 'Esther',               'Est'),
        ('es', 'Ester',                'Est'),
    ],
    # ── Job ──
    'Job': [
        ('el', 'Ἰώβ',                 'Ιωβ'),
        ('he', 'אִיּוֹב',             'אי'),
        ('la', 'Iob',                  'Iob'),
        ('es', 'Job',                  'Job'),
    ],
    # ── Psalms ──
    'Ps': [
        ('el', 'Ψαλμοί',              'Ψλ'),
        ('he', 'תְּהִלִּים',          'תה'),
        ('la', 'Psalmi',               'Ps'),
        ('es', 'Salmos',               'Sal'),
    ],
    # ── Proverbs ──
    'Prov': [
        ('el', 'Παροιμίαι',           'Παρ'),
        ('he', 'מִשְׁלֵי',            'מש'),
        ('la', 'Proverbia',            'Prov'),
        ('es', 'Proverbios',           'Pr'),
    ],
    # ── Ecclesiastes ──
    'Eccl': [
        ('el', 'Ἐκκλησιαστής',        'Εκκ'),
        ('he', 'קֹהֶלֶת',             'קה'),
        ('la', 'Ecclesiastes',         'Eccl'),
        ('es', 'Eclesiastés',          'Ec'),
    ],
    # ── Song of Solomon ──
    'Song': [
        ('el', 'Ἆσμα Ἀσμάτων',        'Ασμ'),
        ('he', 'שִׁיר הַשִּׁירִים',   'שה'),
        ('la', 'Canticum Canticorum',  'Cant'),
        ('es', 'Cantar de los Cantares', 'Cnt'),
    ],
    # ── Isaiah ──
    'Isa': [
        ('el', 'Ἡσαΐας',              'Ησ'),
        ('he', 'יְשַׁעְיָהוּ',        'יש'),
        ('la', 'Isaias',               'Isa'),
        ('es', 'Isaías',               'Is'),
    ],
    # ── Jeremiah ──
    'Jer': [
        ('el', 'Ἱερεμίας',            'Ιερ'),
        ('he', 'יִרְמְיָהוּ',         'יר'),
        ('la', 'Ieremias',             'Ier'),
        ('es', 'Jeremías',             'Jer'),
    ],
    # ── Lamentations ──
    'Lam': [
        ('el', 'Θρῆνοι',              'Θρ'),
        ('he', 'אֵיכָה',              'אי'),
        ('la', 'Lamentationes',        'Lam'),
        ('es', 'Lamentaciones',        'Lm'),
    ],
    # ── Ezekiel ──
    'Ezek': [
        ('el', 'Ἰεζεκιήλ',            'Ιεζ'),
        ('he', 'יְחֶזְקֵאל',          'יח'),
        ('la', 'Ezechiel',             'Ez'),
        ('es', 'Ezequiel',             'Ez'),
    ],
    # ── Daniel ──
    'Dan': [
        ('el', 'Δανιήλ',              'Δαν'),
        ('he', 'דָּנִיֵּאל',          'דנ'),
        ('la', 'Daniel',               'Dan'),
        ('es', 'Daniel',               'Dn'),
    ],
    # ── Hosea ──
    'Hos': [
        ('el', 'Ὡσηέ',                'Ωσ'),
        ('he', 'הוֹשֵׁעַ',            'הש'),
        ('la', 'Osee',                 'Os'),
        ('es', 'Oseas',                'Os'),
    ],
    # ── Joel ──
    'Joel': [
        ('el', 'Ἰωήλ',                'Ιωη'),
        ('he', 'יוֹאֵל',              'יא'),
        ('la', 'Ioel',                 'Ioel'),
        ('es', 'Joel',                 'Jl'),
    ],
    # ── Amos ──
    'Amos': [
        ('el', 'Ἀμώς',                'Αμ'),
        ('he', 'עָמוֹס',              'עמ'),
        ('la', 'Amos',                 'Am'),
        ('es', 'Amós',                 'Am'),
    ],
    # ── Obadiah ──
    'Obad': [
        ('el', 'Ἀβδιού',              'Αβδ'),
        ('he', 'עֹבַדְיָה',           'עב'),
        ('la', 'Abdias',               'Abd'),
        ('es', 'Abdías',               'Ab'),
    ],
    # ── Jonah ──
    'Jonah': [
        ('el', 'Ἰωνᾶς',               'Ιων'),
        ('he', 'יוֹנָה',              'יו'),
        ('la', 'Ionas',                'Ion'),
        ('es', 'Jonás',                'Jon'),
    ],
    # ── Micah ──
    'Mic': [
        ('el', 'Μιχαίας',             'Μιχ'),
        ('he', 'מִיכָה',              'מי'),
        ('la', 'Micheas',              'Mich'),
        ('es', 'Miqueas',              'Mi'),
    ],
    # ── Nahum ──
    'Nah': [
        ('el', 'Ναούμ',               'Ναμ'),
        ('he', 'נַחוּם',              'נח'),
        ('la', 'Nahum',                'Nah'),
        ('es', 'Nahúm',                'Nah'),
    ],
    # ── Habakkuk ──
    'Hab': [
        ('el', 'Ἀββακούμ',            'Αββ'),
        ('he', 'חֲבַקּוּק',           'חב'),
        ('la', 'Habacuc',              'Hab'),
        ('es', 'Habacuc',              'Hab'),
    ],
    # ── Zephaniah ──
    'Zeph': [
        ('el', 'Σοφονίας',            'Σοφ'),
        ('he', 'צְפַנְיָה',           'צפ'),
        ('la', 'Sophonias',            'Soph'),
        ('es', 'Sofonías',             'Sof'),
    ],
    # ── Haggai ──
    'Hag': [
        ('el', 'Ἀγγαῖος',             'Αγγ'),
        ('he', 'חַגַּי',              'חג'),
        ('la', 'Aggaeus',              'Agg'),
        ('es', 'Hageo',                'Ag'),
    ],
    # ── Zechariah ──
    'Zech': [
        ('el', 'Ζαχαρίας',            'Ζαχ'),
        ('he', 'זְכַרְיָה',           'זכ'),
        ('la', 'Zacharias',            'Zach'),
        ('es', 'Zacarías',             'Za'),
    ],
    # ── Malachi ──
    'Mal': [
        ('el', 'Μαλαχίας',            'Μαλ'),
        ('he', 'מַלְאָכִי',           'מל'),
        ('la', 'Malachias',            'Mal'),
        ('es', 'Malaquías',            'Mal'),
    ],
    # ═══════════════════════ NEW TESTAMENT ═══════════════════════
    # ── Matthew ──
    'Matt': [
        ('el', 'Κατὰ Ματθαῖον',       'Μτ'),
        ('la', 'Matthaeus',            'Mt'),
        ('es', 'Mateo',                'Mt'),
    ],
    # ── Mark ──
    'Mark': [
        ('el', 'Κατὰ Μάρκον',         'Μρ'),
        ('la', 'Marcus',               'Mc'),
        ('es', 'Marcos',               'Mc'),
    ],
    # ── Luke ──
    'Luke': [
        ('el', 'Κατὰ Λουκᾶν',         'Λκ'),
        ('la', 'Lucas',                'Lc'),
        ('es', 'Lucas',                'Lc'),
    ],
    # ── John ──
    'John': [
        ('el', 'Κατὰ Ἰωάννην',        'Ιω'),
        ('la', 'Ioannes',              'Io'),
        ('es', 'Juan',                 'Jn'),
    ],
    # ── Acts ──
    'Acts': [
        ('el', 'Πράξεις Ἀποστόλων',   'Πρξ'),
        ('la', 'Actus Apostolorum',    'Act'),
        ('es', 'Hechos',               'Hch'),
    ],
    # ── Romans ──
    'Rom': [
        ('el', 'Πρὸς Ρωμαίους',       'Ρμ'),
        ('la', 'Ad Romanos',           'Rom'),
        ('es', 'Romanos',              'Ro'),
    ],
    # ── 1 Corinthians ──
    '1Cor': [
        ('el', 'Αʹ Κορινθίους',       'Αʹ Κρ'),
        ('la', 'I Corinthios',         '1 Cor'),
        ('es', '1 Corintios',          '1 Co'),
    ],
    # ── 2 Corinthians ──
    '2Cor': [
        ('el', 'Βʹ Κορινθίους',       'Βʹ Κρ'),
        ('la', 'II Corinthios',        '2 Cor'),
        ('es', '2 Corintios',          '2 Co'),
    ],
    # ── Galatians ──
    'Gal': [
        ('el', 'Πρὸς Γαλάτας',        'Γαλ'),
        ('la', 'Ad Galatas',           'Gal'),
        ('es', 'Gálatas',              'Ga'),
    ],
    # ── Ephesians ──
    'Eph': [
        ('el', 'Πρὸς Ἐφεσίους',       'Εφ'),
        ('la', 'Ad Ephesios',          'Eph'),
        ('es', 'Efesios',              'Ef'),
    ],
    # ── Philippians ──
    'Phil': [
        ('el', 'Πρὸς Φιλιππησίους',   'Φιλ'),
        ('la', 'Ad Philippenses',      'Phil'),
        ('es', 'Filipenses',           'Flp'),
    ],
    # ── Colossians ──
    'Col': [
        ('el', 'Πρὸς Κολοσσαεῖς',     'Κλ'),
        ('la', 'Ad Colossenses',       'Col'),
        ('es', 'Colosenses',           'Col'),
    ],
    # ── 1 Thessalonians ──
    '1Thess': [
        ('el', 'Αʹ Θεσσαλονικείς',    'Αʹ Θσ'),
        ('la', 'I Thessalonicenses',   '1 Thes'),
        ('es', '1 Tesalonicenses',     '1 Ts'),
    ],
    # ── 2 Thessalonians ──
    '2Thess': [
        ('el', 'Βʹ Θεσσαλονικείς',    'Βʹ Θσ'),
        ('la', 'II Thessalonicenses',  '2 Thes'),
        ('es', '2 Tesalonicenses',     '2 Ts'),
    ],
    # ── 1 Timothy ──
    '1Tim': [
        ('el', 'Αʹ Τιμόθεον',         'Αʹ Τμ'),
        ('la', 'I ad Timotheum',       '1 Tim'),
        ('es', '1 Timoteo',            '1 Ti'),
    ],
    # ── 2 Timothy ──
    '2Tim': [
        ('el', 'Βʹ Τιμόθεον',         'Βʹ Τμ'),
        ('la', 'II ad Timotheum',      '2 Tim'),
        ('es', '2 Timoteo',            '2 Ti'),
    ],
    # ── Titus ──
    'Titus': [
        ('el', 'Πρὸς Τίτον',          'Τιτ'),
        ('la', 'Ad Titum',             'Tit'),
        ('es', 'Tito',                 'Tit'),
    ],
    # ── Philemon ──
    'Phlm': [
        ('el', 'Πρὸς Φιλήμονα',       'Φλμ'),
        ('la', 'Ad Philemonem',        'Phlm'),
        ('es', 'Filemón',              'Flm'),
    ],
    # ── Hebrews ──
    'Heb': [
        ('el', 'Πρὸς Ἑβραίους',       'Εβ'),
        ('la', 'Ad Hebraeos',          'Hebr'),
        ('es', 'Hebreos',              'He'),
    ],
    # ── James ──
    'Jas': [
        ('el', 'Ἰακώβου',             'Ιακ'),
        ('la', 'Epistola Iacobi',      'Iac'),
        ('es', 'Santiago',             'Stg'),
    ],
    # ── 1 Peter ──
    '1Pet': [
        ('el', 'Αʹ Πέτρου',           'Αʹ Πτ'),
        ('la', 'I Petri',              '1 Pet'),
        ('es', '1 Pedro',              '1 Pe'),
    ],
    # ── 2 Peter ──
    '2Pet': [
        ('el', 'Βʹ Πέτρου',           'Βʹ Πτ'),
        ('la', 'II Petri',             '2 Pet'),
        ('es', '2 Pedro',              '2 Pe'),
    ],
    # ── 1 John ──
    '1John': [
        ('el', 'Αʹ Ἰωάννου',          'Αʹ Ιω'),
        ('la', 'I Ioannis',            '1 Io'),
        ('es', '1 Juan',               '1 Jn'),
    ],
    # ── 2 John ──
    '2John': [
        ('el', 'Βʹ Ἰωάννου',          'Βʹ Ιω'),
        ('la', 'II Ioannis',           '2 Io'),
        ('es', '2 Juan',               '2 Jn'),
    ],
    # ── 3 John ──
    '3John': [
        ('el', 'Γʹ Ἰωάννου',          'Γʹ Ιω'),
        ('la', 'III Ioannis',          '3 Io'),
        ('es', '3 Juan',               '3 Jn'),
    ],
    # ── Jude ──
    'Jude': [
        ('el', 'Ἰούδα',               'Ιδ'),
        ('la', 'Epistola Iudae',       'Iud'),
        ('es', 'Judas',                'Jud'),
    ],
    # ── Revelation ──
    'Rev': [
        ('el', 'Ἀποκάλυψις Ἰωάννου',  'Αποκ'),
        ('la', 'Apocalypsis',          'Apoc'),
        ('es', 'Apocalipsis',          'Ap'),
    ],
}


class BibleBookNamesImporter(BaseImporter):
    """Seed bible_book_name with localised names for el/he/la/es.

    Matches against BibleBook.abbreviation (canonical English abbreviation)
    and inserts per-language name rows.  Idempotent via ON CONFLICT DO NOTHING.
    """

    @property
    def name(self) -> str:
        return 'bible_book_names'

    @property
    def description(self) -> str:
        return 'Seed localised Bible book names (el, he, la, es)'

    def run(self, source_path=None, dry_run: bool = False, **kwargs) -> ImportResult:
        from extensions import db
        from modules.bible_study.models import BibleBook, BibleBookName

        result = ImportResult()

        books = {b.abbreviation: b.id for b in BibleBook.query.all()}
        if not books:
            result.errors.append('No BibleBook rows found — run bible import first.')
            return result

        batch: list[dict] = []
        for abbr, translations in BOOK_NAMES.items():
            book_id = books.get(abbr)
            if book_id is None:
                result.warnings.append(f'BibleBook abbreviation {abbr!r} not found — skipping.')
                continue
            for lang, name, abbrv in translations:
                batch.append({
                    'book_id':       book_id,
                    'language_code': lang,
                    'name':          name,
                    'abbreviation':  abbrv,
                })

        if not dry_run and batch:
            try:
                from sqlalchemy.dialects.postgresql import insert as pg_insert
                stmt = (
                    pg_insert(BibleBookName.__table__)
                    .values(batch)
                    .on_conflict_do_nothing()
                )
            except ImportError:
                from sqlalchemy.dialects.sqlite import insert as sqlite_insert
                stmt = (
                    sqlite_insert(BibleBookName.__table__)
                    .values(batch)
                    .on_conflict_do_nothing()
                )
            proxy = db.session.execute(stmt)
            db.session.commit()
            result.inserted = proxy.rowcount if proxy.rowcount >= 0 else len(batch)
        else:
            result.skipped = len(batch)

        return result


if __name__ == '__main__':
    import os
    os.chdir(Path(__file__).parent.parent.parent.parent)
    from app import create_app
    app = create_app()
    with app.app_context():
        importer = BibleBookNamesImporter()
        r = importer.run(dry_run='--dry-run' in sys.argv)
        print(r)
