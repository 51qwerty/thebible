# Dictionaries for every language on the site: research and plan

> **Historical document.** This study predates the move to Cloudflare. Its hosting and size figures are out of date. For current work, see the [to-do list](TODO.md).

Researched 2026-12-14. Research and planning only: no code or content was changed. The working tree was being edited while this was written, so check the code statements against the current files.

## Implementation status (2026-12-14)

Built from the plan below: the groundwork, the proofread works and one scanned work (Spanish).

| Language | Work | Words in our Bibles that lead to an entry | Notes |
|---|---|---|---|
| Spanish | Real Academia Española, 14th ed. 1914 | 85% of distinct words (96% of running words) | Uncorrected OCR. About 60,600 entries; some headwords and entries are misread or lost. `content/lexicon/rae1914/fixes.tsv` holds hand corrections of headwords. In Reina-Valera 1909, 47% of the tagged spans hold several words (`los cielos`), and the word click looks up the whole span, so it finds no dictionary entry for them |
| Portuguese | Figueiredo 1913 | 81% of distinct words | This digital copy has no entry for some basic words (`de`, `para`, `filho`, `dia`, `pai`…); the importer lists them in `meta.json` as `absent` and the site says so. Project Gutenberg's current copy has the same gap |
| Tagalog | Calderón 1915, reversed | 56% of distinct words | Shows the English words a Tagalog word translated, not a definition |
| Hebrew | Radak, *Sefer HaShorashim* | 87% of all words | Arranged by root; found through the Strong's number of each word, so a root can be wrong |
| Swedish | 1917 Bible notes | 3% of distinct words | A short glossary of hard words; 14 of 344 entries are unreadable in the module |

How it works: `scripts/dictfetch.py` pins the originals in `sources/dictionaries/`; `scripts/dictionaries.py import` writes `content/lexicon/<id>/`; `scripts/lang_rules.py` folds words and applies the inflection rules (`site/js/core/fold.js` mirrors the folding); `build.py` writes gzipped pieces plus a word-to-headword table. The build fails above 475 MB.

The percentages say a word leads to some entry, not that it is the right one. No speaker of these languages has checked the matching.

All the domains listed at the end of this report were reachable when re-tested on 2026-12-14.

Still to do: Greek (Abbott-Smith), the other scanned works (Phases 2 and 3), Japanese.

## Summary

| Status | Languages |
|---|---|
| **Usable now**: proofread text, obtained and sampled | English, Portuguese, Filipino (English-to-Tagalog, so lookup is by reverse index), Hebrew, Swedish (Bible terms only) |
| **Usable after OCR clean-up**: public-domain scan with readable text, reachable now | Spanish, Italian, Polish, Hungarian, German, Russian, Swedish (general), Norwegian Nynorsk, Swahili (to English), Vietnamese (heavy work) |
| **Needs a blocked domain**, and may still turn out unusable | Japanese |
| **Nothing usable found** | Cherokee, Czech, Danish, Korean, Norwegian Bokmål |

Three findings need attention whatever else is decided:

1. **The dictionary labelled "Webster's Dictionary (1828)" is a later Webster, evidently the 1913 edition or later.** It defines radium (with an account dated 1902), malaria parasites and the telephone. `docs/PLAN.md` and `docs/TODO.md` already suspect this.
2. **Size decides the design.** A build is about 379 MB now. Production and staging share GitHub Pages' 1 GB, which leaves roughly 100 MB per copy, less as commentaries are added. All the dictionaries below would be several times that uncompressed.
3. **The Hungarian Károli text has damaged letters**: `õ` (22,723 times in the part checked, the first 3 million characters of the file) and `û` where Hungarian uses `ő` and `ű`. Lookup must map them, and the text itself is worth fixing.

## Languages on the site

From `content/bible/*/meta.json`, `content/original/*` and `content/translation/*`:

- **Listed by the owner and on the site (all 20):** en, chr, cs, da, tl, de, he, hu, it, ja, ko, nb, nn, pl, pt, ru, es, sw, sv, vi.
- **On the site but not listed:** Dutch (`statenvertaling`), Latin (`clementine`), Greek (`nestle1904`, `sblgnt`).
- **Listed but not on the site:** none.
- **French:** there is no French text. The `-fr` suffix in `asv-fr`, `darby-fr` and `luther1912-fr` means the Fordham repository, not French.
- Romanian, Chinese and Finnish texts are in the registry but turned off.

## How it works now

- **Data.** `content/lexicon/webster1828/dictionary.json` is one object of headword to text (23 MB, about 102,000 entries). `build_dictionary` in `scripts/build.py` reduces each headword to `a-z`, files it under its first two letters, and splits shards over 400 KB by three letters. An item with `"index": true` also gets `_index.json` (being added for Torrey and Smith). `scripts/sources.py` and `config/sources.json` pin the Bible texts; the new `scripts/sword.py` and `config/sword.json` pin SWORD zips by SHA-256.
- **Lookup.** `forms()` in `site/js/core/data.js` lowercases, deletes everything outside `a-z` and applies English suffixes. `dictionaryPrefix()` does the same. With no id, `dictOf()` takes the first dictionary.
- **Which dictionary.** In `site/js/viewers/wordstudy.js` the word-study view uses the dictionary only for English. The dictionary pane, for a word dictionary, accepts a clicked word of any language except `he` and `grc`, so a Spanish word is sent to Webster.
- **Clicking.** `words()` in `site/js/viewers/bible.js` makes clickable spans only for word-tagged texts, English texts and verses with red letters. **Other texts are plain text, so there is nothing to click** (a few verses with red letters excepted).
- **Splitting.** `WORD` in `site/js/core/text.js` is a run of Unicode letters and marks. This works for spaced languages. A Japanese clause comes out as one "word". Vietnamese comes out as single syllables. Korean comes out with particles attached.
- **Search.** `norm()` in `site/js/core/dom.js` decomposes and removes every mark. That removes Japanese dakuten, Vietnamese tones, the breve of `й` and the ring of `å`. It must not be reused as the dictionary key.

**Consequences.** An accented headword loses letters (`coração` would be filed as `corao`), and a Cyrillic, Hangul, kana, Hebrew or Cherokee headword is dropped altogether. Nothing below can work until this changes.

## How the sources were checked

- "Sampled" means I read a piece of the actual text. OCR samples are about 1,300 bytes from the middle of one volume, so they show typical quality, not overall quality.
- "PD mark" or "NOT_IN_COPYRIGHT" is what the archive.org item's metadata says. I did not read archive.org's terms of use.
- Identifiers ending in `goog` or starting `bub_gb_` are Google scans. Google's notice in such scans asks for non-commercial use (from my own knowledge, not re-read). Prefer another library's scan where one exists, especially if the project becomes a non-profit.
- Headword counts marked "counted" come from parsing the file. Others are not given or are marked rough.
- `IA:x` below means the file `https://archive.org/download/x/x_djvu.txt` unless another file name is given. Those links redirect to `dn*.eu.archive.org` or `dn*.ca.archive.org` hosts, several of which did not resolve from the research sandbox.

## Candidates by language

Sizes are of the text file as downloaded (for scans, the OCR text of the volume named).

### English (`en`)

| Work | Source and URL | Terms | Size | Fit and quality |
|---|---|---|---|---|
| Webster's Revised Unabridged, 1913 (Porter) | `https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/Webster1913.zip` (zLD, TEI) | "Public Domain" (CrossWire); transcription by MICRA via Project Gutenberg | 114,712 entries counted; 19.5 MB zip, 79 MB of markup | Proofread. A documented, pinnable replacement for the file now on the site |
| Webster, Compendious Dictionary, 1806 | `.../rawzip/Webster1806.zip` | "Public Domain" | 37,993 counted; 2 MB zip | One-line definitions ("Liver, n. one who lives, a part of entrails, a food"). Too thin to use alone |
| Easton, Illustrated Bible Dictionary, 1897 | `.../rawzip/Easton.zip` | "Public Domain"; text from CCEL | 3,963 counted | A Bible dictionary (topics), like Smith. Proofread |

What is installed covers 90% of the running words of the KJV by exact spelling. A true 1828 covers 89% and more distinct forms (47% against 42%). No strictly public-domain digitisation of the 1828 was found: see list B for two under other terms. **Recommendation:** keep the current text, relabel it, and decide about a real 1828 separately.

### Portuguese (`pt`)

**Cândido de Figueiredo (1846-1925), *Novo Diccionário da Língua Portuguesa*, 1913.** Monolingual. Proofread Project Gutenberg text, ebook 31552.

- URL: `https://raw.githubusercontent.com/GITenberg/Novo-dicion-rio-da-l-ngua-portuguesa_31552/94549a6db10e2760d82fc4a8cf18f9952aeeffd0/31552-0.txt` (also `IA:novodicionriodal31552gut`)
- Format: UTF-8 plain text; headwords `*Word*,` with grammar in `_italics_`. SHA-256 of the file fetched: `c9836e0f67ce80800373b2e5eb2ff896949ac6059d80654de2ca9444f8ceea29`.
- Terms: public domain work. The Project Gutenberg licence says a US public-domain text may be copied and changed freely if all references to Project Gutenberg are removed, so strip the header and footer.
- Size: 127,578 entry blocks counted (124,345 distinct headwords); 13.6 MB, about 4 MB gzipped.
- Sample: `*Empacotar*, _v. t._ Reunir em pacotes. Enfardar; emmalar`. Excellent.
- Fit: close to the 1911 Almeida (`cavallos`, `Pessôa`). The five Brazilian modern texts differ in spelling (no doubled letters, no `ph`), so lookup needs an old-to-new folding. Exact headword matches cover 57% of running words in ARC 1911 and 56% in BPM, 69% with accents ignored; inflection has to supply the rest.

### Filipino / Tagalog (`tl`)

No public-domain Tagalog-to-Tagalog dictionary was found.

| Work | Direction | URL | Size | Fit and quality |
|---|---|---|---|---|
| **Sofronio Calderón (1878-1953), *Diccionario Inglés-Español-Tagalog*, 1915** | English to Spanish and Tagalog | `https://raw.githubusercontent.com/GITenberg/Diccionario-Ingles-Espa-ol-Tagalog--13-Con-partes-de-la-oracion-y-pronunciacion-figurada_20738/4899a8755a95381733362668bcdf5bde582b30a8/20738-8.txt` (ISO-8859-1) | about 17,700 entries (my parse); 1.2 MB | Proofread (Distributed Proofreaders). Spelling suits the Bible. SHA-256 `be89184cbe52c4766340443fc6b55cf85507fe3f8ec782dd6f2de9850753bdcb` |
| Charles Nigg, *Tagalog-English and English-Tagalog Dictionary*, 1904 | both | `IA:atagalogenglish00nigggoog` | 1.35 MB | OCR, two columns, frequent character errors |
| Pedro Serrano Laktaw, *Diccionario Tagálog-Hispano*, 1914 | Tagalog to Spanish | `IA:apz7330.0001.001.umich.edu` | 4.9 MB | OCR readable but noisy. Right direction, but the reader needs Spanish |

Calderón runs the wrong way, so build a reverse index from each Tagalog word in a gloss back to its English headwords. 78% of the Bible's running words occur somewhere in the glosses, but many of those are function words or loose matches: show results as "English words translated with this", not as definitions.

### Hebrew (`he`)

**David Kimhi (Radak), *Sefer HaShorashim*, c. 1200, Berlin 1847 edition.** A Hebrew-language dictionary of biblical roots, with verse citations. The best match in this report between dictionary and text.

- Source: Sefaria. Version list: `https://www.sefaria.org/api/texts/versions/Sefer_HaShorashim`. Entries: `https://www.sefaria.org/api/texts/Sefer_HaShorashim,_%D7%90%D7%94%D7%91?context=0`, following each response's `next` field.
- Terms: that version is marked **Public Domain** by Sefaria.
- Format: JSON, one entry per request, pointed Hebrew with HTML. Entry count not determined; 12 consecutive entries averaged 1.6 KB of text, so a few MB in all is a rough guess.
- Sample: `אהב וְיִשְׂרָאֵל אָהַב אֶת־יוֹסֵף (בראשית לז, ג), כַּאֲשֶׁר אָהֵב אָבִיו`. Clean.
- Caveat: headwords are roots, and the language is medieval rabbinic Hebrew.

Also **Brown-Driver-Briggs, 1906** (Hebrew to English), marked Public Domain on Sefaria, sampled and clean. Ben-Yehuda's Hebrew dictionary is on Sefaria with no licence stated and was completed by editors who died much later, so it is left out.

Use `wlc` for clicking. The `hlc` file has no spaces between words.

### Swedish (`sv`)

| Work | URL | Terms | Size | Fit and quality |
|---|---|---|---|---|
| ***Ordförklaringar och sakupplysningar*** (notes to the 1917 Bible) | `.../rawzip/Swe1917Of.zip` | "Public Domain" | 344 entries; 61 KB | Written for that translation. Proofread. My reader could not decompress 14 entries (the module appears to lack its last block): check with the SWORD library |
| A. F. Dalin, *Svensk handordbok*, 1868 | `IA:svenskhandordbok00dali` | no known restrictions (Library of Congress) | 3.1 MB | Monolingual. OCR good. Pre-1906 spelling (`hv`, `f`/`fv`), needs mapping to the Bible's |
| *Folkskolans ordlista*, 1920 (author not checked) | `https://archive.org/download/arkivkopia.se-runeberg-folkord/folkord.txt` | none stated; Runeberg text | 420 KB, "20,000 words, over 4,000 explanations" per its title | Modern spelling. Mostly a word list with short glosses for hard words. OCR good |
| Dalin, *Ordbok öfver svenska språket*, 1850 | `IA:Dalin_Ordbok_ofver_svenska_spraket_1` | PD mark | 6.4 MB (volume 1; volume 2 not found) | Not sampled. A better digitisation is in list B |

Check the editors' death dates for *Folkskolans ordlista* before using it.

### Spanish (`es`)

**Real Academia Española, *Diccionario de la lengua castellana*, 14th edition, 1914.** Monolingual.

- **Used:** `IA:diccionariodelal0000unse_q9u2` (the Internet Archive's own scan of the 1914 printing, Tesseract OCR), 11 MB of text. The item states no licence or copyright status; the work is public domain by its date.
- **Not used:** `IA:diccionariodelal00realuoft` (University of Toronto scan, marked NOT_IN_COPYRIGHT). It was tried first: its OCR loses or garbles basic headwords (`Camino`, `Haber`, `Hijo`, `Bueno`, `Santo` among those not found).
- The importer finds entries by the shape of their first line, keeps the alphabetical run (`ch` and `ll` are letters), and repairs common misreadings of a headword (`Atear` to `Afear`) where that restores the order. What is left wrong: etymologies, Greek and Hebrew letters, abbreviations, and some headwords.
- Not in the dictionary because of its date: later words such as `líder`, `clan`, `control`.

No proofread public-domain alternative was found.

### Italian (`it`)

**Nicola Zingarelli (1860-1935), *Vocabolario della lingua italiana*, 1922.** Monolingual.

- `IA:VocabolarioDellaLinguaItaliana`, 15 MB, PD mark.
- Sample: `integrare. Rintegrare, rendere intero, perfetto, compiuto, aggiungendo ciò che manca.` OCR fair to good; two-column layout with `||` separators.
- Fit: same period as Riveduta 1924.
- Alternative: P. Petrocchi (1852-1902), *Nòvo dizionàrio scolàstico*, 1899, `IA:novodizionarios00petrgoog` (8.3 MB, Google scan, OCR good; headwords carry pronunciation accents).

### Polish (`pl`)

**M. Arct (died 1916), *Słownik ilustrowany języka polskiego*, 1916.** Monolingual, compact.

- `IA:slownikilustrowa0000marc_e9y9`, 3.3 MB. The metadata states no licence; the work is out of copyright by age.
- Sample: `Jesień, jedna z czterech pór roku, następująca po lecie`. OCR good; picture captions intrude.
- Fit: Gdańska in this modernised spelling is close. Old words in the Bible (`żywot` in another sense) may be missing.
- Larger alternative: the Warsaw dictionary (Karłowicz, Kryński, Niedźwiedzki, 1900-1927). No downloadable text of it was confirmed.

### Hungarian (`hu`)

**Mór Ballagi (1815-1891), *A magyar nyelv teljes szótára*, 1868.** Monolingual.

- `IA:amagyarnyelvtel00ballgoog`, 4.8 MB, NOT_IN_COPYRIGHT, Google scan. The work has two volumes; which one this is, and where the other is, still needs checking.
- Sample: `Ember-alak, fn. embert ábrázoló alak. -áldozat, fn. 1) leölt emberekből való áldozat`. OCR good. Compounds are run into their first element's entry with `-`.
- Fit: close to the 1908-revised Károli in vocabulary; older spelling (`cz`).
- Larger: Czuczor and Fogarasi, 1862-1874, six volumes. `IA:magyarnyelvszt00czucuoft` is one volume (5 MB, OCR good). A free digital edition is at `mek.oszk.hu/14700/14716` (blocked; a search result says it is marked not copyright-protected, which I could not read).

### German (`de`)

**J. C. Adelung (1732-1806), *Grammatisch-kritisches Wörterbuch*, 1811 edition.** Monolingual.

- `IA:grammatischkriti01adeluoft` to `grammatischkriti04adeluoft`, about 7 MB each, NOT_IN_COPYRIGHT (University of Toronto).
- Sample: `Die Beſchließerinn ... an einigen Orten, beſonders Oberdeutſchlandes; ſo viel als Ausgeberinn, Haushälterinn`. Fraktur OCR, better than expected; long s and some confusions to repair.
- Fit: older than Luther 1912's spelling (`bey`, `-inn`). It explains Luther-era vocabulary well.
- Alternative: Hermann Paul, *Deutsches Wörterbuch*, 1897, `IA:deutscheswrter00pauluoft` (4.5 MB). Right period, much worse OCR.

A proofread Adelung probably exists on blocked sites: check their terms before counting on it.

### Russian (`ru`)

**V. I. Dal (1801-1872), *Толковый словарь живого великорусского языка*, 3rd edition, 1903-1909.** Monolingual, about 200,000 words (reported, not counted).

- `IA:dal_slovar_3-1` to `dal_slovar_3-4`, PD mark. File names are Cyrillic, for example `Даль. Толковый словарь живого великорусского языка (3 изд.). Т.1_djvu.txt` (8.6 MB); volume 1 alone was sampled.
- Sample: `Выскопить, выскоплять кого, скопить, оскоплять; ||о животныхь: класть, легчить.` OCR fair.
- Fit: pre-reform spelling against a Synodal text in modern spelling; fold `ѣ і ѳ ѵ` and final `ъ`. Entries are grouped in word families, which complicates splitting.
- Much better: Russian Wikisource has the entries proofread in both spellings (about 56,700 pages in modern spelling, per search). Needs `ru.wikisource.org`. Wikisource labels contributions CC BY-SA; the underlying text is public domain. The owner should decide whether that is acceptable.

### Norwegian Nynorsk (`nn`)

***Nynorsk ordbok for rettskriving og litteraturlesnad*, 1920.** `https://archive.org/download/arkivkopia.se-runeberg-nyno1920/nyno1920.txt` (700 KB).

- Sample: `Mangmenne n folkemengde ... Manntal n.` Spelling list with short riksmål glosses. OCR good.
- Fit: **poor to fair.** The Bible is a 2020s translation; this predates the 1938 and later reforms. Partial help only.
- Author, licence and editors' death dates are not stated in the item: verify first.
- Ivar Aasen, *Norsk Ordbog*, 1873 and 1918 (`IA:norskordbogmedda00aase`): the Fraktur OCR sample was not usable.

### Swahili (`sw`)

No public-domain monolingual dictionary was found.

**A. C. Madan (died 1917), *Swahili-English Dictionary*, 1903.** `IA:swahilienglishdi00madauoft`, 1.7 MB, NOT_IN_COPYRIGHT.

- Sample: `Lowama, v. be in a wet condition, be soaked`. OCR fair; grammar abbreviations are damaged.
- Fit: older spelling in places (`hatta`, `-tt-`). Gives English definitions.

The 1939 *Standard Swahili-English Dictionary* is excluded: it is a committee work whose status I did not establish.

### Vietnamese (`vi`)

**Huỳnh Tịnh Paulus Của, *Đại Nam Quấc Âm Tự Vị*, 1895-1896.** Monolingual.

- `IA:dictionnaireanna0001huin`, 4.2 MB (one of the volumes). No licence stated; out of copyright by age.
- Sample: `Kim. c. Đồ bằng sắt, đánh tròn mà nhọn, có thể may.` The quốc ngữ is often right; Hán-Nôm characters are garbage, and sub-entries use `—` for the headword.
- Fit: southern Vietnamese of the 1890s against Cadman 1934. **Heavy clean-up.**
- *Việt-Nam Tự-Điển* (Khai Trí Tiến Đức, 1931) would fit better, but the archive.org copy (`bwb_S0-ECZ-512`) refuses download.
- Lê Văn Đức's 1970 dictionary on archive.org carries a PD mark that I do not believe: co-author Lê Ngọc Trụ died in 1979. Not proposed.

### Japanese (`ja`)

The Bible is Meiji-period classical Japanese, so **大槻文彦, *言海* (Genkai), 1889-1891** would be an ideal match (author died 1928). No usable text was reachable.

- NINJAL lists a 言海 data set at `www2.ninjal.ac.jp/textdb_dataset/en/genk/` (blocked; format and terms unknown).
- The National Diet Library has a plain-text record for 大言海, the later expansion (blocked; terms and rights of its co-editors unchecked).
- Hepburn's Japanese-English dictionary (`IA:ajapaneseenglis00hepbgoog`): the OCR garbles the Japanese script, so it cannot be matched against the Bible. English Wikisource has only a few pages of it.

### Korean (`ko`): nothing usable

Gale's Korean-English dictionary (`IA:KoreanEnglishDictionary`) and Underwood's of 1890 (`IA:concisedictionar00unde`) are OCR'd as English; the Underwood sample shows the Hangul destroyed (Gale's was not sampled). The *조선말 큰사전* (1947-1957) has an unsettled status and no text was found.

### Czech (`cs`): nothing usable

Jungmann (1834-1839) is Czech-German, not monolingual, and the OCR (`IA:bub_gb_oA4jAQAAMAAJ`) is mediocre, with German definitions in Fraktur. The twentieth-century Czech dictionaries are not public domain.

### Danish (`da`): nothing usable

- C. Molbech, *Dansk Ordbog*, 1833 (`IA:danskordbogindeh01molbuoft`, `...02molbuoft`): Fraktur OCR unreadable. The 1859 edition was not checked.
- *Dansk-norsk-engelsk ordbog*, 1897 (`IA:dansknorskengels00magnuoft`): the English reads well, but the Danish headwords are garbled.
- *Ordbog over det danske Sprog* (1918-1956) would be ideal; no public-domain release of it was found.

A new OCR of the Molbech page images with a Fraktur Danish model might work. That is a project of its own.

### Norwegian Bokmål (`nb`): nothing usable

The text is a modern machine translation. Public-domain dictionaries are either Dano-Norwegian of about 1900 (see Danish) or restricted (Brynildsen's 1927 Norwegian-English is access-restricted on archive.org).

### Not listed: Greek, Latin, Dutch

- **Greek:** Abbott-Smith, *Manual Greek Lexicon of the New Testament*, `.../rawzip/AbbottSmith.zip`, "Public Domain", proofread, Greek to English. Recommended.
- **Latin:** not researched. The CrossWire Latin glossary states no licence.
- **Dutch:** only Petrus Weiland's *Nederduitsch taalkundig woordenboek* (1799-1811) turned up (`IA:nederduitschtaal01weiluoft`); not sampled.
- **French:** not researched, since there is no French text.

## B. Not public domain (do not add without the owner's decision)

| Source | Licence | Note |
|---|---|---|
| Wiktionary extracts (`kaikki.org`, blocked, not downloaded) | CC BY-SA and GFDL | All these languages, with inflected forms. The one source that would fill Czech, Danish, Korean, Bokmål and probably Japanese and Cherokee gaps. Attribution and share-alike would apply to the converted files |
| Språkbanken Dalin XML | CC BY 4.0 | Structured Swedish, 32 MB; `spraakbanken.gu.se` blocked |
| Webster 1828, `github.com/man4christ/1828-dictionary` (60,973 entries, sampled, clean) | MIT on the repository (text itself public domain) | Keep the MIT notice if used |
| Webster 1828, CrossWire `Webster1828` | CC BY-SA 4.0 | |
| `VieStrongsGreek` (CrossWire) | CC BY 4.0 | Greek to Vietnamese and English |
| `FVDPVietAnh` (CrossWire) | GPL | Vietnamese to English |
| `giellalt/dict-chr-eng` | CC BY 4.0 per GitHub (README leaves the name blank) | Very small (24 KB repository) |
| `CherokeeLanguage/cherokee-vocab-data` | Apache 2.0 on the repository | Much appears to derive from Feeling's 1975 dictionary, whose rights I did not verify |
| Raven Rock dictionary, `treeman1111/cherokee-sources` | none stated | Not usable without permission |
| `ambs/Dicionario-Aberto` XML of Figueiredo | no licence file seen | Use the Gutenberg text instead |
| Hunspell dictionaries, ordbokene.no, JMdict, 우리말샘, FreeDict | mostly GPL or CC (from my own knowledge, not checked) | Listed so they are not added by mistake |

**Cherokee in particular:** no public-domain dictionary was found that works with the syllabary. James Mooney's glossary in *Myths of the Cherokee* (1902, `IA:mythsofcherokee00moon`) is public domain but romanised, small and mostly names; not sampled.

## Plan

### 1. Metadata and files

- One folder per work: `content/lexicon/<id>/` with `meta.json` and `dictionary.json.gz` (teach `build_dictionary` to read it).
- Add to `meta.json`: `lang` (language of the headwords), `gloss_lang` (language of the definitions), `lookup` (folding and inflection profile), `kind: "dictionary"` for word dictionaries, and `subject: true` for Torrey, Smith and Easton so that word clicks skip them.
- Importer `scripts/dictionaries.py`, `fetch` and `import`, on the pattern of `scripts/sword.py`: URLs (GitHub ones at a commit) and SHA-256 in `config/dictionaries.json`, originals gzipped under `sources/dictionaries/<id>/`. Keep a small `fixes.tsv` per work for hand corrections, so re-imports keep them.
- For OCR works, the importer must report headword count, entries out of alphabetical order, and share of Bible words found, so quality can be judged before release.

### 2. Normalisation (the dictionary key)

One folding function, written in Python and in JavaScript, with a shared file of test cases. Start with NFC, unify apostrophes, drop soft hyphens, lowercase. Then, by language:

| Language | Rules |
|---|---|
| en, it, es, pt, tl | Ignore accents (keep `ñ`). Portuguese: old-to-new aliases (`ph`, `th`, doubled consonants) |
| de | Keep umlauts; `ß` = `ss`; aliases `bey`/`bei`, `th`/`t`, `-inn`/`-in` |
| da, nb, nn | Keep `æ ø å`; alias `aa` = `å` |
| sv | Keep `å ä ö`; aliases for pre-1906 `hv`, `fv`, `dt` |
| hu | Keep accents; `õ` to `ő`, `û` to `ű`; alias `cz` = `c` |
| cs, pl | Keep all diacritics |
| ru | `ё` = `е`; `ѣ`, `і`, `ѳ`, `ѵ` to modern letters; drop final `ъ` |
| vi | Keep tones; unify tone placement (`hoà`/`hòa`) |
| ja | NFKC; aliases for old kanji (`獨`/`独`) and historical kana |
| ko | NFC (never key on NFD) |
| he | Remove points and accents (U+0591-05C7), split at maqaf |
| grc | Remove accents and breathings |
| chr | **No lowercasing**: it turns the syllabary into the separate lowercase Cherokee block. Map that block back to capitals |

Keep the printed headword for display. Never discard a headword silently: the build should count and list those whose key is empty.

### 3. Shards and size

- Shard by a prefix of code points, deepening until a shard is under about 200 KB. Name files by hex code points (`05d0-05d4.json.gz`), which is safe in URLs and on case-insensitive disks. Put each dictionary's prefix list in its own `_shards.json`, not in `manifest.json`.
- Store shards gzipped and unpack in the browser with `DecompressionStream`. Pages counts stored bytes, so this saves about two thirds (measured: the current dictionary 23 MB to 9 MB; Figueiredo's text 13 MB to 4 MB). `sw.js` can cache them as it does now.
- Load nothing until a word in that language is looked up.

| Work | Text | Estimated on the site, gzipped |
|---|---|---|
| Figueiredo (pt) | 13 MB | 4-5 MB |
| Calderón (tl), with reverse index | 1.2 MB | under 1 MB |
| Radak (he) | a few MB (rough) | 1-2 MB |
| Swedish notes, Folkskolans, Nynorsk 1920 | about 1.2 MB | under 0.5 MB |
| RAE (es), Zingarelli (it) | 13-15 MB each | 4-6 MB each |
| Arct (pl), Svensk handordbok | about 3 MB each | 1-1.5 MB each |
| Ballagi (hu), both volumes | about 10 MB | 3-4 MB |
| Dal (ru) | about 35 MB | 11-13 MB |
| Adelung (de) | about 28 MB | 9-11 MB |
| Madan (sw), Đại Nam (vi) | 2-9 MB | 1-3 MB |

Total for everything: roughly 45-55 MB per copy gzipped, against about 140 MB plain. Gzipped it fits twice within the space left, but not comfortably. Also: add a CI step that fails over 950 MB combined (nothing checks today), and consider leaving the largest dictionaries out of staging, or publishing dictionaries from a second repository's Pages site.

The repository grows too: vendored originals add perhaps 40-60 MB.

### 4. Inflection

The site's Bibles are a closed vocabulary (for example 63,000 distinct forms in Hungarian, 62,000 in Korean, 12,000 to 44,000 in most others). So **resolve forms at build time**: for each dictionary, generate `form -> headword keys` for every word in the Bibles of its language, shard that like the dictionary, and add hand overrides. The browser only looks the form up. For typed words that are not in a Bible, fall back to exact match, then a few suffix rules, then the longest headword that begins the word, labelled "closest entry".

| Language | What the build step must do |
|---|---|
| en | Current rules, plus KJV forms (`-eth`, `-est`) and an irregular list (`spake`, `brethren`) |
| es, pt, it | Verb ending tables back to the infinitive; plurals and gender; attached pronouns (`dióle`, `dizendo-lhe`, `dirgli`) |
| de | Verb and case endings, `ge-` participles, separable prefixes, umlaut plurals; split compounds against the headword list, allowing `-s-`, `-es-`, `-n-` |
| da, nb, nn, sv | Definite and plural endings, verb endings, vowel changes; compounds as for German |
| ru, pl, cs | Ending-stripping per part of speech with stem alternations; irregular list |
| hu | Stacked suffixes, vowel harmony, verbal prefixes (`meg-`, `ki-`, `el-`). Expect the lowest accuracy among Latin-script languages |
| tl | Remove `mag-`, `nag-`, `um`, `in`, `ka-`, `-an`, `-in` and reduplication |
| sw | Remove noun-class and verb prefixes; match verb stems |
| he | Use the Strong's number on the `wlc` token to get the lemma, then map lemma to Radak's root; strip prefixes `ו ה ב כ ל מ ש` only as a fallback |
| ja | Longest match from the clicked position; classical conjugation table (`賜ふ`, `給へり`) |
| ko | Strip particles and endings, then longest match; stem plus `-다` |
| vi | No inflection. Longest match of 1 to 4 syllables around the click |
| chr | Heavy prefixing and fused forms. Not attempted without a dictionary |

Existing morphological dictionaries for these are mostly GPL or similar, so the plan writes its own rules. Show the matched headword and let the reader choose among candidates.

No Finnish (Finno-Ugric) text is enabled; Hungarian is the case that matters.

### 5. Clicking a word

- Do not wrap every word in a span for all languages. On click, find the character position (`caretPositionFromPoint`, with `caretRangeFromPoint` as fallback) and take the word there with `Intl.Segmenter(lang)`. Keep spans for tagged texts.
- Japanese: segmentation of classical text is rough (`賜ふ` splits in two), so match the dictionary from the clicked character instead. Vietnamese: pass the neighbouring syllables. Korean: pass the whole spaced word.
- Use the same segmentation for verse search highlighting, and give search its own folding in place of `norm()` (this changes search behaviour: test it).

### 6. Choosing the dictionary

- The clicked word already carries `lang`. Select dictionaries whose `lang` matches its base code, ordered by `order`; offer a picker when there are several.
- The word-study view replaces its English-only test with that selection. A dictionary pane ignores words of another language and says why.
- If there is no dictionary for the language, say so. Never send the word to another language's dictionary.
- A typed search needs a language choice, defaulting to the language of the open Bible.
- Mark bilingual works clearly ("definitions in English", or "reverse lookup").

## To-do list

### Phase 0: groundwork and existing defects
- [ ] Relabel "Webster 1828" in `meta.json`, README and UI, or replace it with the documented 1913 module
- [ ] Route lookups by language, so non-English words no longer reach Webster
- [ ] Folding function in Python and JavaScript with shared tests; stop reducing keys to `a-z`
- [ ] Code-point shards, gzip storage, `_shards.json`
- [ ] Size check in CI
- [ ] Repair `õ`/`û` in the Károli text

### Phase 1: proofread texts (most value for least work)
- [ ] Clicking in Latin-script, Cyrillic and other spaced texts
- [ ] Importer and `config/dictionaries.json`
- [ ] Portuguese: Figueiredo, with verb and plural rules and old/new spelling aliases
- [ ] Hebrew: Radak (and optionally Brown-Driver-Briggs), linked through `wlc` lemmas
- [ ] Greek: Abbott-Smith
- [ ] Filipino: Calderón with a reverse index, labelled as such
- [ ] Swedish: the 1917 Bible notes
- [ ] Optional: Easton beside Smith

### Phase 2: good OCR, monolingual (one at a time, each with a quality report)
- [x] Spanish: RAE 1914 (quality notes above; no Spanish speaker has proofread it)
- [ ] Italian: Zingarelli 1922
- [ ] Polish: Arct 1916
- [ ] Hungarian: Ballagi (find the second volume)
- [ ] Swedish: Dalin's handordbok
- [ ] Verify rights, then Norwegian Nynorsk 1920 and Folkskolans ordlista

### Phase 3: harder material
- [ ] Russian: Dal (ask about Wikisource first; it saves the OCR work)
- [ ] German: Adelung, with long-s and compound handling
- [ ] Swahili: Madan
- [ ] Vietnamese: Đại Nam, only if a sample chapter cleans up acceptably

### Phase 4: after the owner opens domains or decides
- [ ] Japanese: check Genkai's format and terms, then Japanese matching
- [ ] Better texts for Russian, German, Hungarian, Swedish
- [ ] Decide on list B. Wiktionary (CC BY-SA) is the only route found for Czech, Danish, Korean, Bokmål and perhaps Cherokee
- [ ] Otherwise, show "no public-domain dictionary is available for this language" for those

## Domains to allow

All were blocked from the research sandbox unless noted.

| Domain | For |
|---|---|
| `*.archive.org` (download hosts such as `dn760005.eu.archive.org`, `*.us.archive.org`) | Downloading the scans reliably |
| `ru.wikisource.org` | Proofread Dal |
| `www2.ninjal.ac.jp`, `dl.ndl.go.jp`, `lab.ndl.go.jp` | Japanese |
| `mek.oszk.hu` | Czuczor-Fogarasi |
| `lexika.digitale-sammlungen.de`, `www.deutschestextarchiv.de`, `de.wikisource.org` | Better German text |
| `runeberg.org` | Proofread Nordic texts |
| `spraakbanken.gu.se`, `svn.spraakbanken.gu.se` | Swedish Dalin (CC BY) |
| `ordnet.dk` | Confirm the terms of the Danish dictionary |
| `kaikki.org` | Only if Wiktionary is accepted |

`crosswire.org`, `github.com`, `raw.githubusercontent.com`, `archive.org` itself, `www.sefaria.org`, `en.wikisource.org` and `www.bf.org` work. `en.wikisource.org` added Easton (already on CrossWire) and a barely started Hepburn; `bf.org` added nothing further.

## Not verified

- Apart from RAE 1914, no scan was read beyond a small sample or parsed, so headword counts and clean-up effort for Phases 2 and 3 are unknown.
- Items I could not sample because a download host did not resolve: Dalin 1850, Petrocchi 1912, Aasen 1873, Larsen 1910, Czuczor's link file, Madan's second scan, Mooney. Items found only in search results are not proposed.
- Public-domain status rests on the source's own label or on publication and death dates, not on legal review. Editors and co-authors of the Nynorsk 1920 list, *Folkskolans ordlista*, RAE 1914 and Arct were not researched.
- Gzipped site sizes for works not yet downloaded are extrapolated from the two measured.
- Language-rule quality is untested.

Downloaded samples are in the research session's scratchpad only; nothing was added to `sources/`.
