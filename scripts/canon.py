"""Canonical OSIS book ids, names and a forgiving name -> id resolver."""
import re

NAMES = dict(p.split(":") for p in (
    "Gen:Genesis,Exod:Exodus,Lev:Leviticus,Num:Numbers,Deut:Deuteronomy,Josh:Joshua,Judg:Judges,Ruth:Ruth,"
    "1Sam:1 Samuel,2Sam:2 Samuel,1Kgs:1 Kings,2Kgs:2 Kings,1Chr:1 Chronicles,2Chr:2 Chronicles,Ezra:Ezra,"
    "Neh:Nehemiah,Esth:Esther,Job:Job,Ps:Psalms,Prov:Proverbs,Eccl:Ecclesiastes,Song:Song of Solomon,"
    "Isa:Isaiah,Jer:Jeremiah,Lam:Lamentations,Ezek:Ezekiel,Dan:Daniel,Hos:Hosea,Joel:Joel,Amos:Amos,"
    "Obad:Obadiah,Jonah:Jonah,Mic:Micah,Nah:Nahum,Hab:Habakkuk,Zeph:Zephaniah,Hag:Haggai,Zech:Zechariah,"
    "Mal:Malachi,Matt:Matthew,Mark:Mark,Luke:Luke,John:John,Acts:Acts,Rom:Romans,1Cor:1 Corinthians,"
    "2Cor:2 Corinthians,Gal:Galatians,Eph:Ephesians,Phil:Philippians,Col:Colossians,1Thess:1 Thessalonians,"
    "2Thess:2 Thessalonians,1Tim:1 Timothy,2Tim:2 Timothy,Titus:Titus,Phlm:Philemon,Heb:Hebrews,Jas:James,"
    "1Pet:1 Peter,2Pet:2 Peter,1John:1 John,2John:2 John,3John:3 John,Jude:Jude,Rev:Revelation"
).split(","))
APOCRYPHA = {
    "Tob": "Tobit", "Jdt": "Judith", "Wis": "Wisdom of Solomon", "Sir": "Sirach", "Bar": "Baruch",
    "1Macc": "1 Maccabees", "2Macc": "2 Maccabees", "3Macc": "3 Maccabees", "4Macc": "4 Maccabees",
    "1Esd": "1 Esdras", "2Esd": "2 Esdras", "AddEsth": "Additions to Esther", "EpJer": "Letter of Jeremiah",
    "PrAzar": "Prayer of Azariah", "Sus": "Susanna", "Bel": "Bel and the Dragon", "PrMan": "Prayer of Manasseh",
    "Ps151": "Psalm 151", "EsthGr": "Esther (Greek)", "DanGr": "Daniel (Greek)",
    "EpLao": "Letter to the Laodiceans",
}
ORDER = list(NAMES)
OT = ORDER[:39]

_ALIAS = {
    "mt": "Matt", "mat": "Matt", "mk": "Mark", "mrk": "Mark", "lk": "Luke", "luk": "Luke", "jn": "John",
    "jhn": "John", "joh": "John", "act": "Acts", "rm": "Rom", "ro": "Rom", "1co": "1Cor", "2co": "2Cor",
    "ga": "Gal", "ep": "Eph", "php": "Phil", "phi": "Phil", "1th": "1Thess", "2th": "2Thess", "1ti": "1Tim",
    "2ti": "2Tim", "tit": "Titus", "phm": "Phlm", "phlm": "Phlm", "jam": "Jas", "1pe": "1Pet", "2pe": "2Pet",
    "1jn": "1John", "2jn": "2John", "3jn": "3John", "1jo": "1John", "2jo": "2John", "3jo": "3John",
    "jud": "Jude", "psa": "Ps", "psalm": "Ps", "song": "Song", "sos": "Song", "ss": "Song", "qoh": "Eccl",
    "rev": "Rev", "re": "Rev", "he": "Heb", "gn": "Gen", "ex": "Exod", "dt": "Deut", "jos": "Josh",
}
_BY_KEY = {re.sub(r"[^a-z0-9]", "", k.lower()): k for k in NAMES}
_BY_KEY.update({re.sub(r"[^a-z0-9]", "", v.lower()): k for k, v in NAMES.items()})
_BY_KEY.update(_ALIAS)


def osis_id(name):
    """Return the OSIS id for a book name or abbreviation, or None."""
    k = re.sub(r"[^a-z0-9]", "", str(name).lower())
    if k in _BY_KEY:
        return _BY_KEY[k]
    hits = [i for key, i in _BY_KEY.items() if key.startswith(k)] if len(k) >= 3 else []
    return hits[0] if hits and len(set(hits)) == 1 else None


# USFM / USFX three-letter book ids -> OSIS ids (deuterocanon included)
USFM_TO_OSIS = {
    "GEN": "Gen", "EXO": "Exod", "LEV": "Lev", "NUM": "Num", "DEU": "Deut", "JOS": "Josh", "JDG": "Judg", "RUT": "Ruth",
    "1SA": "1Sam", "2SA": "2Sam", "1KI": "1Kgs", "2KI": "2Kgs", "1CH": "1Chr", "2CH": "2Chr", "EZR": "Ezra", "NEH": "Neh",
    "EST": "Esth", "JOB": "Job", "PSA": "Ps", "PRO": "Prov", "ECC": "Eccl", "SNG": "Song", "ISA": "Isa", "JER": "Jer",
    "LAM": "Lam", "EZK": "Ezek", "DAN": "Dan", "HOS": "Hos", "JOL": "Joel", "AMO": "Amos", "OBA": "Obad", "JON": "Jonah",
    "MIC": "Mic", "NAM": "Nah", "HAB": "Hab", "ZEP": "Zeph", "HAG": "Hag", "ZEC": "Zech", "MAL": "Mal",
    "MAT": "Matt", "MRK": "Mark", "LUK": "Luke", "JHN": "John", "ACT": "Acts", "ROM": "Rom", "1CO": "1Cor", "2CO": "2Cor",
    "GAL": "Gal", "EPH": "Eph", "PHP": "Phil", "COL": "Col", "1TH": "1Thess", "2TH": "2Thess", "1TI": "1Tim", "2TI": "2Tim",
    "TIT": "Titus", "PHM": "Phlm", "HEB": "Heb", "JAS": "Jas", "1PE": "1Pet", "2PE": "2Pet", "1JN": "1John", "2JN": "2John",
    "3JN": "3John", "JUD": "Jude", "REV": "Rev",
    "TOB": "Tob", "JDT": "Jdt", "ESG": "AddEsth", "WIS": "Wis", "SIR": "Sir", "BAR": "Bar", "LJE": "EpJer", "S3Y": "PrAzar",
    "SUS": "Sus", "BEL": "Bel", "1MA": "1Macc", "2MA": "2Macc", "3MA": "3Macc", "4MA": "4Macc", "1ES": "1Esd", "2ES": "2Esd",
    "MAN": "PrMan", "PS2": "Ps151",
    "DAG": "DanGr",  # Daniel as the Greek has it, with its additions
    # spellings used by some sources (e.g. the Hebrew Leningrad Codex file in open-bibles)
    "SOS": "Song", "SON": "Song", "JOE": "Joel", "EZE": "Ezek", "NAH": "Nah", "OBD": "Obad", "ZEP ": "Zeph", "PHI": "Phil",
    "JAM": "Jas", "JUDE": "Jude", "MAR": "Mark", "MAT": "Matt", "MRK": "Mark", "JOH": "John", "PSL": "Ps",
}
