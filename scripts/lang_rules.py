"""How words of each language are folded into dictionary keys and traced back to a headword.

fold(word, lang) makes the key. site/js/core/fold.js does the same in the browser: change both together.
candidates(word, lang) lists what a form found in a text might be filed under, best first; build.py keeps the ones
the dictionary really has. These are plain suffix and prefix rules, not a morphological analyser. Standard library only.
"""
import re
import unicodedata

KEEP = {"pt": "̧", "es": "̃", "tl": "̃", "sv": "̊̈"}  # combining marks that make another letter
VOWEL_MARKS = re.compile("[\u0900-\u109f\u1780-\u17ff]")  # Indian and South-East Asian scripts write vowels as marks: kept
# Accented letters that are letters of their own. Any other accent (stress, tone, pitch) is dropped.
LETTERS = {lang: set(unicodedata.normalize("NFC", letters)) for lang, letters in {
    "eo": "ĉĝĥĵŝŭ", "et": "äöõüšž", "fi": "äöåšž", "hr": "čćšž", "sr": "čćšž", "ht": "èòà", "is": "áéíóúýö",
    "lt": "ąčęėįšųūž", "sk": "áäčďéíĺľňóôŕšťúýž", "uk": "йї", "ceb": "ñ"}.items()}
ALL_MARKS = {"yo"}  # tone marks and underdots both tell Yoruba words apart
JOINERS = {"ar", "fa", "ur", "bn", "hi", "gu", "pa", "my"}  # the zero-width joiners don't change the word
HEBREW_MARKS = re.compile("[֑-ֽֿ-ׇ]")  # points and accents; the maqaf (05be) stays
APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})


def fold(word, lang):
    w = unicodedata.normalize("NFC", str(word)).translate(APOSTROPHES).replace("­", "")
    if lang == "he":
        return HEBREW_MARKS.sub("", unicodedata.normalize("NFD", w)).replace("/", "")
    w = w.lower()
    keep, letters = KEEP.get(lang, ""), LETTERS.get(lang, ())

    def bare(text):
        return "".join(c for c in unicodedata.normalize("NFD", text)
                       if not unicodedata.combining(c) or c in keep or VOWEL_MARKS.match(c))

    if lang not in ALL_MARKS:
        w = unicodedata.normalize("NFC", "".join(c if c in letters else bare(c) for c in unicodedata.normalize("NFC", w)))
    if lang in JOINERS:
        w = w.replace("\u200c", "").replace("\u200d", "")
    if lang == "ar":
        w = w.replace("\u0671", "\u0627").replace("\u0640", "")  # alef wasla is written as a plain alef; no tatweel (the vowel marks went above)
    if lang == "tl":
        w = w.replace("-", "")  # pag-ibig and pagibig are one word
    if lang == "grc":
        w = w.replace("ς", "σ").replace("ϲ", "σ")  # final and lunate sigma are one letter (lower() itself makes a final ς)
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


# ---- Spanish ---------------------------------------------------------------------------------------------------
# keys as fold() makes them: no accents, ñ kept
ES_IRREGULAR = {
    "ser": "soy eres es somos sois son era eras eramos erais eran fui fuiste fue fuimos fuisteis fueron fuera fueras fueramos "
           "fuerais fueran fuese fueses fuesemos fueseis fuesen fuere fueres fueremos fuereis fueren sea seas seamos seais sean "
           "sere seras sera seremos sereis seran seria serias seriamos seriais serian sido siendo sed",
    "estar": "estoy estas esta estamos estais estan estuve estuviste estuvo estuvimos estuvisteis estuvieron estuviera "
             "estuvieras estuvieran estuviese estuviesen estuviere estuvieres estuvieren este estes esten",
    "haber": "he has ha hemos habeis han hay hube hubiste hubo hubimos hubisteis hubieron habre habras habra habremos habreis "
             "habran habria habrias habrian haya hayas hayamos hayais hayan hubiera hubieras hubieran hubiese hubiesen hubiere "
             "hubieres hubieren",
    "tener": "tengo tienes tiene tienen tuve tuviste tuvo tuvimos tuvisteis tuvieron tendre tendras tendra tendremos tendreis "
             "tendran tendria tendrias tendrian tenga tengas tengamos tengais tengan tuviera tuvieras tuvieran tuviese tuviesen "
             "tuviere tuvieres tuvieren ten",
    "hacer": "hago haces hace hacen hice hiciste hizo hicimos hicisteis hicieron hare haras hara haremos hareis haran haria "
             "harias harian haga hagas hagamos hagais hagan hiciera hicieras hicieran hiciese hiciesen hiciere hicieres "
             "hicieren haz hecho hecha hechos hechas",
    "decir": "digo dices dice dicen dije dijiste dijo dijimos dijisteis dijeron dire diras dira diremos direis diran diria "
             "dirias dirian diga digas digamos digais digan dijera dijeras dijeran dijese dijesen dijere dijeres dijeren di "
             "diciendo dicho dicha dichos dichas",
    "ir": "voy vas va vamos vais van iba ibas ibamos ibais iban fui fuiste fue fuimos fuisteis fueron vaya vayas vayamos vayais "
          "vayan fuera fueran fuese fuesen fuere fueres fueren ire iras ira iremos ireis iran iria irian yendo ido id ve",
    "venir": "vengo vienes viene vienen vine viniste vino vinimos vinisteis vinieron vendre vendras vendra vendremos vendreis "
             "vendran vendria vendrian venga vengas vengamos vengais vengan viniera vinieras vinieran viniese viniesen viniere "
             "vinieres vinieren ven viniendo",
    "ver": "veo ves ve vemos veis ven veia veias veiamos veiais veian vi viste vio vimos visteis vieron vea veas veamos veais "
           "vean viera vieras vieran viese viesen viere vieres vieren visto vista vistos vistas viendo ved vere veras vera veremos "
           "vereis veran veria verias veriamos veriais verian",
    "dar": "doy das da damos dais dan di diste dio dimos disteis dieron de des deis den diera dieras dieran diese diesen diere "
           "dieres dieren daba dabas dabamos dabais daban dando dado dada dados dadas dare daras dara daremos dareis daran daria "
           "darias dariamos dariais darian dad dar",
    "poder": "puedo puedes puede pueden pude pudiste pudo pudimos pudisteis pudieron podre podras podra podremos podreis "
             "podran podria podrias podrian pueda puedas puedan pudiera pudieran pudiese pudiesen pudiere pudieren pudiendo",
    "querer": "quiero quieres quiere quieren quise quisiste quiso quisimos quisisteis quisieron querre querras querra querremos "
              "querreis querran querria querrian quiera quieras quieran quisiera quisieran quisiese quisiesen quisiere quisieren",
    "saber": "se sabes supe supiste supo supimos supisteis supieron sabre sabras sabra sabremos sabreis sabran sabria sabrian "
             "sepa sepas sepamos sepais sepan supiera supieran supiese supiesen supiere supieren",
    "poner": "pongo puse pusiste puso pusimos pusisteis pusieron pondre pondras pondra pondremos pondreis pondran pondria "
             "pondrian ponga pongas pongamos pongais pongan pusiera pusieran pusiese pusiesen pusiere pusieren pon puesto "
             "puesta puestos puestas",
    "traer": "traigo traje trajiste trajo trajimos trajisteis trajeron traiga traigas traigamos traigais traigan trajera "
             "trajeran trajese trajesen trajere trajeren trayendo",
    "andar": "anduve anduviste anduvo anduvimos anduvisteis anduvieron anduviera anduvieran anduviese anduviesen anduviere "
             "anduvieren",
    "caer": "caigo cayo cayeron caiga caigas caigamos caigais caigan cayera cayeran cayese cayesen cayere cayeren cayendo",
    "oir": "oigo oyes oye oyen oyo oyeron oiga oigas oigamos oigais oigan oyera oyeran oyese oyesen oyere oyeren oyendo oid "
           "oi oiste oimos oisteis oia oias oiamos oiais oian oido oida oidos oidas oire oiras oira oiremos oireis oiran oiria "
           "oirias oirian oyereis",
    "salir": "salgo saldre saldras saldra saldremos saldreis saldran saldria saldrian salga salgas salgamos salgais salgan sal",
    "valer": "valgo valdre valdra valdran valdria valga valgas valgan",
    "caber": "quepo cupe cupo cupieron cabra cabran quepa quepan",
    "morir": "muerto muerta muertos muertas",
    "escribir": "escrito escrita escritos escritas",
    "abrir": "abierto abierta abiertos abiertas",
    "cubrir": "cubierto cubierta cubiertos cubiertas",
    "volver": "vuelto vuelta vueltos vueltas",
    "romper": "roto rota rotos rotas",
    "reir": "rio ries rie rien rieron riendo riera riese",
    "jugar": "juego juegas juega juegan juegue juegues jueguen",
}
ES_FORMS = {}
for _lemma, _forms in ES_IRREGULAR.items():
    for _f in _forms.split():
        _more = [_f]
        if _f.endswith(("era", "ese", "ria")):  # the we and you-all forms of those tenses: hubiéramos, habríais
            _more += [_f + "mos", _f + "is"]
        for _x in _more:
            if _lemma not in ES_FORMS.setdefault(_x, []):
                ES_FORMS[_x].append(_lemma)
# compounds conjugate like their verb: contuvo is contener, bendijo bendecir
ES_COMPOUNDS = ("tener", "hacer", "decir", "venir", "poner", "traer", "caer", "salir", "valer", "ver", "volver", "cubrir", "escribir")
ES_PREFIX = set("a abs ante ben bene com con contra de des dis en entre ex im inter man mal ob pos pre pro re retro sa satis "
                "sobre sobren sos su sub super sus tra tran trans".split())
# small words that are nothing but themselves: "de" is not a form of "dar"
ES_CLOSED = set("a al de del en el la lo los un y e o u que no ni si se me te le les su mi tu nos os con por para sin mas ya "
                "como porque pero".split())
# forms of pronouns and articles, which are listed under the masculine singular
ES_FIXED = {"las": "los", "una": "uno", "unas": "uno", "unos": "uno", "toda": "todo", "todas": "todo", "todos": "todo",
            "esto": "este", "estos": "este", "esta": "este estar", "estas": "este estar", "esa": "ese", "esas": "ese",
            "esos": "ese", "eso": "ese", "mis": "mi", "tus": "tu", "sus": "su", "les": "le", "ellas": "el", "ella": "el",
            "ellos": "el", "aquella": "aquel", "aquellas": "aquel", "aquellos": "aquel", "aquello": "aquel",
            "nosotras": "nosotros", "vosotras": "vosotros", "nuestra": "nuestro", "vuestra": "vuestro", "nuestras": "nuestro", "vuestras": "vuestro"}
ES_ENDINGS = {
    "ar": "o as a amos ais an aba abas abamos abais aban e aste asteis aron are aras ara aremos areis aran aria arias ariamos "
          "ariais arian es emos eis en aramos arais ase ases asemos aseis asen ares aren ad ando ado ada ados adas ar",
    "er": "o es e emos eis en ia ias iamos iais ian i iste io imos isteis ieron ere eras era eremos ereis eran eria erias "
          "eriamos eriais erian a as amos ais an iera ieras ieramos ierais ieran iese ieses iesemos ieseis iesen iere ieres "
          "ieremos iereis ieren ed iendo ido ida idos idas yo yeron yera yeran yese yesen yere yeren yendo er",
    "ir": "o es e imos is en ia ias iamos iais ian i iste io isteis ieron ire iras ira iremos ireis iran iria irias iriamos "
          "iriais irian a as amos ais an iera ieras ieramos ierais ieran iese ieses iesemos ieseis iesen iere ieres ieremos "
          "iereis ieren id iendo ido ida idos idas yo yeron yera yeran yese yesen yere yeren yendo ir",
}
ES_VERB = sorted(((len(e), e, inf) for inf, ends in ES_ENDINGS.items() for e in set(ends.split())), reverse=True)
ES_CLITIC = re.compile("(me|te|se|nos|os|le|les|lo|la|los|las)$")


def spanish_stems(stem, end, inf):
    """The stem as the infinitive might have it: vowel changes (tiemblo, duermo, pido) and spelling (busqué, conozco)."""
    out = [stem]
    swaps = [("ie", "e"), ("ue", "o"), ("ue", "u"), ("ye", "e"), ("hue", "o")]
    if inf == "ir":
        swaps += [("i", "e"), ("u", "o")]
    for old, new in swaps:
        at = stem.rfind(old)
        if at >= 0:
            out.append(stem[:at] + new + stem[at + len(old):])
    spelled = []
    for s in out:
        if end[0] == "e":
            spelled += [s[: -len(a)] + b for a, b in (("qu", "c"), ("gu", "g"), ("c", "z")) if s.endswith(a)]
        if end[0] in "ao":
            spelled += [s[: -len(a)] + b for a, b in (("zc", "c"), ("z", "c"), ("j", "g"), ("g", "gu")) if s.endswith(a)]
        if s.endswith("y") and inf == "ir":  # huyo: huir
            spelled.append(s[:-1])
        if s.endswith("duj"):  # condujo: conducir
            spelled.append(s[:-1] + "c")
    return out + spelled


def spanish_verb(w):
    """Infinitives a verb form might come from, best first."""
    out = list(ES_FORMS.get(w, []))
    for lemma in ES_COMPOUNDS:
        for f in ES_IRREGULAR[lemma].split():
            if w.endswith(f) and w[: -len(f)] in ES_PREFIX:
                out.append(w[: -len(f)] + lemma)
    if w in ES_FORMS:  # an irregular form is not also read by the regular endings: fue is not from fuir
        return out
    for n, end, inf in ES_VERB:
        if w.endswith(end) and len(w) > n + 1:
            out += [s + inf for s in spanish_stems(w[:-n], end, inf)]
    return out


def spanish(word):
    """[(key, part of speech the key must have, or '')]"""
    w = fold(word, "es")
    if str(word).lower() in ES_CLOSED:
        return [(w, "")]
    if w in ES_FIXED:
        return [(x, "") for x in ES_FIXED[w].split()]
    out = [(w, "")]

    def verbs(found):
        for v in found:
            out.extend([(v, "v"), (v + "se", "v")])

    verbs(ES_FORMS.get(w, []))
    for old, new in (("ces", "z"), ("es", ""), ("s", ""), ("as", "o"), ("a", "o"), ("as", ""), ("a", ""), ("isimo", "o"),
                     ("isima", "o"), ("isimos", "o"), ("isimas", "o"), ("ito", "o"), ("ita", "a"), ("itos", "o"), ("itas", "a"),
                     ("illo", "o"), ("illa", "a"), ("illos", "o"), ("illas", "a"), ("amente", "o"), ("mente", "")):
        # a bare "a" falls away only after the consonants that take it (señora, leona, española), not in any word
        if w.endswith(old) and len(w) > len(old) + 1 and (old not in ("a", "as") or new or w[: -len(old)][-1] in "rnls"):
            out.append((w[: -len(old)] + new, ""))
    # pronouns written on to the verb: díjole, levantóse, dárselo, haciéndonos
    enclitic, s = [], w
    for _ in range(2):
        m = ES_CLITIC.search(s)
        if not m or len(s) - len(m.group(1)) < 2:
            break
        s = s[: m.start()]
        enclitic.append(s)
        if m.group(1) == "nos" and s.endswith("mo"):  # vámonos: vamos
            enclitic.append(s + "s")
        if m.group(1) == "os" and s.endswith(("a", "e", "i")):  # levantaos: levantad
            enclitic.append(s + "d")
    accented = str(word).lower() != w
    attached = [x for s in enclitic for x in ([s] if s.endswith(("r", "ndo")) or s in ES_FORMS or accented else [])]
    for s in attached:
        verbs([s] if s.endswith("r") else spanish_verb(s))
    verbs(spanish_verb(w))
    for s in enclitic:  # the rest, where nothing else was found: hablole without its accent
        if s not in attached:
            verbs(spanish_verb(s))
    return out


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
    if lang == "es":
        return spanish(word)
    if lang == "tl":
        return tagalog(word)
    if lang == "sv":
        return swedish(word)
    return [(fold(word, lang), "")]
