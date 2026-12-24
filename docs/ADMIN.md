# Adding and managing content

Everything the site shows comes from folders under `content/`. You never edit code to add content.

```
content/<type>/<id>/
    meta.json     describes the item (name, language, license, ...)
    <data files>  depend on the type (below)
```

Types: `bible`, `translation`, `original`, `lexicon`, `crossrefs`, `commentary`, `sermon`, `notes` (see [NOTES.md](NOTES.md)), `wordlist` (see [WORD_LOOKUP.md](WORD_LOOKUP.md)), `map`, `manuscript`, `background` (texts that are not Scripture; see SOURCES.md).

Bible texts that come from the public repositories listed in [SOURCES.md](SOURCES.md) are not added by hand: they are described in `config/sources.json` and created by `python3 scripts/sources.py sync` (their `meta.json` says `"managed": "sources"`). To turn one off, set `"enabled": false` in the registry; to add another from the same repositories, see SOURCES.md. Everything below is for content you bring yourself.

## Two ways to add content

**1. Command line** (handles conversion for you):

```bash
python3 scripts/admin.py list                       # what is installed
python3 scripts/admin.py add <type> --id ... --file ...
python3 scripts/admin.py check                      # validate everything
python3 scripts/admin.py remove bible/web --yes
git add -A && git commit -m "Add WEB" && git push   # the site rebuilds itself
```

**2. No command line:** open `site/admin.html` in the running site. It builds the `meta.json`, tells you the exact folder, and checks your data file in the browser. Then upload both files to `content/<type>/<id>/` using GitHub's *Add file, Upload files*. Files that need conversion (XML, CSV, TXT) require the command line.

Always run `python3 scripts/admin.py check` (or just push; the build fails loudly) before publishing.

## meta.json

```json
{ "id": "web", "type": "bible", "name": "World English Bible", "short": "WEB",
  "lang": "en", "license": "Public domain", "source": "ebible.org", "description": "...", "order": 3 }
```

`id` must equal the folder name (lowercase letters, digits, `-`, `_`) and be unique across all types. `short` is the tab label. `order` sorts within a group.

## Verse numbering

If a text numbers verses differently from the KJV (Psalm titles counted as verses, Joel with four chapters, Vulgate psalm numbers), add `"versification": "org"` or `"vul"` to its `meta.json`, or to its entry in `config/sources.json`. See [SOURCES.md](SOURCES.md#verse-numbering). Check a few known verses afterwards, such as Psalm 23:1 and Joel 2:28.

## Recipes

### A. An English Bible version
Verse JSON in the format of the old `convertedJson` folder works unchanged.
```bash
python3 scripts/admin.py add bible --id web --name "World English Bible" --short WEB --lang en \
    --license "Public domain" --file ~/Downloads/web.json
```

### B. A translation in another language
```bash
python3 scripts/admin.py add translation --id rv1909 --name "Reina-Valera 1909" --short RV --lang es \
    --license "Public domain" --file ~/Downloads/rv1909.json
```

### C. Red letter
Add `redletter.json` to the Bible's folder (or pass `--redletter file.json`). Keys are verses. A value of `1` colors the whole verse. A list of `[start, end)` word-number ranges colors part of a verse, counting words from 0:
```json
{ "Matt.5.3": 1, "Matt.8.20": [[0, 12]] }
```
The "Red letters" switch appears in any pane showing a version that has this file.

### D. Cross references
The OpenBible.info set is already included (`config/sources.json`, id `openbible`; see [SOURCES.md](SOURCES.md#cross-references)). To add your own set, give a JSON file like `{"Gen.1.1": ["John.1.1", "Heb.11.3", "Prov.8.22-Prov.8.30"]}`, best first:
```bash
python3 scripts/admin.py add crossrefs --id myrefs --name "My cross references" --license "..." --file refs.json
```

### E. Original-language texts, and exact English-to-original links
Hebrew or Greek in OSIS XML (with `<w lemma="strong:H430">` words) or a Nestle-style TSV is converted into word-tagged text:
```bash
python3 scripts/admin.py add original --id wlc --lang he --file osmhb.xml
python3 scripts/admin.py add original --id nestle1904 --lang grc --file Nestle1904.csv
```
The TSV needs the header `BCV, text, func_morph, form_morph, strongs, lemma, normalized`. A second Greek edition (for example Byzantine) in the same format turns on **Compare original editions**.

**To make English clicks exact**, import a Strong's-tagged English text the same way:
```bash
python3 scripts/admin.py add bible --id kjv --file kjv-with-strongs.xml
```
The converter reads **OSIS** (container or milestone verses), **USFX** and **Zefania** XML, and works out which one a `.xml` file is (force it with `--format osis-xml|usfx|zefania`). Strong's numbers are taken from `<w lemma="strong:H430">` (OSIS) or `<w s="H430">` (USFX). Red letters (`<q who="Jesus">` or `<wj>`) are written to `redletter.json` when the folder does not already have one. Existing metadata and `redletter.json` are kept.

### E2. A whole Bible from a USFX, Zefania or OSIS file
```bash
python3 scripts/admin.py add bible --id bsb-local --name "Berean Standard Bible" --short BSB --lang en \
    --license "Public domain" --file ~/Downloads/eng-bsb.usfx.xml
```
Add `--lang` as an ISO code (`es`, `ja`, `zh-Hant`); the site uses it for the language group, fonts and text direction. For a text that other people publish and keep up to date, prefer the registry (SOURCES.md): it pins the version and keeps the credit.

### F. Commentary
A JSON file: book id, then chapter, then entries.
```json
{ "John": { "1": [ { "vs": 1, "ve": 5, "title": "The Word", "text": "Paragraph one.\n\nParagraph two." } ] } }
```
```bash
python3 scripts/admin.py add commentary --id my-notes --name "My commentary" --license "Mine" --file commentary.json
```

### G. Maps
`places.json`: `{"places": [{"id","name","lat","lon","type","refs":["Acts.9.3"],"desc"}]}`. To draw coastlines, add a basemap image and the latitude and longitude it covers:
```bash
python3 scripts/admin.py add map --id my-places --name "My places" --file places.json \
    --basemap ~/Downloads/basemap.png --bounds 26,10,44,50      # south,west,north,east
```
The starter map's `places.json` is generated by `python3 scripts/extras.py import` from OpenBible.info's data (CC BY 4.0); put your own notes and extra places in `config/places.json`, not in the generated file.

The fuller lexicons (`content/lexica/`), Bible Topics pages, creeds and Daily Light (`content/guide/`) come from the same script; `fetch` downloads anything missing and checks it against `config/extras.json`. Find Help's lists are in `config/help-topics.json`. Daily Light is the CrossWire `Daily` module in `sources/sword/`.

The starter map's base image is drawn from the public-domain Natural Earth files in `sources/natural-earth/`. After changing the map's `bounds`, run `python3 scripts/basemap.py`. If you use a different image, it must be one you have the right to publish.

### H. Manuscript notes and images
```bash
python3 scripts/admin.py add manuscript --id codex-a --name "Codex Alexandrinus" --description "..." \
    --license "..." --file images.json
```
`images.json`: `[{"label": "Page 1", "url": "https://.../page1.jpg", "thumb": "...", "page": "...", "ref": ["John.1", "John.2"]}]`. `ref` (one chapter or a list) is optional and limits the image to those chapters; `near` (a list) shows it under "Neighbouring pages" for chapters it might carry; `thumb` and `page` (the holder's page) are optional. An item may also carry `"links"` in `meta.json`: `[{"name", "url", "books": ["Gen"], "note"}]`. The manuscripts already included are made by `scripts/manuscripts.py`; see [MANUSCRIPTS.md](MANUSCRIPTS.md).

### I. Lexicons
Strong's: `add lexicon --id strongs --kind strongs --hebrew hebrew.json --greek greek.js`. Dictionary: `add lexicon --id webster1828 --kind dictionary --file dictionary.json` (an object of word to definition, or a list of `{word, definition}`). Add `"index": true` to `meta.json` when headings are phrases (topics, names): the pane then lists and searches them as printed. In an entry, `*text*` is emphasis and `{Ps.46.5|Ps 46:5}` is a clickable reference.

Calvin's commentaries are made with `python3 scripts/calvin.py fetch` then `import`, and Rashi with `scripts/rashi.py` the same way (see [Sources](SOURCES.md#commentary)).

Torrey, Smith and Clarke's commentary are made from CrossWire SWORD modules kept in `sources/sword/`: `python3 scripts/sword.py fetch` then `import`.

## Before you publish

- **Licenses.** Everything under `site/data/` is public and downloadable. Only add texts whose license allows republishing, and fill in `license` and `source`. The old project holds some texts (RSV, ISV, LEB, NSB and others) that may not be redistributable. For share-alike (CC BY-SA) texts the license has to travel with the data; SOURCES.md explains what that means here. `license_url` and `attribution` in `meta.json` appear under the verses and in the Sources and Licenses pane.
- **Tagging licenses.** A text can be public domain while its morphological tagging is not. The Nestle 1904 morphology is CC0 (`sources/nestle1904/`); check any file you add.
- **Strong's numbers.** The build fails on a number outside the lexicon (above G5624 or H8674). Such numbers are usually grammar codes.
- **Size.** GitHub warns about files over 50 MB and blocks files over 100 MB. The build fails if a generated file exceeds 2.5 MB. The host allows 20,000 files per site and 25 MiB per file. See [Hosting](HOSTING.md).

## Troubleshooting

| Symptom | Cause |
|---|---|
| `ERROR: ... id/type must match its folder` | The folder name differs from `id` in `meta.json`. |
| `warning: ... item skipped` | The data file is missing; the item is left out. |
| `No Bible text found` | No `bible` or `translation` item built; the site has no books to list. |
| Item missing in the Library | Push, wait for the Actions run, and refresh (the service worker serves fresh pages when online). |
| `No verses found` or very few | The file is not USFX, Zefania or OSIS, or uses a book code the converter does not know. Try `--format`. |
| `sources.py`: `Could not fetch commit` | The pinned commit no longer exists upstream (or in the fork). Run `sources.py pin`. |

## Faults in source texts

`scripts/cleanup.py` repairs markup, encoding damage and misplaced headings at build time, so a re-import cannot bring them back. The build fails if any verse still holds markup or control characters. Verse numbering is converted group by group: only chapters that exchange verses are decided together.

## Downloaded files are pinned

SWORD modules, dictionaries and manuscript indexes are checked against SHA-256 values in `config/`. A new file is refused until you have looked at it and run the script's `fetch` with `--accept`.

## KJV, ASV, WEB, YLT, Darby, Strong's and Webster's

These are made from the originals in `sources/osis-bibles/`, `sources/strongs/` and `sources/webster/`, and the build fails if their content files differ from what `scripts/originals.py` makes. Do not edit the files by hand, or re-copy them with the old-repo migration script; correct the converter or `config/originals.json`, then run `python3 scripts/originals.py import`. Each folder's README says where its originals came from.

## Dictionaries for other languages

```
python3 scripts/dictionaries.py fetch    # originals into sources/dictionaries/, SHA-256 in config/dictionaries.json
python3 scripts/dictionaries.py import   # writes content/lexicon/<id>/
```

A dictionary appears for every Bible whose `lang` matches the dictionary's. After changing the folding rules in `scripts/lang_rules.py`, change `site/js/core/fold.js` to match.
