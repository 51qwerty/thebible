"""Reverse cross-reference index ("cited by") and probable Old Testament quotations, built from the forward set.

by/<Book>.json.gz  {"c.v": [source verses]}  for the verses of <Book> that other verses point to. A target that is a
                   range inside one chapter counts for each verse of it; one that runs into another chapter, for its first verse.
quotes.json        {"Matt.4.4": ["Deut.8.3"]}  New Testament verses that share a run of words with an Old Testament
                   verse they point to, in the KJV. It is a guess from the wording, not a scholar's list: the pane says so.
"""
import gzip
import re
from collections import defaultdict

from canon import OT

STOP = set("the and of to in that he his him unto for a is i shall be it with not they them thou thee thy ye you was are as but "
           "which my me by from all their have will said lord god shall then so".split())
MIN_RUN, MIN_CONTENT = 5, 3


def expand(t):
    """'Rom.5.8-Rom.5.10' -> ['Rom.5.8', 'Rom.5.9', 'Rom.5.10']; a range into another chapter gives its start."""
    if "-" not in t:
        return [t]
    a, z = t.split("-", 1)
    b, c, v = a.split(".")
    zp = z.split(".")
    if len(zp) == 3 and zp[0] == b and zp[1] == c and zp[2].isdigit() and 0 < int(zp[2]) - int(v) < 60:
        return [f"{b}.{c}.{n}" for n in range(int(v), int(zp[2]) + 1)]
    return [a]


def words(s):
    return re.findall(r"[a-z']+", (s or "").lower().replace("’", "'"))


def common_run(a, b):
    """Words of the longest run of words that both lists share."""
    best, prev = [], {}
    for i, w in enumerate(a):
        cur = {}
        for j, x in enumerate(b):
            if w == x:
                cur[j] = prev.get(j - 1, 0) + 1
                if cur[j] > len(best):
                    best = a[i - cur[j] + 1:i + 1]
        prev = cur
    return best


def build(data, kjv, dump, out_dir, h):
    """data: forward set {verse: [targets]}; kjv: {book: [[verse text]]} or None. Returns the manifest features."""
    rev = defaultdict(lambda: defaultdict(set))
    for src, targets in data.items():
        for t in targets:
            for x in expand(t):
                b, c, v = x.split(".")
                if x != src:
                    rev[b][f"{c}.{v}"].add(src)
    n = 0
    for b, d in rev.items():
        body = {k: sorted(v) for k, v in sorted(d.items(), key=lambda kv: tuple(int(p) for p in kv[0].split(".")))}
        raw = gzip.compress(__import__("json").dumps(body, separators=(",", ":")).encode(), 9, mtime=0)
        p = out_dir / "by" / f"{b}.json.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        h.update(raw)
        n += sum(len(v) for v in body.values())
    feats = {"cited": sorted(rev)}
    if kjv:
        def text(ref):
            b, c, v = ref.split(".")
            try:
                return words(kjv[b][int(c) - 1][int(v) - 1])
            except (KeyError, IndexError):
                return []
        quotes = {}
        for src, targets in data.items():
            if src.split(".")[0] in OT or src.split(".")[0] not in kjv:
                continue
            a = text(src)
            for t in targets:
                for x in expand(t)[:8]:
                    if x.split(".")[0] not in OT:
                        continue
                    run = common_run(a, text(x))
                    if len(run) >= MIN_RUN and sum(1 for w in run if w not in STOP) >= MIN_CONTENT:
                        quotes.setdefault(src, [])
                        if x not in quotes[src]:
                            quotes[src].append(x)
        if quotes:
            dump(out_dir / "quotes.json", quotes, h)
            feats["quotes"] = len(quotes)
    return feats
