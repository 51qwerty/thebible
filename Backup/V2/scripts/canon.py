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
    "Ps151": "Psalm 151",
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
