"""How words of each language are folded into dictionary keys and traced back to a headword.

fold(word, lang) makes the key. site/js/core/fold.js does the same in the browser: change both together.
candidates(word, lang) lists what a form found in a text might be filed under, best first; build.py keeps the ones
the dictionary really has. These are plain suffix and prefix rules, not a morphological analyser. Standard library only.
"""
import re
import unicodedata

KEEP = {"pt": "̧", "es": "̃", "tl": "̃", "sv": "̊̈"}  # combining marks that make another letter
HEBREW_MARKS = re.compile("[֑-ֽֿ-ׇ]")  # points and accents; the maqaf (05be) stays
APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})


def fold(word, lang):
    w = unicodedata.normalize("NFC", str(word)).translate(APOSTROPHES).replace("­", "")
    if lang == "he":
        return HEBREW_MARKS.sub("", unicodedata.normalize("NFD", w)).replace("/", "")
    w = w.lower()
    keep = KEEP.get(lang, "")
    w = unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", w)
                                             if not unicodedata.combining(c) or c in keep))
    if lang == "tl":
        w = w.replace("-", "")  # pag-ibig and pagibig are one word
    return w.strip(" .,;:!?\"'()[]")


def old_spelling(key):
    """Portuguese before 1911 and after: pharisêu and fariseu, abbade and abade, fold to one alias."""
    s = key.replace("ph", "f").replace("th", "t").replace("y", "i").replace("sch", "sc")
    return re.sub(r"([bcdfgklmnpt])\1", r"\1", s).replace("cç", "ç").replace("ct", "t").replace("pt", "t")


# ---- Portuguese ------------------------------------------------------------------------------------------------
PT_IRREGULAR = {
    "ser": "sou es e somos sois sao era eras eramos eram fui foste foi fomos fostes foram fora foras sera seras seremos "
           "sereis serao seria serias seriam seja sejas sejamos sejais sejam fosse fosses fossem for fores formos forem sendo sido",
    "estar": "estou estas esta estamos estao estava estavam estive esteve estiveram esteja estejam estivesse",
    "ter": "tenho tens tem temos tendes têm tinha tinhas tinham tive tiveste teve tivemos tiveram terei teras tera terao "
           "teria tenha tenhas tenhamos tenham tivesse tivessem tiver tiveres tiverem",
    "haver": "hei has ha havemos hao havia haviam houve houveram haja hajam houvesse haverá havera haverao",
    "dizer": "digo dizes diz dizemos dizeis dizem disse disseste dissemos disseram dira diras diremos direis dirao diria "
             "diga digas digamos digais digam dito dissesse disser",
    "fazer": "faco fazes faz fazemos fazeis fazem fiz fizeste fez fizemos fizeram fara faras faremos fareis farao faria "
             "faca facas facamos facais facam feito feita fizesse fizer",
    "ir": "vou vais vai vamos ides vao ia iam irei iras ira iremos ireis irao va vas vades vao ide indo ido",
    "vir": "venho vens vem vimos vindes vêm vinha vinham vim vieste veio viemos vieram virei viras vira viremos virao "
           "venha venhas venhamos venham viesse vier vindo vinde",
    "ver": "vejo ves ve vemos vedes veem vi viste viu vimos viram verei veras vera verao veja vejas vejamos vejam visse vir virem visto vede",
    "dar": "dou das da damos dais dao dei deste deu demos deram darei daras dara darao de des deem desse der derem dado dada",
    "por": "ponho poes poe pomos pondes poem punha pus puseste pôs pos pusemos puseram porei poras pora porao ponha ponham posto posta",
    "poder": "posso podes pode podemos podeis podem podia podiam pude pode puderam podera poderao poderia possa possas possam pudesse puder",
    "querer": "quero queres quer queremos quereis querem queria quis quiseram queira queiram quisesse quiser",
    "saber": "sei sabes sabe sabemos sabeis sabem soube souberam saberei saberas sabera sabereis saberao saiba saibam",
    "trazer": "trago trazes traz trazem trouxe trouxeram trara trarao traga tragam trouxesse trouxer",
}
PT_FORMS = {f: lemma for lemma, forms in PT_IRREGULAR.items() for f in forms.split()}
# verb endings, longest first, and the infinitive ending each points back to
PT_VERB = {
    "ar": "ariamos assemos aremos ariam assem arieis armos ardes arem aria arao aram arei aras ara asse aste amos ando ado ada "
          "ados adas avam avas ava ais ai ares ei ou as am a e es em o eis emos",
    "er": "eriamos essemos eremos eriam essem erieis ermos erdes erem eria erao eram erei eras era esse este emos endo ido ida "
          "idos idas iam ias ia eis ei eres eu es em e o as am a",
    "ir": "iriamos issemos iremos iriam issem irieis irmos irdes irem iria irao iram irei iras ira isse iste imos indo ido ida "
          "idos idas iam ias ia is ires iu i es em e o as am a",
}
# small words that are nothing but themselves: "de" is not a form of "dar"
PT_CLOSED = set("a o as os à às ao aos de da do das dos e em no na nos nas um uma uns umas que se por para com sem mas nem "
                "como não seu sua seus suas meu teu nosso vosso este esta isto esse essa isso lhe lhes me te nós vós eu tu ele ela".split())
PT_PLURAL = [("oes", "ao"), ("aes", "ao"), ("aos", "ao"), ("ais", "al"), ("eis", "el"), ("eis", "il"), ("ois", "ol"),
             ("uis", "ul"), ("is", "il"), ("ns", "m"), ("res", "r"), ("zes", "z"), ("ses", "s"), ("es", ""), ("es", "e"), ("s", "")]


def portuguese(word):
    """[(key, part of speech the key must have, or '')]"""
    if str(word).lower() in PT_CLOSED:
        return [(fold(word, "pt"), "")]
    w = fold(word, "pt")
    if "'" in w:  # n'elle, d'aquella
        w = w.split("'", 1)[1] or w
    parts = [p for p in w.split("-") if p]
    if len(parts) > 1:  # dizendo-lhe, far-se-á, levantou-se
        w = parts[0]
    out = [(w, "")]
    if w in PT_FORMS:
        out.append((PT_FORMS[w], "v"))
    for old, new in PT_PLURAL:
        if w.endswith(old) and len(w) > len(old) + 1:
            out.append((w[: -len(old)] + new, ""))
    if w.endswith("a"):
        out.append((w[:-1] + "o", ""))
    if w.endswith("as"):
        out.append((w[:-2] + "o", ""))
    verbs = sorted(((len(e), e, inf) for inf, ends in PT_VERB.items() for e in set(ends.split())), reverse=True)
    for n, end, inf in verbs:
        if w.endswith(end) and len(w) > n + 1:
            stem = w[:-n]
            out.append((stem + inf, "v"))
            if end[0] in "ei" and stem.endswith("qu"):  # fiquei: ficar
                out.append((stem[:-2] + "c" + inf, "v"))
            if end[0] == "e" and stem.endswith("gu"):  # cheguei: chegar
                out.append((stem[:-1] + inf, "v"))
            if end[0] == "e" and stem.endswith("c"):  # comece: começar
                out.append((stem[:-1] + "ç" + inf, "v"))
            if end[0] in "ao" and stem.endswith("ç"):  # pereça: perecer
                out.append((stem[:-1] + "c" + inf, "v"))
    if len(parts) > 1 and parts[1] in ("lo", "la", "los", "las"):  # ama-lo: amar
        out += [(parts[0] + "r", "v")]
    return out


# ---- Tagalog ---------------------------------------------------------------------------------------------------
TL_PREFIX = ("pinakama", "nakikipag", "makikipag", "ipinag", "nagpaka", "magpaka", "pagpapa", "nagpa", "magpa", "ipag",
             "nag", "mag", "pag", "nang", "mang", "pang", "nam", "mam", "pam", "nan", "man", "pan", "naka", "maka", "ika",
             "ipa", "na", "ma", "ka", "pa", "i")


def tagalog(word):
    """Roots a form might come from: prefixes, the -um- and -in- infixes, -an/-in endings and repeated syllables."""
    w = fold(word, "tl")
    found, todo = [w], [(w, 0)]
    while todo:
        s, depth = todo.pop(0)
        if depth == 3:
            continue
        out = [s[len(p):] for p in TL_PREFIX if s.startswith(p)]
        out += [re.sub(r"^([^aeiou]*)(um|in)(?=[aeiou])", r"\1", s)]
        for end in ("han", "nan", "hin", "nin", "an", "in", "ng"):
            if s.endswith(end):
                stem = s[: -len(end)]
                out += [stem, re.sub(r"u(?=[^aeiou]*$)", "o", stem)]
        m = re.match(r"^([^aeiou]?[aeiou])(?=\1)", s)  # su-sulat
        if m:
            out.append(s[len(m.group(1)):])
        for x in out:
            if len(x) >= 3 and x != s and x not in found:
                found.append(x)
                todo.append((x, depth + 1))
    return [(x, "") for x in found]


# ---- Swedish ---------------------------------------------------------------------------------------------------
def swedish(word):
    w = fold(word, "sv")
    out = [w]
    for end in ("ernas", "arnas", "ornas", "erna", "arna", "orna", "ens", "ets", "ers", "ars", "en", "et", "er", "ar", "or", "na",
                "n", "s", "t"):
        if w.endswith(end) and len(w) > len(end) + 2:
            stem = w[: -len(end)]
            out += [stem, stem + "a", stem + "e"]
    return [(x, "") for x in out]


# ---- Hebrew ----------------------------------------------------------------------------------------------------
FINALS = str.maketrans("ךםןףץ", "כמנפצ")
UNFINAL = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף", "צ": "ץ"}


def final_form(s):
    return s[:-1] + UNFINAL.get(s[-1], s[-1]) if s else s


def hebrew_roots(lemma, expand=True):
    """Roots a dictionary lemma might be listed under, for a dictionary arranged by root (Radak): as it stands, then
    without the endings, the m/t of noun patterns and the vowel letters."""
    base = re.sub("[^א-ת]", "", fold(lemma, "he")).translate(FINALS)
    if not expand:  # a particle or pronoun has no root to be guessed at
        return [final_form(base)]
    seen, todo = [base], [base]
    while todo:
        s = todo.pop(0)
        out = []
        for end in ("ות", "ית", "ימ", "ינ", "ה", "ת", "נ", "י", "מ"):  # final letters are already plain ones here
            if s.endswith(end):
                out.append(s[: -len(end)])
        if s[:1] in "מתיהנא":
            out.append(s[1:])
        out += [s[:i] + s[i + 1:] for i in range(1, len(s) - 1) if s[i] in "וי"]
        if len(s) == 2:
            out += [s + "ה", s + s[1], "נ" + s, "י" + s, s[0] + "ו" + s[1]]
        if s.endswith("ה"):
            out.append(s[:-1] + "י")
        for x in out:
            if len(x) >= 2 and x not in seen:
                seen.append(x)
                if len(seen) < 80:
                    todo.append(x)
    return [final_form(x) for x in seen]


def candidates(word, lang):
    if lang == "pt":
        return portuguese(word)
    if lang == "tl":
        return tagalog(word)
    if lang == "sv":
        return swedish(word)
    return [(fold(word, lang), "")]
