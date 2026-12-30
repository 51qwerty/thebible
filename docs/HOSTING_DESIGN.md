# Design: raw files staged in Filebase, site served by Cloudflare

Decided by the owner on 2026-12-16. The work list is in [TODO.md](TODO.md) under "Hosting phases".

## Goal
The site is to be a source of truth for many Bible versions, dictionaries, commentaries, archaeological studies and texts, maps and sermons. It will grow to several GB. Running it must cost nothing and must not be able to create a bill.

## Flow
    private bucket (raw files)  ->  GitHub Actions (fetch, verify, build)  ->  Cloudflare (public site)

| Part | Role | Status |
|---|---|---|
| Git | code, config, `config/stage.lock.json` (what each raw file must be) | exists; the lock file is new |
| Filebase free, private bucket `thebible` | the raw files needed to build, as archives | bucket and key exist |
| GitHub Actions | fetches, verifies, builds, publishes | exists for the interim setup |
| Cloudflare Workers Free, static assets only | serves stage and prod | stage deployed on 2026-12-16; prod pending |

The interim setup (app on GitHub Pages, data in Filebase) is replaced by the Cloudflare workflow ([HOSTING.md](HOSTING.md)). Its data was never readable by visitors, because Filebase free has no public reads.

## Rules
1. Accuracy first: raw files are never trimmed, converted or re-encoded by staging. What is fetched is byte for byte what was packed.
2. Archives are never overwritten: the object name contains the archive's SHA-256.
3. A checksum mismatch, a missing object or an unsafe path stops the build.
4. Cloudflare: no Worker script, no `run_worker_first`, no Workers Caching, no R2.
5. Keys live only in GitHub secrets or in the shell of whoever runs the tool. Never in the repo, a log or a chat.
6. No file leaves git, and history is not rewritten, without the owner's approval.

## Staging format (Phase A)
- **Item:** one folder with its own history of changes: each `content/<type>/<id>/`, and each folder directly under `sources/`. Loose files directly under those parents form one item per parent, so nothing is left out.
- **Pack:** items grouped up to 64 MB of raw files (a larger item gets a pack to itself), because Filebase's free plan allows only 500 files. A pack is one deterministic `tar.gz` (sorted names, zero times and owners, fixed modes, gzip header time 0), so the same files give the same hash.
- **Object key:** `raw/packs/<archive sha256>.tar.gz`. The prefix `raw/` is separate from the interim `prod/` and `stage/`.
- **Lock file** `config/stage.lock.json`, version 2: `packs` (`archive_sha256`, `bytes`) and `items`, one per item: `path`, `pack`, `files`, `size`, `tree_sha256` (hash over each file's name and content hash). Licence and source URL stay in the existing metadata, not copied here.
- **Stable grouping:** an item stays in its pack, so a change uploads only that pack again. New items go into a pack that changes anyway or is still small, otherwise into new packs.
- **Tool** `scripts/stage.py`: `lock` (write the lock file), `check` (do local files match it?), `push` (upload what the bucket lacks; refuses to pass 500 files or 5 GB; `--over-file-limit` tries past the file count only), `verify` (download every locked pack and check its SHA-256), `pull` (download, verify, unpack; `--into` another folder), `usage` (what the bucket holds), `prune` (below), `--dry-run`. Endpoint, bucket and keys come from the `FILEBASE_*` variables.
- **Left out:** only what `.gitignore` already ignores (`.DS_Store`, `__pycache__`, `*.pyc`). A symbolic link in an item is an error.
- **Stable lock:** `check` compares file contents (`tree_sha256`), and `lock` keeps the hash of an unchanged pack. Compressed bytes, and so `archive_sha256`, can differ between zlib versions; if `push` cannot reproduce a locked archive it stops and asks for `lock --repack`.
- **Unpacking:** refuses absolute paths, `..`, links and anything outside the pack's items. It does not overwrite local files that differ unless `--force`. All needed packs are verified before the first file is put in place. Local files the lock does not know are kept, and reported as a failure.
- **Proof on the real data** (repeatable, no network; about 3 GB of disk): `flock /tmp/thebible-build.lock python3 scripts/stage_prove.py`. Tests: `python3 -m unittest tests.test_stage`.

## Owner's steps (Phase A)
1. Merge this work into `main`: a manual workflow is offered only when its file is on the default branch.
2. In the Filebase console, check that `thebible` is private.
3. First upload, from a clean checkout on your machine (about 2.4 GB in about 50 objects). Set the four `FILEBASE_*` variables in that shell only (`FILEBASE_ENDPOINT` is `https://s3.filebase.io`):

       python3 -m pip install 'boto3~=1.35'
       python3 scripts/stage.py check
       python3 scripts/stage.py push --dry-run
       python3 scripts/stage.py push

   If `push` says the archive differs from the locked one, run `stage.py lock --repack`, commit the lock file and push again. On Windows, turn off `core.autocrlf` before checking out, or `check` will report changed files.
4. GitHub > Settings > Environments > `stage` > *Deployment branches and tags*: add the branch `main`. It now allows only the tag `stage` ([HOSTING.md](HOSTING.md), setup step 3), so a run from `main` is refused. After this, any workflow on `main` that names `stage` can use the keys, so protect `main`.
5. Actions > *Check the staged raw files* > Run workflow, on `main`. It downloads the whole set each time (about 2.4 GB), so mind the plan's download allowance.

After changing anything under `content/` or `sources/`: `stage.py lock`, commit the lock file, `stage.py push`.

## Making room on the bucket
Each changed pack is uploaded under a new name and the old one stays, so the bucket fills over time.

    python3 scripts/stage.py usage                       # files and size by top folder
    python3 scripts/stage.py prune prod stage            # list what would be deleted
    python3 scripts/stage.py prune prod stage --delete   # delete it; this cannot be undone
    python3 scripts/stage.py prune raw                   # list packs the lock file no longer names
    python3 scripts/stage.py prune raw --delete

Run `verify` before `prune raw`. When the new packs do not fit beside the old per-item archives, `prune raw --keep sources/wiktionary --delete` first removes the old archives of files that are also in git and keeps the one that is not.

`prune raw` keeps what the checked-out lock file names and runs only where the local files match it. It deletes packs that only an older commit or another branch names, so run it from the newest lock. `prod/` and `stage/` are the interim site copies, which nothing reads ([HOSTING.md](HOSTING.md)).

## Publishing (Phase B)
- Two Workers, one for stage and one for prod, each with its own 20,000-file budget. Stage is then at its root, so stage detection must use `build-info.json` or the host name, not a `/staging/` path (`env.js`, `main.js`, `sw.js`).
- `thebible-cloudflare.patch` (repo root) is the starting point. It was made for another branch and does not apply here as it is. Pin `cloudflare/wrangler-action` to a commit.
- `dataBase` stays empty: app and data are served together.
- CI report: files, total size, average size, headroom; fail over 20,000 files or any file over 25 MiB. Today one copy is about 13,700 files.

## Growth (Phase C)
- The manifest names a base address per content item, so content can be spread over more Workers. The account's cap on Workers is not checked yet.
- Done: the deploy builds with `--pack --bundle`. `scripts/bundle.py` joins each item's small files into bundles of about 600 KB (plain JSON) or 256 KB (gzipped) and writes a `_bundles.json` index; `site/js/core/bundles.js` answers the app's requests from them. This takes the site from about 16,100 files to about 1,450. Reading one small file downloads its whole bundle, which is then cached. A local build without `--bundle` is unchanged.
- Builds are incremental: an item is rebuilt only when its raw files or its converter change.
- Large images and map tiles may need their own home.

## What is needed
**From the owner**
- Run `stage.py push` once with the Filebase keys, or approve a workflow that does it.
- A Cloudflare account, then an API token ("Edit Cloudflare Workers") and the account ID as GitHub secrets (Phase B).
- Later: approval before large files are removed from git.

**Size today:** `sources/` 672 MB, `content/` 579 MB, no file over 50 MB; well inside Filebase's 5 GB. The interim `prod/` and `stage/` objects also count against the 5 GB.

**Not yet verified:** that the free plan accepts `.tar.gz` uploads of this size (it refused HTML); Cloudflare's compression of JSON in transit; the cap on Workers per account.
