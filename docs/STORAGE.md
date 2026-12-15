# Storage: what the built data weighs, and lossless packing

Measured on a real strict build (all content, including the sermons), 2026-12-15. Nothing is dropped or shortened by
anything described here; `content/` and `sources/` are untouched.

## Sizes of one built site (`site/data`)

| Part | Plain JSON | With `--pack` |
|---|---|---|
| text (Bible, translations, originals, footnotes) | 259 MB | 72 MB |
| commentary (chapters; the search index stays plain) | 106 MB | 48 MB |
| concordance (`conc/`) | 8 MB | 2 MB |
| sermons, dictionaries (already `.json.gz`) | unchanged | unchanged |
| whole `site/data`, per build output "MB uncompressed" | 488.3 MB | 226.9 MB |

Production and staging are both published, so the Pages artifact is about twice one site: roughly 977 MB plain
(over the 475 MB per-site guard in `scripts/build.py` and the deploy workflow) against roughly 454 MB packed.
The size guard and the deploy workflow are unchanged. The 1 GB Pages limit is the figure in `SOURCES.md` and `DEPLOY.md`.

## What packing does

`python3 scripts/build.py --pack` writes the large text shards as `name.json.gz` (gzip level 9, no timestamp, so the
output is reproducible): book text `text/<id>/<Book>.json`, footnotes `<Book>.extra.json`, commentary chapters, and
concordance shards. Small files (`red.json`, `native.json`, the search index, cross references, lexicon shards,
manifest) stay plain JSON. The manifest marks a packed item with `features.packed`; the readers in
`site/js/core/data.js` and `site/js/ui/offline.js` ask for `.json.gz` only for such items, and otherwise for `.json`, so a
plain build (the default, for development) works as before. `getPacked()` also accepts plain JSON, so a server that
unpacks the files itself is fine. The `?v=hash` cache-busting is unchanged: hashes are taken over the uncompressed JSON,
so a plain and a packed build of the same content give the same URLs' hashes. `site/sw.js` and `scripts/serve.py` need no change
(they cache and serve whatever bytes the URL returns).

Packing is not switched on in the deploy: add `--pack` to the two `build.py` lines in `.github/workflows/deploy.yml`
(and the one in `scripts/pages_assemble.py`) when the owner decides. The staging tag's `build.py` must have `--pack`
by then, or the option is rejected.

## Proof that nothing changes

- `python3 scripts/tests/pack_equal.py PLAIN_DATA PACKED_DATA`: one file at a time, every packed shard (8148 in this
  build) decompresses to bytes identical to the plain file and to equal parsed JSON; the other 5344 files are identical;
  the file sets match. The two builds were run with different `PYTHONHASHSEED`s. (This found that the commentary search
  index was written in a different key order on each build; `scripts/searchindex.py` now sorts, which changes only key
  order, so builds are reproducible.)
- `node scripts/tests/pack_readers.mjs PLAIN_DATA PACKED_DATA`: the real `data.js` readers (`getBook`, `getExtra`,
  `getCommentary`) return identical data from both builds for every book of every text and every commentary chapter (7890 reads).
- `node scripts/tests/pack_decompress.mjs PACKED_DATA PLAIN_DATA`: DecompressionStream output equals the plain text for
  4174 shards (the ten largest and all text books).
- `scripts/checks.py` verifies packed shards inside the build against `content/` (text, commentary chapters, concordance).

## Cost of reading

Largest packed shard (Treasury of David, Psalm 119): 515 KB gz, 1453 KB plain; unpacking about 60 ms in Node 22
(first call, includes warm-up), parsing about 2 ms. Browser timings are unverified. Over the wire, GitHub Pages
already compresses plain JSON for transfer (not verified here), so packing mainly saves stored size, not download size.

## Not verified

Behaviour in a real browser and on GitHub Pages (content type served for `.json.gz`, which `getPacked` does not depend
on, since it checks the gzip header); the concordance reader and the offline download of a packed text were changed by the
same pattern but are not covered by the reader test (the concordance files are checked by `checks.py`).
