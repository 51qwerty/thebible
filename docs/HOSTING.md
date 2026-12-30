# Hosting: Cloudflare Workers static files

Two Workers with no script, `thebible` (prod) and `thebible-stage`, each serving one build of `site/`. Requests to static files are free and unmetered, so traffic cannot create a bill. Design and later phases: [HOSTING_DESIGN.md](HOSTING_DESIGN.md).

| Piece | What it does |
|---|---|
| Git tag `stage` / `prod` | moving it publishes that commit (`scripts/release.sh stage`, `scripts/release.sh prod`) |
| `.github/workflows/deploy.yml` | builds that commit (`build.py --strict --pack`), checks the limits (`asset_report.py`), deploys with wrangler, then `smoke_test.py` |
| `wrangler.jsonc` | the two Workers; `site/.assetsignore` lists what is not uploaded |

Addresses: `https://thebible-stage.<subdomain>.workers.dev` and `https://thebible.<subdomain>.workers.dev`.

## Limits (Workers Free)
20,000 files per Worker and 25 MiB per file; no limit on total size. A build is about 13,700 files. The deploy fails over either limit and prints the headroom in the job summary.

**Keep it unbillable:** stay on the free plan; add no Worker script, `run_worker_first`, Workers Caching or R2.

## One-time setup
1. A Cloudflare account and a `workers.dev` subdomain.
2. An account API token with "Edit Cloudflare Workers", limited to this account, with an expiry.
3. GitHub > Settings > Environments `stage` and `prod`: secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`; limit each environment to the tag of the same name; require a reviewer on `prod`.
4. Settings > Rules > Rulesets: a tag ruleset for `stage` and `prod`.
5. No connection between Cloudflare and GitHub is needed. With a custom domain, set the variable `SITE_URL` in the environment.

## Release and roll back
Before publishing to production, test stage with one command ([tests/browser/README.md](../tests/browser/README.md)): `scripts/test_site.sh stage`.

```bash
scripts/release.sh stage                 # pushes this branch, moves "stage" to HEAD
scripts/release.sh prod                  # moves "prod" to HEAD (must be on main)
scripts/release.sh prod --ref <commit>   # roll back to an earlier commit that has this workflow
```

## The earlier setups
The GitHub Pages copy (branch `gh-pages`) and the `prod/` and `stage/` data in the Filebase bucket are no longer updated. After the Cloudflare sites are checked: unpublish Pages (Settings > Pages), delete the `gh-pages` branch, and empty those two folders (they count against Filebase's 5 GB). `python3 scripts/stage.py prune prod stage` lists them and `--delete` empties them ([HOSTING_DESIGN.md](HOSTING_DESIGN.md#making-room-on-the-bucket)). Keep `raw/`, the staged source files. Readers' notes are stored per web address: ask them to use Export notes on the old address first.
