"""A small word index for a whole commentary, written at build time.

    _search/_chapters.json   ["Gen.1", "Gen.2", ...]   chapter numbers used below are positions in this list
    _search/<ab>.json        {"word": "3,0,a"}          words starting with "ab"; chapter positions as base-16 gaps
                             {"word": "*"}              a word in most chapters: too common to narrow a search

Words are lower case, without accents, letters a-z only, at least 3 long: the same folding as `norm` in dom.js.
Large shards are split by the first three letters (the client reads `features.search_split`). Standard library only.
"""
import collections
import re
import unicodedata

COMMON = 0.5  # a word in more than this share of the chapters says nothing about where to look
SPLIT_AT = 300_000


def words(text):
    text = re.sub(r"\{[^|{}]*\|([^{}]*)\}", r"\1", text).replace("’", "'")
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z]+", text) if len(w) >= 3}


def build(data):
    """data = {book: {chapter: [entry]}} -> (chapter list, {shard name: {word: postings}}, names of split shards)"""
    chapters = [(b, c) for b, cs in data.items() for c in cs]
    posting = collections.defaultdict(list)
    for i, (b, c) in enumerate(chapters):
        seen = set()
        for e in data[b][c]:
            seen |= words(f"{e.get('title', '')} {e['text']}")
        for w in sorted(seen):  # sorted: the files come out the same on every build
            posting[w].append(i)
    coded = {}
    for w, ids in posting.items():
        if len(ids) > COMMON * len(chapters):
            coded[w] = "*"
        else:
            prev, gaps = 0, []
            for i in ids:
                gaps.append(format(i - prev, "x"))
                prev = i
            coded[w] = ",".join(gaps)
    shards = collections.defaultdict(dict)
    for w, s in coded.items():
        shards[w[:2]][w] = s
    split = sorted(k for k, sh in shards.items() if sum(len(w) + len(s) + 6 for w, s in sh.items()) > SPLIT_AT)
    out = collections.defaultdict(dict)
    for k, sh in shards.items():
        for w, s in sh.items():
            out[w[:3] if k in split else k][w] = s
    return [f"{b}.{c}" for b, c in chapters], dict(out), split
