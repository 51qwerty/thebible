# Stage and production on GitHub Pages

One GitHub Pages site holds two copies of TheBible, so you can open both side by side:

| Environment | Address | Published by |
|---|---|---|
| **Production** | `https://51qwerty.github.io/thebible/` | pushing a tag named `production` or `production-...` on a commit that is on `main` |
| **Stage** | `https://51qwerty.github.io/thebible/stage/` | pushing a tag named `stage` or `stage-...` on **any** commit or branch |

Merging to `main` does not publish anything by itself. A tag is the button.

The stage copy is marked so you cannot mistake it: a `[STAGE]` title prefix, a red STAGE badge showing the tag and commit it was built from, `noindex` for search engines, and its own saved workspace (pane layout, notes and highlights are kept separately, so a stage experiment never touches your production workspace). Settings shows the tag and commit of the site you are on, with a link to the other one.

## One-time setup

1. **Settings > Pages > Build and deployment > Source: GitHub Actions.**
2. **Allow the tags to deploy.** Settings > Environments > `github-pages` > *Deployment branches and tags* > *Add deployment branch or tag rule*. Add two rules with **Ref type: Tag** and the name patterns `stage*` and `production*`, and keep the `main` branch rule. Without this the deploy job fails with *Tag "stage-..." is not allowed to deploy to github-pages due to environment protection rules.* This is the step most often missed.
3. **If you use tag rulesets** (Settings > Rules), exempt the tags `deployed-stage` and `deployed-production`. The workflow moves them after every deploy (see below).
4. Commit `.github/workflows/deploy.yml` and `.github/workflows/ci.yml` to `main`. Deploys then come from tags only; the old "deploy on every push to main" is gone.

## Daily use

```bash
# 1. work on a branch, commit
git switch -c psalm-notes
git commit -am "Rework the Psalms commentary"

# 2. see it on stage (pushes the branch, tags HEAD stage-<time>, pushes the tag)
scripts/release.sh stage
#    watch: https://github.com/51qwerty/thebible/actions     then open  .../thebible/stage/

# 3. happy? merge to main (pull request or locally), then publish
git switch main && git pull
scripts/release.sh production                #  -> .../thebible/
```

`scripts/release.sh --dry-run` shows what it would do. The script only wraps three git commands, so you can do it by hand:

```bash
git push -u origin psalm-notes
git tag -a stage-psalms-1 -m "stage" && git push origin stage-psalms-1
```

Use a new tag name each time (the script adds a timestamp). Re-pushing an existing tag name needs `git push -f` and leaves no history of what you published.

Production refuses a commit that is not on `main` ("Merge it into main first, then tag production"), and `release.sh production` checks the same before it tags.

## What happens on a tag

Pages replaces the whole site on every deploy, so a deploy cannot "just update stage". Each run therefore rebuilds **both** environments and publishes them together:

1. **Plan.** The commit you tagged is the new one for its environment. For the *other* environment the workflow reads which commit it last published from a bookmark tag (`deployed-production`, `deployed-stage`; see `python3 scripts/pages_plan.py live`).
2. **Build.** Each commit gets its own throw-away checkout, then `scripts/sources.py sync` (downloads and converts the Bible texts, cached between runs) and `scripts/build.py --strict`.
3. **Assemble.** Production at `/`, stage at `/stage/`, each with a `build-info.json` (environment, tag, commit, time). Stage gets the `noindex` tag. If production has never been published, `/` shows a small page pointing to stage.
4. **Guard.** The run fails with an explanation if the combined site exceeds 950 MB.
5. **Deploy**, and only after it succeeds, **move the bookmark tag** for the environment that was just published.

So tagging stage never changes production's content, and the other way round, even though both are rebuilt. The bookmarks also keep those commits alive if a branch is deleted or rebased.

If a deploy fails, nothing is bookmarked, so the live site and the bookmarks still agree.

Runs queue one at a time (a stage tag pushed during a production run waits). GitHub keeps only one waiting run, so if you push three tags in a row the middle one is dropped; start it again from **Actions > Deploy > Run workflow**.

## Rolling back and re-running

Actions > **Deploy** > **Run workflow**. Choose the environment and give the branch, tag or commit to publish, for example `production` and `production-20261201-0930`. Production still requires the commit to be on `main`.

Use this rather than re-pushing an old tag: a tag push runs the workflow file from the commit it points to, and an old commit may not have this workflow. Run workflow always uses the one from the branch you pick.

To make stage match production again, run the workflow for `stage` with ref `main`. There is no "delete stage": it is always some commit.

## Size

GitHub's [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits): **a published site may be no larger than 1 GB**, and **a deployment that takes longer than 10 minutes times out**. With the 49 added Bible texts each environment is about 330 MB, so both are about 660 MB: inside the limit, but the upload is large. I could not test a real Pages deployment of that size from my environment. If a deploy times out or the size guard trips:

- set `"enabled": false` for texts you will not use in `config/sources.json` (each plain text saves 4 to 5 MB, the Strong's-tagged ones 10 to 16 MB; see [SOURCES.md](SOURCES.md#size)),
- or keep stage lean: stage can be built from a branch with fewer enabled texts.

CI prints the size of every build and warns above 470 MB.

## Files

| File | Job |
|---|---|
| `.github/workflows/deploy.yml` | tag push or manual run: plan, build both, upload, deploy, bookmark |
| `.github/workflows/ci.yml` | every branch and pull request: compile Python, parse JavaScript, check NOTICE.md, sync, `build.py --strict`, size |
| `scripts/release.sh` | creates and pushes the tag |
| `scripts/pages_plan.py` | decides what the next deploy holds; reads and writes the bookmark tags |
| `scripts/pages_assemble.py` | builds each commit and assembles `/` and `/stage/` |

### Rehearse a deploy on your laptop

```bash
python3 scripts/pages_plan.py plan --env stage --tag try --sha HEAD --out /tmp/plan.json
python3 scripts/pages_assemble.py --plan /tmp/plan.json --out /tmp/site --skip-sync
python3 -m http.server 8000 -d /tmp/site          # /  and  /stage/
```

`--skip-sync` uses the texts already in `content/` instead of downloading them again. Your working tree is not touched.

## Troubleshooting

| What you see | Cause and fix |
|---|---|
| Deploy job: *Tag ... is not allowed to deploy to github-pages* | Setup step 2: add the tag rules, with Ref type **Tag**. |
| Nothing runs after pushing a tag | The name must be exactly `stage`, `production`, or start with `stage-` or `production-`. Check Actions is enabled. |
| *Refusing to publish production: ... is not on main* | Merge the branch into `main`, pull, and tag again. |
| *Cannot find origin/main* | The repository's default branch is not called `main`. Add `--main <your branch>` to the plan step in `deploy.yml`, and change `origin main` in `release.sh`. |
| *The site is too large for GitHub Pages* | See Size. |
| Stage or production shows an old page after a deploy | The service worker serves the previous version once. Reload twice (the new version takes over on the second load). Stage and production have separate caches. |
| *Remember what is live* step fails with 403 | The workflow needs `contents: write` for the `deployed-*` tags. An organization policy or a tag ruleset is blocking it (setup step 3). The site is already updated but the bookmark is not; fix the rule and run the workflow again for that environment. |
| Production shows a placeholder | Production has not been published yet. Tag a commit on `main` `production`. |
