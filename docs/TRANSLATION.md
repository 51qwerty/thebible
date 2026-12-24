# Translating the site's own wording

The menus, buttons, labels and notices are translated. Nothing else is: Bible text, Greek and Hebrew, sermons, commentaries, dictionaries, titles of works, credits and license wording stay as published.

| File | What it is |
| --- | --- |
| `site/js/core/i18n.js` | `tr()`, `trn()` and `trx()`, which look a text up. The English in the code is the key. |
| `config/ui-strings.json` | Every text, and the files it is used in. Generated: don't edit it. |
| `site/i18n/<language>.json` | One language: its texts, book names and book abbreviations. |
| `scripts/ui_strings.py` | Makes the list and checks the languages. |

A language file ships with the site and is saved for offline use. A text that a file lacks is shown in English.

## Status

Spanish, French, Arabic, Simplified Chinese and Traditional Chinese are **machine-drafted** (Claude, December 2026). No fluent speaker has checked them. `meta.status` in each file says so; change it when someone has.

The names of the Hebrew and Aramaic verb stems (Qal, Niphal and so on) are left in English on purpose, so the script reports 17 texts still in English. Text that comes from the library's own data (names, descriptions, cautions and credits of works) is not in the list and also stays in English.

## Correct a translation

1. Edit the text in `site/i18n/<language>.json`. Leave the English key as it is, and keep `{0}`, `{1}`: values go there. They may change order.
2. Run `python3 scripts/ui_strings.py --check`.

Where a text has a number, the file gives the plural forms that the language has: `one` and `other` for Spanish and French, `other` for Chinese, and all six for Arabic.

`zh-Hant.json` was first converted from `zh-Hans.json` with OpenCC (Taiwan wording) and then corrected. It is now a file of its own: a change in one of the two has to be made in the other as well.

## Change or add wording in the code

1. Wrap the English: `tr('Copy link')`. Use `{0}` for a value, not a template string. Text after `##` is a note for translators: `tr('Word##the Microsoft program')`.
2. Run `python3 scripts/ui_strings.py` and commit `config/ui-strings.json`. A test fails when the list is out of date.
3. `python3 scripts/ui_strings.py --todo fr` lists what French still needs. Changing the English makes a new key, so its translations have to be moved to it.

Never put published text through `tr()`. Give it `textAttrs(language)` instead, which states its language and direction.

## Add a language

1. Copy a file in `site/i18n/`, and translate its texts, `books` and `abbr`.
2. Add its code to `LANGUAGES` in `site/js/core/i18n.js` (and to `RTL` if it is written right to left), and its plural forms to `FORMS` in `scripts/ui_strings.py`.
3. Run `python3 scripts/ui_strings.py --check`, `node tests/i18n.test.mjs` and `python3 -m unittest tests/test_ui_strings.py`. The second checks that every book name and abbreviation finds its own book.
