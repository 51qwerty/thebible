# The Bible

A 100% static Bible study site: no server, no database. Plain HTML, CSS and JavaScript read small JSON files that a Python script generates from `source/`.

## What it does
- Read any chapter in several public-domain English translations, or two side by side.
- Select a word for its Webster's 1828 entry, or look up any Strong's number (H1-H8674, G1-G5624).
- Highlight verses and keep chapter notes in your browser, with export/import.
- Works offline after the first visit (service worker).

## How it loads data
`data/manifest.json` is fetched first. It lists translations, books and chapter counts. Then the page fetches only what you open:

| Need | File |
|---|---|
| A chapter | `data/bibles/<lang>/<version>/<Book>.json` (chapters are arrays of verse text) |
| Strong's entry | `data/strongs/<H or G>/<shard>.json` (100 entries per file) |
| Webster's entry | `data/webster/<first two letters>.json` |

Side-by-side view merges the two books by verse number in the browser. Files carry a `?v=<hash>` so browsers cache them until they change.

## Run locally
```bash
bash scripts/migrate_from_old_repo.sh      # one time: copy source data from the old Flask repo
python3 scripts/build_data.py              # generates site/data/
python3 -m http.server -d site 8000        # open http://localhost:8000
```

## Publish (GitHub Pages)
Repo Settings > Pages > Source: **GitHub Actions**. Every push to `main` rebuilds the data and deploys `site/`.

## Layout
```
config/versions.json   which translations ship (check licenses first)
source/                inputs copied from the old repo (Bible JSON, Strong's, Webster's)
scripts/               build_data.py, migrate_from_old_repo.sh
site/                  index.html, css/, js/, sw.js; site/data/ is generated
tools/legacy/          old import/parse scripts, kept for reference
docs/reference/        old README and OSIS JSON template
```

## Licensing
Everything in `site/` is public. Only the translations listed in `config/versions.json` are published; add others only after confirming their license permits it.

## Next
1. Word-level Strong's tagging (an annotation layer per book, merged with the text by verse and word position).
2. Commentary and cross-references, sharded per book/chapter and matched by verse range.
3. Search (Pagefind or MiniSearch over a prebuilt index).
