#!/usr/bin/env python3
"""Collect the site's own wording for translation.

The English wording stays in the code, marked with tr(), trn(), trx(), msg() or msgs() (site/js/core/i18n.js), and in
site/index.html. This script lists every text in config/ui-strings.json and compares the language files in site/i18n
with the list.

  python3 scripts/ui_strings.py            rewrite config/ui-strings.json, then report each language
  python3 scripts/ui_strings.py --check    change nothing; exit 1 when the list is out of date or a file has a mistake
  python3 scripts/ui_strings.py --todo fr  print the texts that French does not have yet

A text that a language file lacks is shown in English, so a missing text is reported but is not a mistake.
See docs/TRANSLATION.md.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LIST = ROOT / "config" / "ui-strings.json"
# Not a method such as x.tr(), but a spread ...trx() counts.
CALL = re.compile(r"(?<![\w$'])(?<!(?<!\.\.)\.)(trn|trx|tr|msgs|msg)\(")
PLACE = re.compile(r"\{\d\}")
ESCAPES = {"n": "\n", "t": "\t", "\n": ""}
# Fields of a table in msgs() that are not wording.
NOT_WORDING = {"id", "type"}
# The plural forms that each language has (Intl.PluralRules). French and Spanish use "many" only for millions.
FORMS = {"es": {"one", "other"}, "fr": {"one", "other"}, "ar": {"zero", "one", "two", "few", "many", "other"},
         "zh-Hans": {"other"}, "zh-Hant": {"other"}}
OPTIONAL_FORMS = {"es": {"many"}, "fr": {"many"}}


def tokens(src, i):
    """The tokens of JavaScript from src[i], as (kind, value). Kinds: str, tpl (a template with a value in it), id, op."""
    n = len(src)
    while i < n:
        c = src[i]
        if c.isspace():
            i += 1
        elif src.startswith("//", i):
            i = src.find("\n", i) if "\n" in src[i:] else n
        elif src.startswith("/*", i):
            i = src.index("*/", i) + 2
        elif c in "'\"`":
            out, j, plain = [], i + 1, True
            while src[j] != c:
                if src[j] == "\\":
                    e = src[j + 1]
                    if e == "u":
                        out.append(chr(int(src[j + 2:j + 6], 16)))
                        j += 6
                        continue
                    out.append(ESCAPES.get(e, e))
                    j += 2
                elif c == "`" and src.startswith("${", j):
                    plain, depth, j = False, 1, j + 2
                    while depth:
                        depth += {"{": 1, "}": -1}.get(src[j], 0)
                        j += 1
                else:
                    out.append(src[j])
                    j += 1
            yield ("str" if plain else "tpl"), "".join(out)
            i = j + 1
        elif c.isalnum() or c in "_$":
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_$"):
                j += 1
            yield "id", src[i:j]
            i = j
        else:
            yield "op", c
            i += 1


def arguments(src, i):
    """The arguments of a call whose "(" ends at i, each a list of tokens."""
    args, depth = [[]], 0
    for kind, value in tokens(src, i):
        if kind == "op" and value in "([{":
            depth += 1
        elif kind == "op" and value in ")]}":
            if depth == 0:
                return args
            depth -= 1
        elif kind == "op" and value == "," and depth == 0:
            args.append([])
            continue
        args[-1].append((kind, value))
    raise ValueError("unclosed call")


def table(toks):
    """The wording in a msgs() table: every string that is not a key or the value of a field named in NOT_WORDING."""
    for k, (kind, value) in enumerate(toks):
        after = toks[k + 1] if k + 1 < len(toks) else None
        if kind != "str" or after == ("op", ":"):
            continue
        if k >= 2 and toks[k - 1] == ("op", ":") and toks[k - 2][1] in NOT_WORDING:
            continue
        yield value


def of_script(src):
    """(text, the English for one or None) for every text a script marks."""
    for m in CALL.finditer(src):
        if src[:m.start()].rsplit("\n", 1)[-1].lstrip().startswith("//"):
            continue
        args = arguments(src, m.end())
        if m[1] == "msgs":
            yield from ((t, None) for t in table(args[0]))
        elif m[1] == "trn":
            one, many = args[1], args[2]
            if len(one) != 1 or len(many) != 1 or one[0][0] != "str" or many[0][0] != "str":
                raise ValueError(f"trn() needs two plain strings: {src[m.start():m.end() + 80]!r}")
            yield many[0][1], one[0][1]
        else:
            first = args[0]
            if len(first) == 1 and first[0][0] == "tpl":
                raise ValueError(f"use {{0}} instead of a value inside the text: {src[m.start():m.end() + 80]!r}")
            if len(first) == 1 and first[0][0] == "str":
                yield first[0][1], None


class Page(HTMLParser):
    """The wording of index.html: its text and the attributes that core/i18n.js translates."""

    def __init__(self):
        super().__init__()
        self.found, self.quiet = [], False

    def handle_starttag(self, tag, attrs):
        self.quiet = tag in ("script", "style")
        self.found += [v for k, v in attrs if k in ("aria-label", "title", "placeholder") and v]

    def handle_data(self, data):
        if data.strip() and not self.quiet:
            self.found.append(data)


def collect():
    texts = {}

    def add(text, one, where):
        key = text.strip()
        if not key:
            return
        t = texts.setdefault(key, {"text": key, "in": []})
        if one:
            t["one"] = one.strip()
        if where not in t["in"]:
            t["in"].append(where)

    page = Page()
    page.feed((SITE / "index.html").read_text(encoding="utf-8"))
    for text in page.found:
        add(text, None, "index.html")
    for path in sorted((SITE / "js").rglob("*.js")):
        if path.name in ("i18n.js", "admin.js"):
            continue
        for text, one in of_script(path.read_text(encoding="utf-8")):
            add(text, one, path.relative_to(SITE).as_posix())
    return list(texts.values())


def dumps(texts):
    return "[\n" + ",\n".join(json.dumps(t, ensure_ascii=False) for t in texts) + "\n]\n"


def problems(code, data, texts):
    """(mistakes, texts without a translation) of one language file."""
    by_key = {t["text"]: t for t in texts}
    bad = [f"{k!r} is not a text of the site" for k in data["strings"] if k not in by_key]
    for key, value in data["strings"].items():
        t = by_key.get(key)
        if not t:
            continue
        if ("one" in t) != isinstance(value, dict):
            bad.append(f"{key!r}: {'plural forms are needed' if 'one' in t else 'it has no plural forms'}")
            continue
        if isinstance(value, dict):
            missing, extra = FORMS[code] - set(value), set(value) - FORMS[code] - OPTIONAL_FORMS.get(code, set())
            if missing or extra:
                bad.append(f"{key!r}: plural forms missing {sorted(missing)}, unknown {sorted(extra)}")
        want = set(PLACE.findall(key))
        for form, text in (value.items() if isinstance(value, dict) else [("", value)]):
            if not isinstance(text, str) or not text.strip() or text != text.strip():
                bad.append(f"{key!r} {form}: empty, or with spaces around it")
                continue
            have = set(PLACE.findall(text))
            # "zero", "one" and "two" may say the number in words instead.
            if have - want or len(want - have) > (1 if form in ("zero", "one", "two") else 0):
                bad.append(f"{key!r} {form}: has {sorted(have)}, needs {sorted(want)}")
            if "##" in text:
                bad.append(f"{key!r} {form}: the note after ## is for translators only")
    return bad, [k for k in by_key if k not in data["strings"] and any(c.isalpha() for c in PLACE.sub("", k))]


def main(argv):
    texts = collect()
    if argv[:1] == ["--todo"]:
        data = json.loads((SITE / "i18n" / f"{argv[1]}.json").read_text(encoding="utf-8"))
        print("\n".join(problems(argv[1], data, texts)[1]))
        return 0
    failed = False
    if "--check" in argv:
        if not LIST.exists() or LIST.read_text(encoding="utf-8") != dumps(texts):
            failed = True
            print("config/ui-strings.json is out of date: run python3 scripts/ui_strings.py")
    else:
        LIST.write_text(dumps(texts), encoding="utf-8")
        print(f"{len(texts)} texts in {LIST.relative_to(ROOT)}")
    for path in sorted((SITE / "i18n").glob("*.json")):
        bad, todo = problems(path.stem, json.loads(path.read_text(encoding="utf-8")), texts)
        print(f"{path.stem}: {len(todo)} texts still in English, {len(bad)} mistakes")
        for line in bad:
            print(f"  {line}")
        failed = failed or bool(bad)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
