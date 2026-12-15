#!/usr/bin/env bash
# Publish by moving the "stage" or "prod" tag, which .github/workflows/deploy.yml watches. See docs/HOSTING.md.
#
#   scripts/release.sh stage                  push this branch and move "stage" to HEAD; app on Pages under /stage/, data in the bucket's stage/
#   scripts/release.sh prod                   move "prod" to HEAD (it must be on main); app on Pages at the root, data in the bucket's prod/
#   scripts/release.sh prod --ref <commit>    publish an older commit again (it must be on main); only changed files are uploaded
#   scripts/release.sh stage --dry-run        show what would happen
set -euo pipefail

env="${1:-}"; shift || true
ref=HEAD; dry=0
while [ $# -gt 0 ]; do
  case "$1" in
    --ref) ref="$2"; shift 2 ;;
    --dry-run) dry=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
case "$env" in stage|prod) ;; *) sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;; esac

run() { if [ "$dry" = 1 ]; then echo "[dry run] $*"; else "$@"; fi; }

git diff --quiet && git diff --cached --quiet || { echo "You have uncommitted changes. Commit or stash them first." >&2; exit 1; }
sha=$(git rev-parse --verify "$ref^{commit}")
branch=$(git rev-parse --abbrev-ref HEAD)

if [ "$env" = prod ]; then
  git fetch -q origin main
  if ! git merge-base --is-ancestor "$sha" origin/main; then
    echo "Production must be tagged on a commit that is already on main (merge your branch first)." >&2; exit 1
  fi
else
  if [ "$ref" = HEAD ] && [ "$branch" != HEAD ]; then run git push -u origin "$branch"; fi
fi

run git tag -f "$env" "$sha"
run git push -f origin "refs/tags/$env"
echo
if [ "$dry" = 1 ]; then echo "Would move $env to ${sha:0:10}."; exit 0; fi
echo "Moved $env to ${sha:0:10}. GitHub Actions is building it, uploading the data to the bucket and publishing the app to Pages now."
echo "  progress: see the Actions tab of the repository (workflow \"Deploy site\"); the run ends with a smoke test of the public URL."
echo "  Only the files that changed are uploaded. A rollback is the same command with --ref <older commit that has this workflow>."
