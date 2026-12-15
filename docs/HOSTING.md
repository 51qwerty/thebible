# Hosting: the app on GitHub Pages, the data in a Filebase bucket

The Filebase free plan refuses HTML uploads (`AccountProblem: HTML uploads are not available on free plans`), so the site is split:

- **GitHub Pages** serves the app: `index.html`, `admin.html`, scripts, styles, icons, `sw.js`, `data/manifest.json`, `data/shell.json` (about 0.6 MB). Production is at `https://<owner>.github.io/<repo>/`, stage at `.../stage/`.
- **The bucket `thebible`** holds the hash-named data files (about 13,700 files, 250 MB packed), under `prod/data/...` and `stage/data/...`.
- `data/manifest.json` names the bucket address (`dataBase`), so the page loads its data from there. The manifest and the Pages copy always come from the same build, so a page never sees data from another build.

## How it fits

| Piece | What it does |
|---|---|
| Bucket `thebible` (Filebase free plan, S3, public read, CORS) | the data files of `prod/` and `stage/` |
| Branch `gh-pages` | the app for both: prod at the root, stage under `stage/`; rewritten as one commit on each publish |
| Git tag `prod` / `stage` | moving it publishes that commit (`scripts/release.sh prod`, `scripts/release.sh stage`) |
| `.github/workflows/deploy.yml` | on a tag push (or Run workflow): build that commit (`build.py --strict --pack --data-base <bucket>/<env>/`), upload the data with `s3_sync.py --data-only`, publish the app with `pages_publish.py`, then `smoke_test.py` on the published page |
| `scripts/s3_sync.py` | uploads only new or changed files (MD5 against ETag), deletes stale files inside its own prefix only, counts every operation |
| `scripts/pages_publish.py` | copies the app into `gh-pages` (only its own environment), adds the bucket's address to the pages' Content-Security-Policy (`connect-src`) |

`prod` must be on `main` (checked by `release.sh` and the workflow). `stage` can be any commit and is public.
Build size guard: 2000 MB per copy (`--site-limit-mb`), so two bucket copies fit in 5 GB. A packed copy is about 250 MB.
Order in a run: data to the bucket first, then the app to Pages, so a page never points at data that is not there yet. Data files are named by hash, so an old page keeps working on its old data until it updates.

## One-time setup

1. The bucket exists (`thebible`, public read, CORS preset "Public Read-Only" applied).
2. Filebase console > Access Keys: create a key. Keys are account-wide; see Security.
3. GitHub > Settings > Environments: create `stage` and `prod`. On `prod`, require a reviewer. In each, add secrets `FILEBASE_ACCESS_KEY` and `FILEBASE_SECRET_KEY` and restrict *Deployment branches and tags* to the tag of the same name.
4. Settings > Secrets and variables > Actions > Variables (repository level):
   - `FILEBASE_ENDPOINT`: the S3 endpoint URL. The docs mention both `https://s3.filebase.com` and `https://s3.filebase.io`: confirm which from the account's console.
   - `FILEBASE_BUCKET`: `thebible`
   - `FILEBASE_PUBLIC_URL`: the address where the bucket's objects are public, up to but not including `prod/` (the build fails without it). It must serve `<it>/stage/data/manifest.json`-style paths publicly **with** an `Access-Control-Allow-Origin` header. A plain `https://s3.filebase.io/thebible/...` address answered 403 to an anonymous request on 2026-12-15 (the CORS header was there): the bucket was not yet public at that address, or the public address is another one.
   - `PAGES_URL` (optional): the Pages address if it is not `https://<owner>.github.io/<repo>/` (a custom domain).
5. Settings > Pages > Build and deployment > Source: **Deploy from a branch**, branch `gh-pages`, folder `/ (root)`. (The first publish creates the branch; set this after it exists.) The `github-pages` environment is then used by GitHub itself and needs no change.
6. Settings > Rules > Rulesets > New tag ruleset: target `stage` and `prod`, restrict creation, update and deletion; only maintainers on the bypass list. (A tag push runs the workflow file of the tagged commit, so whoever can move the tag can deploy.)
7. First run: push the branch and move the `stage` tag (`scripts/release.sh stage`). A manual "Run workflow" needs the workflow file on the default branch and your environment rule allows only the tag, so the first real run is the tag. It writes only under `stage/` (about 13,700 Class A operations of 100,000 a month). Later, Actions > Deploy site > Run workflow > *dry run* lists the bucket and prints the plan without writing.

## Release and roll back

```bash
scripts/release.sh stage                 # pushes this branch, moves "stage" to HEAD
scripts/release.sh prod                  # moves "prod" to HEAD (must be on main)
scripts/release.sh prod --ref <commit>   # roll back: move the tag to an earlier commit
```

A rollback re-uploads only the files that differ, and removes files the earlier commit did not have. The earlier commit must contain this workflow and `scripts/s3_sync.py` (a commit from the GitHub Pages era would run the old pipeline).
Re-run a deploy: Actions > Deploy site > Run workflow. Unchanged files are skipped, so a re-run after a failure finishes the job cheaply. `s3_sync.py` refuses a plan over 20,000 Class A operations (`--force` overrides) or one that deletes over half the remote files.

## By hand

```bash
export AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=...   # type them in your shell only; never in a file or in git
E=https://s3.filebase.io      # the endpoint that worked for this account (.io on 2026-12-15)
aws s3 ls s3://thebible/prod/ --endpoint-url $E | head
aws s3 rm s3://thebible/stage/ --recursive --endpoint-url $E        # empties stage/ only
python3 scripts/filebase_diagnose.py stage/                         # read-only: key, endpoint, bucket, public reads
python3 scripts/s3_sync.py --dir site --data-only --prefix stage/ --dry-run   # after a build with --data-base
```

Every `aws s3 ls`, `cp` and `rm` counts as operations too.

## Monthly quota (Filebase free plan, as stated by the owner)

| Item | Free plan | Used by |
|---|---|---|
| Storage | 5 GB | two data copies, about 0.5 GB packed |
| Class A (PUT, COPY, POST, LIST) | 100,000 / month | uploads and listings: a full copy is about 13,700 files, a normal release a few hundred |
| Class B (GET, HEAD) | 1,000,000 / month | every file a reader loads, even from cache; the smoke test uses about 15 per run |
| S3 egress | free | |

Watch usage in the Filebase console. Each deploy prints exact counts in the job summary (and `--log`). Deletes are counted apart: the plan lists only PUT, COPY, POST and LIST as Class A.

## Security

- The access key is account-wide (no per-bucket or read-only keys): whoever has it controls the whole Filebase account. Keep the account for this one bucket, enable 2FA, keep the key only in GitHub environment secrets, never in the repo, an issue or a chat. Rotate it from time to time.
- `stage/` is public. Do not publish anything there you would not publish in `prod/`; stage and prod share one Pages origin, so stage code can read readers' notes.
- The workflow has `contents: write` so its last step can push `gh-pages`; the build step is never given the token. Protect the tags: whoever can move `stage` or `prod` can run code with the Filebase key.
- Readers' notes are stored per web address. Moving from the old Pages address or another address loses sight of them: tell readers to use Export notes first.
- If a key leaks: delete it in the Filebase console at once, create a new one, update the two secrets, then check the bucket contents and the account for changes (re-run the deploy for `prod` to restore known files).

## Unverified (check in the first real run)

- **The public address of the bucket's objects** (see `FILEBASE_PUBLIC_URL`) and whether files of the types we upload (JSON, gzip, JS-free data) are accepted on the free plan: HTML was refused; other types have not all been tried.
- Whether the Pages source can be switched to the branch without disturbing the existing `github-pages` environment.
- Whether `Content-Encoding` is honoured (not needed: `.json.gz` is stored as `application/gzip` and the page reads the gzip header).
- Which endpoint is right (`s3.filebase.com` or `s3.filebase.io`), and the public base URL of objects.
- That single `PUT`s return the MD5 as ETag; if not, files are simply re-uploaded each release and the job log says so.
- Whether DELETE and retried requests count as Class A; whether `Cache-Control` and `Content-Type` set on upload are served as given (smoke test prints headers).
- Whether the per-deploy counts match the console's meter.
