"""The UBS Parallel Passage Database (ParallelPassages.xml) in the site's verse numbering. Standard library only.

    {"groups": [[{"l": "HEB", "s": "JOL 3:1", "r": ["Joel.2.28"]}, ...], ...], "unmapped": ["..."]}

One group per <Passage>, one member per <Verse>, both in the source's order. "s" is the reference as the source writes it
(Hebrew or Greek numbering), "l" the attribute it has there (HEB or GRK: the language its word marks count), "r" the same
verses in English (KJV) numbering. The source gives a group no kind (parallel, quotation), so none is recorded here.
The word-level match marks are not converted; they stay in the file in sources/.
"""
import re
import xml.etree.ElementTree as ET

from canon import USFM_TO_OSIS
from versify import org_to_english

REF = re.compile(r"([0-9A-Z]{3}) (\d+):(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)")


def source_verses(text):
    """'LUK 6:27-28,35' -> [('Luke', 6, 27), ('Luke', 6, 28), ('Luke', 6, 35)]; [] when it cannot be read."""
    m = REF.fullmatch(text)
    if not m or m[1] not in USFM_TO_OSIS:
        return []
    out = []
    for part in m[3].split(","):
        a, _, z = part.partition("-")
        if int(z or a) < int(a):
            return []
        out += [(USFM_TO_OSIS[m[1]], int(m[2]), v) for v in range(int(a), int(z or a) + 1)]
    return out


def join(verses):
    """English verses as references, consecutive ones of a book run together: ['Luke.6.27-Luke.6.28', 'Luke.6.35']."""
    runs = []
    for b, c, v in verses:
        if runs and runs[-1][1] == (b, c, v):
            continue
        if runs and runs[-1][1] == (b, c, v - 1):
            runs[-1][1] = (b, c, v)
        else:
            runs.append([(b, c, v), (b, c, v)])
    name = lambda r: f"{r[0]}.{r[1]}.{r[2]}"  # noqa: E731
    return [name(a) if a == z else f"{name(a)}-{name(z)}" for a, z in runs]


def convert(path):
    groups, unmapped = [], []
    for passage in ET.parse(path).getroot():
        group = []
        for e in passage:
            text = (e.text or "").strip()
            lang = [k for k in e.attrib if k in ("HEB", "GRK")]
            if passage.tag != "Passage" or e.tag != "Verse" or len(lang) != 1:
                raise ValueError(f"{path}: not the expected form at {text!r}")
            verses, source = [], source_verses(text)
            if not source:
                unmapped.append(text)
            for ref in source:
                english = org_to_english(*ref)
                if not english:
                    unmapped.append(f"{text}: {ref[0]} {ref[1]}:{ref[2]}")
                verses += english
            group.append({"l": lang[0], "s": text, "r": join(verses)})
        groups.append(group)
    return {"groups": groups, "unmapped": unmapped}
