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
| Cloudflare Workers Free, static assets only | serves stage and prod | waits for the owner's account |

The interim setup ([HOSTING.md](HOSTING.md): app on GitHub Pages, data in Filebase) stays until Cloudflare is checked. Its data is not readable by visitors, because Filebase free has no public reads.

## Rules
1. Accuracy first: raw files are never trimmed, converted or re-encoded by staging. What is fetched is byte for byte what was packed.
2. Archives are never overwritten: the object name contains the archive's SHA-256.
3. A checksum mismatch, a missing object or an unsafe path stops the build.
4. Cloudflare: no Worker script, no `run_worker_first`, no Workers Caching, no R2.
5. Keys live only in GitHub secrets or in the shell of whoever runs the tool. Never in the repo, a log or a chat.
6. No file leaves git, and history is not rewritten, without the owner's approval.

## Staging format (Phase A)
- **Item:** one folder with its own history of changes: each `content/<type>/<id>/`, and each folder directly under `sources/`. Loose files directly under those parents form one item per parent, so nothing is left out.
- **Archive:** `tar.gz` of the item, deterministic (sorted names, zero times and owners, fixed modes, gzip header time 0), so the same files give the same hash.
- **Object key:** `raw/<item path>/<archive sha256>.tar.gz`. The prefix `raw/` is separate from the interim `prod/` and `stage/`.
- **Lock file** `config/stage.lock.json`, sorted, one entry per item: `path`, `archive_sha256`, `bytes`, `files`, `tree_sha256` (hash over each file's name and content hash). Licence and source URL stay in the existing metadata, not copied here.
- **Tool** `scripts/stage.py`: `lock` (write the lock file), `check` (do local files match it?), `push` (upload what the bucket lacks), `pull` (download, verify, unpack; `--into` another folder), `--dry-run`. Endpoint, bucket and keys come from the `FILEBASE_*` variables. It never deletes objects.
- **Unpacking:** refuses absolute paths, `..`, links and anything outside the item's folder. It does not overwrite local files that differ unless `--force`.

## Publishing (Phase B)
- Two Workers, one for stage and one for prod, each with its own 20,000-file budget. Stage is then at its root, so stage detection must use `build-info.json` or the host name, not a `/staging/` path (`env.js`, `main.js`, `sw.js`).
- `thebible-cloudflare.patch` (repo root) is the starting point. It was made for another branch and does not apply here as it is. Pin `cloudflare/wrangler-action` to a commit.
- `dataBase` stays empty: app and data are served together.
- CI report: files, total size, average size, headroom; fail over 20,000 files or any file over 25 MiB. Today one copy is about 13,700 files.

## Growth (Phase C)
- The manifest names a base address per content item, so content can be spread over more Workers. The account's cap on Workers is not checked yet.
- Loaders ask for a logical key, and small files are bundled to about 1 MB where that does not make a reader download much more than asked for.
- Builds are incremental: an item is rebuilt only when its raw files or its converter change.
- Large images and map tiles may need their own home.

## What is needed
**From the owner**
- Run `stage.py push` once with the Filebase keys, or approve a workflow that does it.
- A Cloudflare account, then an API token ("Edit Cloudflare Workers") and the account ID as GitHub secrets (Phase B).
- Later: approval before large files are removed from git.

**Size today:** `sources/` 672 MB, `content/` 579 MB, no file over 50 MB; well inside Filebase's 5 GB. The interim `prod/` and `stage/` objects also count against the 5 GB.

**Not yet verified:** that the free plan accepts `.tar.gz` uploads of this size (it refused HTML); Cloudflare's compression of JSON in transit; the cap on Workers per account.
