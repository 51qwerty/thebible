# Strong's lexicons: originals of content/lexicon/strongs/

`scripts/originals.py` makes `hebrew.json` and `greek.js` from these; SHA-256 pins are in `config/originals.json`.
All were copied from the old application this site replaces and compared with upstream on 2026-12-15.

| File | Upstream | Terms stated there |
|---|---|---|
| `HebrewStrong.xml.gz` | byte-identical to openscriptures/HebrewLexicon at `21c9add13bc727d3a951361778e97e3ff7afd1ce` | CC BY 4.0 for the files; the text of Strong's dictionary is public domain. Credit the Open Scriptures Hebrew Bible Project. |
| `strongsgreek.xml.gz` | byte-identical to openscriptures/strongs `greek/StrongsGreekDictionaryXML_1.4/` at `0acd2f251c2d35ff8db2dece4e0593979d3ac223` | "Public Domain -- Copy Freely" (XML by Ulrik Petersen) |
| `strongs-greek-dictionary.js.gz` | openscriptures/strongs `greek/strongs-greek-dictionary.js`, with one added final newline | "Copyright 2009, Open Scriptures. CC-BY-SA. Derived from XML." |

The JavaScript file is needed for its order of entries and its header. `greek.js` is an adaptation of it, so its
CC BY-SA notice stays with it.

`hebrew.json` has the layout of sinri's `StrongXML2Json.php` (in the old application, CC BY 4.0), made from an
earlier revision of `HebrewStrong.xml`; `config/originals.json` lists the values kept from that revision.

## Where the site differs

* Greek: the published JavaScript dropped every Greek word quoted inside a derivation or definition ("from (much)
  and (grief;"). They are put back. Pronunciations quoted there, and the remarks outside the derivation, definition
  and KJV usage of an entry, are still not included.
* Hebrew: where an entry has two editorial notes, both are kept (the site does not show notes).
