# The Bible

A static Bible study site. It needs no server and no database: plain HTML, CSS, and JavaScript read JSON files that a build script generates.

## Features

- Read more than 50 Bible texts, including Hebrew and Greek originals.
- Open versions, commentaries, dictionaries, sermons, and maps in separate panes. Panes can follow the same passage.
- Compare versions line by line, side by side, or word by word.
- Select a word to see the original term, its meaning, and other verses that use it. Accuracy depends on the source tagging; see [Sources](docs/SOURCES.md).
- Highlight verses, take notes, and export them.
- Follow cross-references, places, and journeys from a passage.
- Read offline after your first visit. To keep a whole version, choose **Make available offline**.

## Run the site locally

You need Python 3.12 or later.

1. Build the data:

   ```bash
   python3 scripts/build.py --strict
   ```

2. Start the server:

   ```bash
   python3 scripts/serve.py
   ```

3. Open <http://localhost:8000>.

## Test

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
for t in tests/*.test.mjs; do node "$t"; done
```

## Publish

Moving a Git tag deploys that commit to a Cloudflare Worker.

```bash
scripts/release.sh stage   # deploys to thebible-stage
scripts/release.sh prod    # deploys to thebible; the commit must be on main
```

Pushing a branch doesn't publish anything. For setup and rollback, see [Hosting](docs/HOSTING.md).

## Repository layout

| Path | Contents |
|---|---|
| `content/` | The content you edit: one folder per item |
| `sources/` | Upstream files as downloaded |
| `config/` | Source registry, verification data, and the staging lock file |
| `scripts/` | Build, import, staging, and release tools |
| `site/` | The app. `site/data/` is generated |
| `docs/` | Documentation |

## Documentation

| To | Read |
|---|---|
| Add or edit content | [Admin guide](docs/ADMIN.md) |
| Update the translators' and study notes | [Notes](docs/NOTES.md) |
| Check licenses and credits | [Sources](docs/SOURCES.md), [NOTICE](NOTICE.md) |
| Find or add a book about the Bible | [Books](docs/BOOKS.md) |
| Publish the site | [Hosting](docs/HOSTING.md) |
| See what's planned | [To-do list](docs/TODO.md), [Content plan](docs/CONTENT_PLAN.md) |
| Understand the design | [Design](docs/DESIGN.md), [Hosting design](docs/HOSTING_DESIGN.md) |

## Licensing

Everything you publish is public and downloadable. Before you add a text, confirm that its license permits republishing. Some texts are share-alike. See [Sources](docs/SOURCES.md).
