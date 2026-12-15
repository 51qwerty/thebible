# Hosting: Filebase bucket, `prod/` and `stage/`

## How it fits

| Piece | What it does |
|---|---|
| Bucket `thebible` (Filebase free plan, S3, public read) | holds two copies of the site: `prod/` and `stage/` |
| Git tag `prod` / `stage` | moving it publishes that commit to `prod/` / `stage/` (`scripts/release.sh prod`, `scripts/release.sh stage`) |
| `.github/workflows/deploy.yml` | on a tag push (or Run workflow): build only that commit with `build.py --strict --pack`, run `scripts/s3_sync.py`, then `scripts/smoke_test.py` |
| `scripts/s3_sync.py` | uploads only new or changed files (MD5 against ETag), entry files last, deletes stale files inside its own prefix only, counts every operation |

`prod` must be on `main` (checked by `release.sh` and the workflow). `stage` can be any commit and is public.
Build size guard: 2000 MB per copy (`--site-limit-mb`), so two copies fit in 5 GB. A packed copy is about 230 MB.

## One-time setup

1. The bucket exists (`thebible`, public read, CORS preset "Public Read-Only" applied).
2. Filebase console > Access Keys: create a key. Keys are account-wide; see Security.
3. GitHub > Settings > Environments: create `stage` and `prod`. On `prod`, require a reviewer. In each, add secrets `FILEBASE_ACCESS_KEY` and `FILEBASE_SECRET_KEY` and restrict *Deployment branches and tags* to the tag of the same name.
4. Settings > Secrets and variables > Actions > Variables (repository level):
   - `FILEBASE_ENDPOINT`: the S3 endpoint URL. The docs mention both `https://s3.filebase.com` and `https://s3.filebase.io`: confirm which from the account's console.
   - `FILEBASE_BUCKET`: `thebible`
   - `FILEBASE_PUBLIC_URL`: the address where the bucket's objects are public, up to but not including `prod/` (take it from the console; see unverified items).
5. Settings > Rules > Rulesets > New tag ruleset: target `stage` and `prod`, restrict creation, update and deletion; only maintainers on the bypass list. (A tag push runs the workflow file of the tagged commit, so whoever can move the tag can deploy.)
6. First run: Actions > Deploy site > Run workflow > `stage` with *dry run* ticked. It lists the bucket and prints the plan and the Class A count without writing. Then run it for real.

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
E=https://<endpoint from the console>
aws s3 ls s3://thebible/prod/ --endpoint-url $E | head
aws s3 cp site/index.html s3://thebible/stage/index.html --endpoint-url $E --content-type 'text/html; charset=utf-8' --cache-control no-cache
aws s3 rm s3://thebible/stage/ --recursive --endpoint-url $E        # empties stage/ only
curl -sI "<FILEBASE_PUBLIC_URL>/prod/js/main.js"                    # Content-Type, Cache-Control
python3 scripts/s3_sync.py --dir site --prefix stage/ --dry-run     # needs FILEBASE_* variables and keys in the environment
```

Every `aws s3 ls`, `cp` and `rm` counts as operations too.

## Monthly quota (Filebase free plan, as stated by the owner)

| Item | Free plan | Used by |
|---|---|---|
| Storage | 5 GB | two copies, about 0.5 GB packed |
| Class A (PUT, COPY, POST, LIST) | 100,000 / month | uploads and listings: a full copy is about 13,700 files, a normal release a few hundred |
| Class B (GET, HEAD) | 1,000,000 / month | every file a reader loads, even from cache; the smoke test uses about 15 per run |
| S3 egress | free | |

Watch usage in the Filebase console. Each deploy prints exact counts in the job summary (and `--log`). Deletes are counted apart: the plan lists only PUT, COPY, POST and LIST as Class A.

## Security

- The access key is account-wide (no per-bucket or read-only keys): whoever has it controls the whole Filebase account. Keep the account for this one bucket, enable 2FA, keep the key only in GitHub environment secrets, never in the repo, an issue or a chat. Rotate it from time to time.
- `stage/` is public. Do not publish anything there you would not publish in `prod/`; stage and prod share one origin, so stage code can read readers' notes.
- If a key leaks: delete it in the Filebase console at once, create a new one, update the two secrets, then check the bucket contents and the account for changes (re-run the deploy for `prod` to restore known files).

## Unverified (check in the first real run)

- Whether `index.html` is served at the bucket root or only at a directory path such as `.../prod/index.html`, and what `.../prod/` returns (the smoke test prints both under FACT).
- Whether a custom domain with HTTPS is available on the free plan.
- Whether `Content-Encoding` is honoured (not needed: `.json.gz` is stored as `application/gzip` and the page reads the gzip header).
- Which endpoint is right (`s3.filebase.com` or `s3.filebase.io`), and the public base URL of objects.
- That single `PUT`s return the MD5 as ETag; if not, files are simply re-uploaded each release and the job log says so.
- Whether DELETE and retried requests count as Class A; whether `Cache-Control` and `Content-Type` set on upload are served as given (smoke test prints headers).
- Whether the per-deploy counts match the console's meter.
