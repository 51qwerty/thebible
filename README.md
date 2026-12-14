# The Bible

A static Bible study workspace: no server and no database. It runs from plain HTML, CSS and JavaScript reading small JSON files.

- **Library** of content grouped by type: Bible Versions, Word Study, Original Languages, Translations, Geography, Original Manuscripts, Cross References, Commentary, My Study.
- **Open anything as its own pane**, each with its own search and navigation. Panes can be dragged anywhere, resized from a corner, and either follow a shared passage or browse alone. Sizes and positions are remembered.
- **Drag a version onto a Bible pane** to stack it line by line, or switch to side by side. Choose **Word by word** for an interlinear of the Hebrew or Greek with glosses and Strong's numbers.
- **Click any word** for its original Hebrew or Greek word, Strong's number, meaning, KJV usage, the Webster's 1828 entry, and every other verse that uses it.
- **Red letters, cross-reference markers, verse highlights and notes**, with Markdown export for sermon prep.
- **Admin-friendly:** add content by dropping a folder in `content/` or running one command. See [docs/ADMIN.md](docs/ADMIN.md).

The reasoning behind the design, including how it was evaluated from the points of view of a biblical scholar, a pastor and a layperson, is in [docs/DESIGN.md](docs/DESIGN.md).

## Run locally

```bash
bash scripts/cleanup_v1.sh                 # once: remove files from the first scaffold
bash scripts/migrate_from_old_repo.sh      # once: copy content from the old Flask repo
python3 scripts/build.py                   # validates content/ and writes site/data/
python3 scripts/serve.py        # open http://localhost:8000
```

## Publish

Settings > Pages > Source: **GitHub Actions**. Under Settings > Environments > github-pages, allow the tags `stage` and `prod` to deploy.

Moving the `prod` tag publishes the site; moving the `stage` tag publishes a staging copy under `/staging/`:

```bash
git tag -f prod  <commit> && git push -f origin prod
git tag -f stage <commit> && git push -f origin stage
```

## Layout

```
content/      what you edit: one folder per item (meta.json + data)
scripts/      build.py, admin.py, convert.py, migrate/cleanup scripts
site/         index.html, admin.html, css/, js/ (core, ui, viewers), sw.js; site/data/ is generated
docs/         DESIGN.md, ADMIN.md, reference/ (material from the old project)
```

## Licensing

Everything in `site/data/` is public. Confirm that each text's license permits republishing before you add it.
