#!/usr/bin/env bash
# Copy (not move) source data from the old Flask repo into this repo. Safe to re-run.
# Override any default:  OLD=/path/to/old NEW=/path/to/new VERSIONS="kjv web" bash scripts/migrate_from_old_repo.sh
set -euo pipefail

OLD="${OLD:-/Users/catiemessenger/Document/prayer_and_biblestudy/flask_prayer_n_study}"
NEW="${NEW:-/Users/catiemessenger/Document/thebible}"
VERSIONS="${VERSIONS:-kjv asv web ylt darby}"   # public-domain English texts; check licenses before adding more

[ -d "$OLD" ] || { echo "Old repo not found: $OLD"; echo "(macOS folders are usually 'Documents', plural. Set OLD=... if needed.)"; exit 1; }
[ -d "$NEW/.git" ] || { echo "New repo not found (or not a git clone): $NEW"; exit 1; }

copy() {  # copy <src> <dest>
  if [ -n "$1" ] && [ -f "$1" ]; then
    mkdir -p "$(dirname "$2")"; cp -p "$1" "$2"; echo "ok    ${2#$NEW/}"
  else
    echo "MISS  ${2#$NEW/}  (source not found)"
  fi
}
find_one() {  # find_one <dir> <name-glob>
  find "$1" -type f -name "$2" 2>/dev/null | head -n 1
}

echo "== Bible texts"
for v in $VERSIONS; do
  copy "$OLD/convertedJson/bibles/en/$v.json" "$NEW/source/bibles/en/$v.json"
done

echo "== Lexicons"
copy "$(find_one "$OLD/sourceMaterials" 'StrongHebrewDictionary.json')"      "$NEW/source/strongs/hebrew.json"
copy "$(find_one "$OLD/sourceMaterials" 'strongs-greek-dictionary*')"         "$NEW/source/strongs/greek.js"
copy "$(find_one "$OLD/sourceMaterials/WebstersEnglishDictionary" 'dictionary.json')" "$NEW/source/webster/dictionary.json"

echo "== Reference material (not used by the build)"
copy "$OLD/BIBLESTUDY_README.md"        "$NEW/docs/reference/old-BIBLESTUDY_README.md"
copy "$OLD/osis_based_jsontemplate.json" "$NEW/docs/reference/osis_based_jsontemplate.json"
copy "$OLD/scripts/convert_osis_to_json.py" "$NEW/tools/legacy/convert_osis_to_json.py"
if [ -d "$OLD/scripts/dataimport" ]; then
  mkdir -p "$NEW/tools/legacy"
  cp -R "$OLD/scripts/dataimport" "$NEW/tools/legacy/"
  find "$NEW/tools/legacy" -name '__pycache__' -type d -prune -exec rm -rf {} +
  echo "ok    tools/legacy/dataimport/"
fi

echo
echo "== Size check (GitHub warns at 50 MB per file, blocks at 100 MB)"
du -sh "$NEW/source"
big="$(find "$NEW/source" -type f -size +50M)"
[ -z "$big" ] && echo "No files over 50 MB." || { echo "Over 50 MB:"; echo "$big"; }

echo
echo "Done. Originals in the old repo are untouched. Next:"
echo "  cd \"$NEW\" && python3 scripts/build_data.py && python3 -m http.server -d site 8000"
