# Stage and production on GitHub Pages

One GitHub Pages site holds two copies of TheBible, so you can open both side by side:

| Environment | Address | Published by |
|---|---|---|
| **Production** | `https://51qwerty.github.io/thebible/` | moving the `prod` tag to a commit on `main` |
| **Stage** | `https://51qwerty.github.io/thebible/staging/` | moving the `stage` tag to any commit |

Merging to `main` does not publish anything by itself. A tag is the button.

The stage copy shows a red STAGE badge and a `[STAGE]` title prefix, and keeps its own saved workspace, notes, highlights and offline cache.

## One-time setup

1. **Settings > Pages > Build and deployment > Source: GitHub Actions.**
2. **Allow the tags to deploy.** Settings > Environments > `github-pages` > *Deployment branches and tags*: add two rules with **Ref type: Tag**, named `stage` and `prod`.
3. **Limit who can move the tags.** Settings > Rules > Rulesets > *New tag ruleset*: target `stage` and `prod`, restrict creations, updates and deletions, and add only yourself to the bypass list. A tag push runs the workflow file of the tagged commit, so the checks inside the workflow do not stop someone who can move a tag.

## Daily use

```bash
scripts/release.sh stage          # pushes this branch and moves "stage" to HEAD
scripts/release.sh prod           # moves "prod" to HEAD, which must be on main
scripts/release.sh stage --dry-run
```

The script wraps these commands:

```bash
git tag -f stage <commit>
git push -f origin refs/tags/stage
```

## Test a branch on stage before merging

```bash
git switch my-branch
git add -A && git commit -m "..."
scripts/release.sh stage      # pushes the branch and moves only "stage"
```

Then open `/staging/` (with the trailing slash) and look for the red STAGE badge. A reload shows the new version. Production stays on whatever commit `prod` points to.

- Merge into `main` and run `scripts/release.sh prod` only after stage looks right.
- If `/` and `/staging/` look the same, both tags point at the same commit. Check with `git ls-remote --tags origin`.
- Do not use `git push --tags`: it also sends your local `prod` tag.

## What happens on a tag

`.github/workflows/deploy.yml` rebuilds **both** copies on every run, because Pages replaces the whole site on each deploy: the `prod` tag at `/`, and the `stage` tag (if there is one) at `/staging/`. Each is built with that commit's own `scripts/build.py --strict`, in a separate job, and a last job puts the two together. A run stops if there is no `prod` tag or if `prod` is not on `main`.

The workflow downloads nothing from the text publishers. It builds from the converted `*.generated.json` files committed in the repository, so after changing `config/sources.json`, run `python3 scripts/sources.py sync` and commit `sources/` and `content/`.

To re-run a deploy: Actions > **Deploy site** > **Run workflow**. To roll back, move the tag to an older commit with `--ref`.

## Staging is not isolated in the browser

`/` and `/staging/` are one web address, so code on `stage` can read and change readers' notes and the live site's offline copy. Treat a `stage` release with the same care as a `prod` one. The full fix is to publish staging from a different address (another account or organisation, or its own domain).

## Size

A published Pages site may be no larger than 1 GB. Each copy is about 310 MB, so both are about 625 MB. Nothing checks this automatically. To shrink it, set `"enabled": false` for texts you will not use in `config/sources.json` and remove their folders under `content/`.

## Troubleshooting

| What you see | Cause and fix |
|---|---|
| Deploy job: *Tag ... is not allowed to deploy to github-pages* | Setup step 2. |
| Nothing runs after pushing a tag | The tag must be named exactly `stage` or `prod`. |
| *The 'prod' tag is not on main* | Merge the commit into `main`, or move the tag to one that is on it. |
| *No 'prod' tag* | Publish production once: `scripts/release.sh prod`. |
| Old page after a deploy | The new copy did not download completely. Reload while online. |
