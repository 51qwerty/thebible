# Adding and managing content

Everything the site shows comes from folders under `content/`. You never edit code to add content.

```
content/<type>/<id>/
    meta.json     describes the item (name, language, license, ...)
    <data files>  depend on the type (below)
```

Types: `bible`, `translation`, `original`, `lexicon`, `crossrefs`, `commentary`, `map`, `manuscript`.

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
The OpenBible.info set (check its license on the download page) converts directly:
```bash
python3 scripts/admin.py remove crossrefs/sample --yes
python3 scripts/admin.py add crossrefs --id openbible --name "OpenBible.info cross references" \
    --license "See openbible.info" --file ~/Downloads/cross-references.txt
```
Your own set: a JSON file like `{"Gen.1.1": ["John.1.1", "Heb.11.3", "Prov.8.22-Prov.8.30"]}`, best-ranked first.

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
The converter supports OSIS with container-style `<verse osisID="...">` elements. If your file uses milestone verses it says so; send the error and the converter can be extended. Existing metadata and `redletter.json` are kept.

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
Use a basemap you have the right to publish.

### H. Manuscript notes and images
```bash
python3 scripts/admin.py add manuscript --id codex-a --name "Codex Alexandrinus" --description "..." \
    --license "..." --file images.json
```
`images.json`: `[{"label": "Page 1", "url": "https://.../page1.jpg", "ref": "John.1"}]`. `ref` is optional and limits the image to that chapter.

### I. Lexicons
Strong's: `add lexicon --id strongs --kind strongs --hebrew hebrew.json --greek greek.js`. Dictionary: `add lexicon --id webster1828 --kind dictionary --file dictionary.json` (an object of word to definition, or a list of `{word, definition}`).

## Before you publish

- **Licenses.** Everything under `site/data/` is public and downloadable. Only add texts whose license allows republishing, and fill in `license` and `source`. The old project holds some texts (RSV, ISV, LEB, NSB and others) that may not be redistributable.
- **Greek tagging.** The Nestle 1904 text is old, but the morphological tagging in a given file may carry its own license. Confirm it.
- **Size.** GitHub warns at 50 MB and blocks at 100 MB per file. The build fails if any generated file passes 2.5 MB.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `ERROR: ... id/type must match its folder` | The folder name differs from `id` in `meta.json`. |
| `warning: ... item skipped` | The data file is missing; the item is left out. |
| `No Bible text found` | No `bible` or `translation` item built; the site has no books to list. |
| Item missing in the Library | Push, wait for the Actions run, and refresh (the service worker serves fresh pages when online). |
| `No <verse osisID=...> containers found` | The OSIS file uses milestone-style verses. |
