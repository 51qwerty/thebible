# Candidate Bible texts

Researched on 2026-12-16. Imported since: Danish OT 1871, NT 1907 (2026-12-22); the rest are not imported yet. For the Bibles on open.bible (Biblica's free-Bible hub), including Biblica Open editions of some of these languages, see [open.bible](OPEN_BIBLE.md) and [Sources](SOURCES.md#openbible). The list covers public domain, CC0, CC BY, and CC BY-SA texts that the site doesn't carry.

## How to read the tables

- **Verified: Yes** means that a rights statement from the distributor was read and a sample of the text was checked. It isn't legal advice, and for the public domain texts it isn't independent proof of the printing that was transcribed.
- **PD notice** and the Creative Commons links are eBible.org's per-translation copyright pages, as mirrored in [BibleNLP/ebible](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/README.md) at `2bde52b`.
- **CrossWire** evidence is the module's `.conf` file in the linked archive.
- Edition years that the linked statement doesn't give come from general bibliographic knowledge. Confirm them before you write credit lines.
- eBible.org couldn't be reached from the research machine. No eBible download was fetched, so eBible sources have no SHA-256. Record one at import.
- "v" means verses. For scrollmapper texts, counts are of non-empty verses in the file. For eBible texts, they're the counts in eBible's catalog.

## Recommended order of import

### First: missing major languages

| Language | Edition, year | Rights and evidence | Coverage | Source | Format | Verified |
|---|---|---|---|---|---|---|
| French | Louis Segond, 1910 | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/fra-fraLSG-copr.htm) | 66 books; 31,170 v | [eBible `fraLSG`](https://ebible.org/Scriptures/fraLSG_usfx.zip) | USFX | Yes |
| French | Crampon, 1923 (Catholic) | PD, [CrossWire `frecrampon.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 73 books; 35,486 v; 124 empty | [scrollmapper `fr/FreCrampon`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/fr/FreCrampon) | JSON | Yes |
| French | David Martin, 1744 | PD, [CrossWire `frebdm1744.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66 books; 31,166 v | [scrollmapper `fr/FreBDM1744`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/fr/FreBDM1744) | JSON | Yes |
| Greek (Septuagint) | Brenton's Greek text (1851) | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/grc-grcbrent-copr.htm) | OT and Apocrypha; publisher counts 36 + 16 books, 22,561 OT v | [eBible `grcbrent`](https://ebible.org/Scriptures/grcbrent_usfx.zip) | USFX | Partly: see note 1 |
| Chinese (Literary) | Union Version, Wenli (和合文理), 1919/1923 | PD, [CrossWire `chiunl.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66 books; 31,095 v | [scrollmapper `lzh/ChiUnL`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/lzh/ChiUnL) | JSON | Yes: note 2 |
| Arabic | Smith and Van Dyck, 1865 | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/arb-arb-vd-copr.htm) | 66 books; 31,104 v | [eBible `arb-vd`](https://ebible.org/Scriptures/arb-vd_usfx.zip) | USFX | Yes: note 3 |
| Greek (modern) | Vamvas, 1850 | PD, [CrossWire `grevamvas.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66 books; 31,102 v | [scrollmapper `el/GreVamvas`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/el/GreVamvas) | JSON | Yes |
| Danish | OT 1871, NT 1907 | PD, [CrossWire `daot1871nt1907.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66 books; 31,063 v | [scrollmapper `da/DaOT1871NT1907`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/da/DaOT1871NT1907) | JSON | Yes: note 4. **Imported 2026-12-22 as `danish1871`** |

### Second: fuller coverage and more major languages

| Language | Edition, year | Rights and evidence | Coverage | Source | Format | Verified |
|---|---|---|---|---|---|---|
| Swahili | Unlocked Literal Bible, 2019 | [CC BY-SA 4.0](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/swh-swhulb-copr.htm) | 66 books; 31,101 v. Adds the OT and Philippians | [eBible `swhulb`](https://ebible.org/Scriptures/swhulb_usfx.zip) | USFX | Yes |
| Hindi | Indian Revised Version, 2017–2019 | [CC BY-SA 4.0](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/hin-hin2017-copr.htm) | 66; 31,104 v | [eBible `hin2017`](https://ebible.org/Scriptures/hin2017_usfx.zip) | USFX | Yes |
| Bengali | Indian Revised Version | [CC BY-SA 4.0, eBible catalog](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/translations.csv) | 66; 31,096 v | [eBible `benirv`](https://ebible.org/Scriptures/benirv_usfx.zip) | USFX | Partly: note 5 |
| Urdu (Devanagari script) | Indian Revised Version | [CC BY-SA 4.0](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/urd-urd-copr.htm) | 66; 31,104 v | [eBible `urd`](https://ebible.org/Scriptures/urd_usfx.zip) | USFX | Yes |
| Marathi, Punjabi | Indian Revised Version | CC BY-SA 4.0: [mar](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/mar-mar-copr.htm), [pan](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/pan-pan-copr.htm) | 66 each | [eBible `mar`](https://ebible.org/Scriptures/mar_usfx.zip), [eBible `pan`](https://ebible.org/Scriptures/pan_usfx.zip) | USFX | Yes |
| Tamil, Telugu, Gujarati, Kannada | Indian Revised Version | [CC BY-SA 4.0, eBible catalog](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/translations.csv) | 66 each | [eBible `tam2017`](https://ebible.org/Scriptures/tam2017_usfx.zip), [eBible `tel2017`](https://ebible.org/Scriptures/tel2017_usfx.zip), [eBible `guj2017`](https://ebible.org/Scriptures/guj2017_usfx.zip), [eBible `kan2017`](https://ebible.org/Scriptures/kan2017_usfx.zip) | USFX | Partly: note 5 |
| Persian | Old Persian Version (19th century) | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/pes-pesOPV-copr.htm) | 66; 31,090 v | [eBible `pesOPV`](https://ebible.org/Scriptures/pesOPV_usfx.zip) | USFX | Yes: note 6 |
| Serbian | Karadžić and Daničić, 1865 | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/srp-srp1865-copr.htm) | 66; 31,100 v | [eBible `srp1865`](https://ebible.org/Scriptures/srp1865_usfx.zip) | USFX | Yes |
| Burmese | Judson, 1835–1840 | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/mya-myajvb-copr.htm) | 66; 31,102 v | [eBible `myajvb`](https://ebible.org/Scriptures/myajvb_usfx.zip) | USFX | Yes |
| Chinese (Mandarin) | Free Easy-to-read Bible, 2022 | [CC BY-SA 4.0](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/cmn-cmnfeb-copr.htm) | NT only, 7,959 v | [eBible `cmnfeb`](https://ebible.org/Scriptures/cmnfeb_usfx.zip) | USFX | Yes: note 7 |
| Arabic | Ketab El Hayat, 1997/2012 | [CC BY-SA 4.0 (Biblica)](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/arb-arbnav-copr.htm) | 66; 31,103 v | [eBible `arbnav`](https://ebible.org/Scriptures/arbnav_usfx.zip) | USFX | Yes: note 8 |
| German | Schlachter, 1951 | [CC BY 4.0](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/deu-deu1951-copr.htm) | 66; 31,102 v | [eBible `deu1951`](https://ebible.org/Scriptures/deu1951_usfx.zip) | USFX | Partly: note 9 |

### Third: historic translations

| Language | Edition, year | Rights and evidence | Coverage | Source | Format | Verified |
|---|---|---|---|---|---|---|
| English | Geneva Bible, 1599 | PD, [CrossWire `geneva1599.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66; 31,064 v; 40 empty | [scrollmapper `en/Geneva1599`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/en/Geneva1599) | JSON | Yes |
| Middle English | Wycliffe, about 1395 | CC BY-SA 4.0, [CrossWire `wycliffe.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 76 books; 36,227 v | [scrollmapper `enm/Wycliffe`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/enm/Wycliffe) | JSON | Yes |
| Church Slavonic | Elizabeth Bible, 1757 (modernized spelling) | PD, [CrossWire `cslelizabeth.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 76 books; 36,000 v | [scrollmapper `cu/CSlElizabeth`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/cu/CSlElizabeth) | JSON | Yes: note 10 |
| Syriac | Peshitta NT, BFBS 1905 | PD, [CrossWire `peshitta.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | NT only, 7,956 v | [scrollmapper `syr/Peshitta`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/syr/Peshitta) | JSON | Yes |
| Italian | Diodati, revised text of 1821 | [PD notice](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/ita-ita1885-copr.htm) | 66; 31,095 v | [eBible `ita1885`](https://ebible.org/Scriptures/ita1885_usfx.zip) | USFX | Yes |
| Swedish | Karl XII, 1873 printing | PD, [CrossWire `swekarlxii1873.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66; 31,075 v | [scrollmapper `sv/SweKarlXII1873`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/sv/SweKarlXII1873) | JSON | Yes |
| Norwegian Nynorsk | Studentmållaget, 1921 | PD, [CrossWire `norsmb.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 66; 31,060 v | [scrollmapper `nn/NorSMB`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/nn/NorSMB) | JSON | Yes: note 11 |
| Finnish | Biblia, 1776 | PD, [CrossWire `finbiblia.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 78 books; 35,445 v | [scrollmapper `fi/FinBiblia`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/fi/FinBiblia) | JSON | Yes: note 12 |
| French NT | Synodale, 1921 (with Psalms) | PD, [CrossWire `fresynodale1921.conf`](https://crosswire.org/ftpmirror/pub/sword/raw/mods.d.tar.gz) | 28 books; 10,418 v | [scrollmapper `fr/FreSynodale1921`](https://github.com/scrollmapper/bible_databases/tree/59b18c5af5845728c275d5b7178ad0d024172b1f/sources/fr/FreSynodale1921) | JSON | Yes |

## Importing

- **USFX:** download the file from eBible.org, then use `python3 scripts/admin.py add bible --id ID --file FILE.xml`. No new code is needed.
- **JSON:** `scripts/sources.py` imports scrollmapper's layout (`books[].chapters[].verses[]`) as format `scrollmapper` (`convert.scrollmapper_to_tagged`; checked by `scripts/verify/raw.py`). Each text is one more `items` entry: `path` is the JSON file, `sparse` lists it and the folder's `README.md`, and `sha256` pins the file. Books are found by name (`I Samuel`, `Revelation of John`); a name that isn't one of the 66 stops the import, so texts with deuterocanonical books need the name list extended first. Empty verses are left out.
- **Don't import from the BibleNLP corpus files.** They lose text. In `fra-fraLSG.txt`, Joel 4 (English Joel 3), Numbers 17:14 onward, and Malachi 3:19 onward are blank. Use them only to sample text.
- **Versification:** check each text. Crampon numbers Joel and Malachi as Hebrew does and has deuterocanonical books. Martin has 9 verses in Psalm 3. Church Slavonic uses Septuagint psalm numbers. `rsc`, `lxx`, `org`, and `vul` tables are in `sources/versification/`.
- **Markup:** some JSON texts keep brackets for supplied words or variant readings (Crampon, Martin, Danish, Nynorsk). `DaOT1871NT1907` uses `[ ]` and, in places, `( )`; it has no braces (the earlier note said it did). Brackets are kept in the verse text as printed, because they mean two things (words the translators supplied, and passages the editors doubt, such as Mark 16:9-20 and John 7:53-8:11) and the site's italic ranges can mark only the first. Brackets that open in one verse and close in a later one (Mark 16:9-20, John 5:3-4, John 8:1-11, Acts 24:6-8, Romans 16:23-24) can't be paired within a verse either. The site uses `{ }` itself for psalm titles, so no braces may be added to a text.
- **Share-alike:** the CC BY-SA obligations in [Sources](SOURCES.md) apply. Biblica texts also have trademark terms.

## Notes

1. **Septuagint:** the sample has Ecclesiastes, and Exodus 20 has all three commandments that were checked. These are two of the places where First1KGreek failed. Nehemiah, Daniel, and Esther are absent from the BibleNLP sample, probably because the extraction drops combined or Greek book codes. Confirm them in the eBible USFX.
2. **Wenli:** the punctuation is the old style (、 only), so the problem in note 13 doesn't apply. The text source is Chinese Wikisource.
3. **Van Dyck:** CrossWire's `AraSVD` module restricts its own digitization to non-commercial SWORD use. Use the eBible file, not that module. The text isn't in Unicode NFC order. Don't assume that search matches without normalization.
4. **Danish:** both editions are on the site as separate Bibles under Danish: `danish` (OT 1931, NT 1907) and `danish1871` (OT 1871, NT 1907). Rights of the second were read in the source itself: scrollmapper's `README.md` for the file says "License: Public Domain", and CrossWire's `daot1871nt1907.conf` says "Public Domain. Copy freely." and credits Dr. Ulrik Sandborg-Petersen (Scripture Systems ApS) for the OCR and proof-reading. File SHA-256 `f2321426…c2118` (the full value is in the Checksums table). The file has 66 books, 31,104 verse slots, 41 of them empty (31,063 stored). Its numbering follows the Hebrew in some chapters and the KJV in others; after `org+vul`, 12 chapters differed from the KJV by 1 to 4 verses: Gen 43, Num 29, 1 Sam 23, Job 38, Job 41, Dan 5, Dan 10, Hos 11, Hos 13, Jonah 1, Nah 1, Zech 1. QA-01 (2026-12-22) placed them with evidenced overrides in `config/verify/versify_overrides.json` (see [DATA_VERIFICATION.md](DATA_VERIFICATION.md#153-verse-numbering-of-danish-czech-swedish-and-hungarian)); nine chapters still show a short count because the edition prints the last verses of a chapter as one verse. The CrossWire module list also has `daot1931nt1907` (the 1931 OT, with the same original spelling); it was not imported.
5. The license comes from eBible's catalog only: the copyright pages weren't read (Bengali's isn't in the mirror). Read them before import.
6. **Persian:** eBible credits "Wycliffe Bible Translators", which can't be right for a 19th-century translation. Fix the credit line from a better source.
7. A recent, one-ministry translation developed from the English Free Bible Version. Review its method and quality before import.
8. The mirrored copyright page is dated 1988, 1997; the catalog says 1988, 1997, 2012.
9. eBible states CC BY 4.0 from the Geneva Bible Society. CrossWire's `GerSch` module of the 1951 text says non-commercial only. Confirm with the publisher.
10. Source is rusbible.ru.
11. A human translation. The loaded Nynorsk and Bokmål texts are machine translations.
12. This is the 1776 text, not the 1933/38 text that was turned off.

## Other options not checked in detail

- **German:** Elberfelder 1905 and Luther 1545 (scrollmapper `GerElb1905`, `GerBoLut`). CrossWire's Elberfelder note also mentions a R. Brockhaus copyright.
- **Spanish:** Reina-Valera 1865 (`SpaRV1865`).
- **Czech:** Kralice 1613 (eBible `ces1613`), close to the loaded `bkr`.
- **More languages with open licenses in eBible's catalog:** Malayalam (`mal2015`), Nepali (`npiulb`), Yoruba, Igbo, Hausa, Chichewa, Shona, Luganda, Twi, Ewe, Cebuano, Ilocano, Haitian Creole, Esperanto, Albanian, Tongan, and Hawaiian.
- **Gothic:** `Wulfila` is a fragment (3,626 v) with encoding damage.
- **Latin:** the Clementine Vulgate is already loaded. CrossWire also has other Vulgate editions.

## Rejected or on hold

| Text | Reason |
|---|---|
| Chinese Union Version: CrossWire `ChiUn`, `ChiUns`; eBible `cmn-cu89s`, `cmn-cu89t` | Note 13. Labelled public domain, but carries modern punctuation |
| Chinese Studium Biblicum (思高本), `ChiSB` | Labelled public domain. A 20th-century Franciscan translation (complete in 1968) |
| Burmese Common Language Bible, eBible `mya` | Labelled public domain. Its own page says © 2005 Bible Society of Myanmar |
| Ukrainian Ogienko, `UkrOgienko` | Labelled public domain. Published 1962; the translator died in 1972 |
| Japanese `jpn1965` (新改訳) | Labelled public domain. A 1965 translation by a society that still publishes it |
| Japanese Denmo, `JapDenmo` | Public domain, but only 13 books in the file |
| German Menge, 1939 | Public domain in Germany. Probably under restored US copyright until the end of 2034 |
| French Darby, `FreJND` | The file is the publisher's 2024 revision (BPC v2.0) with added Strong's numbers. No statement from the publisher was read |
| French `frasbl` and Spanish `spablm` | eBible calls them drafts. The pages don't say how they were produced, so AI assistance can't be ruled out |
| French néo-Crampon Libre, `francl` | CC BY-SA 4.0, but the modernization method isn't stated. Use Crampon 1923 |
| French Segond 1910 with Strong's (CrossWire `FreSegond1910`) | Permission only. The plain eBible text is fine |
| Greek Septuagint, CrossWire `LXX` (Rahlfs, CCAT) | Non-commercial |
| Greek Septuagint, First1KGreek (Swete) | Faults; see [Data verification](DATA_VERIFICATION.md) |
| Hebrew NT (Delitzsch), CrossWire `HebDelitzsch` | Permission only. eBible's `heb` "Modern Hebrew" is labelled public domain without provenance |
| Turkish `TurNTB`, `TurHADI`, eBible `turytc` | Copyrighted or no derivatives |
| Thai King James (`ThaiKJV`, `thaKJV`) | Permission only or BY-NC-ND |
| Indonesian `ind`, `indayt` | `ind`: the catalog says CC BY-SA but the mirrored page (an older NT) says no derivatives. `indayt`: non-commercial |
| Urdu Geo (`urdgvu`, `urdgvr`, `urdgvh`) | BY-NC-ND |
| Dutch Canisius 1939, Croatian Šarić, Spanish Platense | Labelled public domain; term not established (mid-20th century) |
| Amharic `amh`, and World Bible Translation Center texts | Copyrighted |
| Esperanto from scrollmapper | 37 verses with broken characters. eBible `epo` is the alternative |
| Romanian `ron1924` and `ronbtf` | Same disputed Cornilescu claim as `rccv`, or no provenance |

13. **Chinese punctuation:** CrossWire's `ChiUn` was compared with eBible's "New Punctuation" `cmn-cu89t`. After ignoring spaces and the 神/上帝 and 裡/裏 variants, 24,279 of 30,816 verses (79%) are identical, punctuation included, and the text uses 「」 quotation marks. That is the reason `cuv` is turned off. A transcription of the 1919 printing with its own punctuation would be acceptable; none was found.

## Problems found in loaded texts

- **Danish (`danish`):** *Decided 2026-12-22: the owner approved using this Old Testament. The registry (`config/sources.json`) records the credit to Det Danske Bibelselskab, the 2027-01-01 date and the approval; the Sources pane and NOTICE.md show them. The text is unchanged.* Finding: eBible's [copyright page for the same 1907/1931 text](https://github.com/BibleNLP/ebible/blob/2bde52b4c2cfd7056cf4ed07c48969647df79744/metadata/licenses/dan-dan1931-copr.htm) says that only the NT is public domain and that the OT is © 1931 Det Danske Bibelselskab. The loaded OT differs from the 1871 text, so it appears to be the 1931 one. In the US, 1931 works enter the public domain on 2027-01-01; Danish term wasn't checked.

## Checksums

scrollmapper files (`sources/<path>/<name>.json` at `59b18c5`):

```text
38d366ec4f99fb576694a11412f1ac746032482e3477f5acd863f516eb7c2118  FreCrampon.json
f86c5a7902b579d159629474a6f451c28cf361728d718e59b5be94b9e6f8a49c  FreBDM1744.json
6b48e8441b3cb6e943ac97363f979ce304af7ec360bc42e6ba8cde36628d7e4a  ChiUnL.json
bfdb5aa5fad4094dbca9eb8009e8dbae169e23673d09bd6993b9638f3e923c67  GreVamvas.json
f2321426df4d6a82cd90947fcde3651e31a9cdb47828df1b6444609290e79de8  DaOT1871NT1907.json
94258cf6fd486759b4b7ad2af7186b49eff2e85b595bdce89fd5e0e6c226cf0d  Geneva1599.json
5c5d2a4256b76a68f0aee18abf6b735ca22ded24e9db384ccb1d10ce5b3df07a  CSlElizabeth.json
37c9cb852041264cefcb41cf7840246111748713dc32f2ddd2c9b10d7de3761b  Peshitta.json
442dc02f54b8a34c6e027e57813580cfb7fa85aa3445c0f18c1d9577bb826071  SweKarlXII1873.json
cdc2a3b8ec1d8ca155d9dd9fce367cdd8c32868d0bc5ac57e22f9498c8ca7e95  NorSMB.json
8e74099d9bfb5aecbf23c38f90bb016b176228d7529f5ccdb41739d26a1f7450  FinBiblia.json
14e222695d216d2bccd121dd31b7bb9480e34043e8948cac142f577f856ab593  FreSynodale1921.json
```

BibleNLP samples that were read (`corpus/` at `2bde52b`):

```text
238a9d145d1ffcc7b4aed63d27dd351c2ff0b7a31a7f2b2514507d094af4a271  fra-fraLSG.txt
f77257542016d791344baeeb5c3ff72b8e326b8476f391d4f889779c8ce8de07  grc-grcbrent.txt
e2086900557dfeea0c1ed5e6341ac10da2cfb860acbcfc976ef86d9954df3ca8  arb-arb_vd.txt
ed7081a31297f703d198ee06c03f5883c6d7ddbdd7ace1cb43a2361c6d3c3c9f  swh-swhulb.txt
981c71c62726c1c47046942fbe2877213cb4cde61a2555b10feae288b020d09d  hin-hin2017.txt
98036046fe7580d1d0f1cb3f22b78fcf8d7d3c6115f50c4534169e8db67406b9  ben-benirv.txt
736158fb9d94d55b874f01e9c0e2c0fbd80acfa213a68a41840da333fd848fd9  urd-urd.txt
6e3cfa649c93211948c6212b505f51792782d73b7eafee48f1576bef6bebd652  pes-pesOPV.txt
084641f82032dec6bb8521fb255237ff0f7734497b9d0d0e1c07f4d0194ec2db  srp-srp1865.txt
938733e2de27cae363c6654534053e251b1d46044a5d17c3975e82a5332e5799  mya-myajvb.txt
f4d76e69fe548ca9bd5e79a6029a9c7577472b3b32a822cccb7ffed974909535  cmn-cmnfeb.txt
6a0dbc7c641eadd64a48dd6013dd45a427838bb99d48d48e1e3024c3bb894829  arb-arbnav.txt
56244a00de20e216679c8031cce7452b82ae0e1ac40e608419bb1850ab08a829  deu-deu1951.txt
1a227ab3c479f053162e469f1f8653d69f440d1f95e0e7fb936819e4bae784b0  ita-ita1885.txt
```
