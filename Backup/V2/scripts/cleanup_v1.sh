#!/usr/bin/env bash
# Remove files from the first scaffold that the redesign replaces. Run once, from the repo root, after unzipping.
set -euo pipefail
cd "${NEW:-/Users/catiemessenger/Document/thebible}"
for p in source config site/data scripts/build_data.py site/js/app.js site/js/data.js site/js/store.js; do
  if [ -e "$p" ]; then git rm -r -q --cached --ignore-unmatch "$p" >/dev/null 2>&1 || true; rm -rf "$p"; echo "removed $p"; fi
done
echo "Done. Your Bible data now lives under content/ (run scripts/migrate_from_old_repo.sh to fill it)."
