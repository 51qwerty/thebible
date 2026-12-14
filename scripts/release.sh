#!/usr/bin/env bash
# Publish to stage or production by pushing a tag. See docs/DEPLOY.md.
#
#   scripts/release.sh stage                  push this branch and tag HEAD stage-<time>; the site appears at /stage/
#   scripts/release.sh production             tag main's HEAD production-<time>; the site appears at /
#   scripts/release.sh production --ref v1    publish an older commit again (it must be on main)
#   scripts/release.sh stage --dry-run        show what would happen
set -euo pipefail

env="${1:-}"; shift || true
ref=HEAD; dry=0; label=""
while [ $# -gt 0 ]; do
  case "$1" in
    --ref) ref="$2"; shift 2 ;;
    --dry-run) dry=1; shift ;;
    --label) label="-$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
case "$env" in stage|production) ;; *) sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;; esac

run() { if [ "$dry" = 1 ]; then echo "[dry run] $*"; else "$@"; fi; }

git diff --quiet && git diff --cached --quiet || { echo "You have uncommitted changes. Commit or stash them first." >&2; exit 1; }
sha=$(git rev-parse --verify "$ref^{commit}")
branch=$(git rev-parse --abbrev-ref HEAD)

if [ "$env" = production ]; then
  git fetch -q origin main
  if ! git merge-base --is-ancestor "$sha" origin/main; then
    echo "Production must be tagged on a commit that is already on main (merge your branch first)." >&2; exit 1
  fi
else
  if [ "$ref" = HEAD ] && [ "$branch" != HEAD ]; then run git push -u origin "$branch"; fi
  # stage can be any commit, but GitHub must have it before the tag arrives
  git fetch -q origin
  git branch -r --contains "$sha" | grep -q . || { echo "Commit $sha is not on GitHub yet. Push the branch first." >&2; exit 1; }
fi

tag="$env-$(date -u +%Y%m%d-%H%M)$label"
run git tag -a "$tag" -m "$env deploy of ${sha:0:10}" "$sha"
run git push origin "refs/tags/$tag"
echo
if [ "$dry" = 1 ]; then echo "Would tag ${sha:0:10} as $tag."; exit 0; fi
echo "Tagged ${sha:0:10} as $tag. GitHub Actions is building it now."
repo=$(git remote get-url origin | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$##')
echo "  progress: https://github.com/$repo/actions"
owner=${repo%%/*}; name=${repo##*/}
if [ "$env" = production ]; then echo "  site:     https://$owner.github.io/$name/"; else echo "  site:     https://$owner.github.io/$name/stage/"; fi
