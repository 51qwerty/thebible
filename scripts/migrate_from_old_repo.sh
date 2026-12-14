#!/usr/bin/env bash
# Copy (not move) content from the old Flask repo into content/ here. Safe to re-run; originals are untouched.
# Override defaults:  OLD=/path/to/old NEW=/path/to/new VERSIONS="kjv web" bash scripts/migrate_from_old_repo.sh
set -euo pipefail

OLD="${OLD:-/Users/catiemessenger/Document/prayer_and_biblestudy/flask_prayer_n_study}"
NEW="${NEW:-/Users/catiemessenger/Document/thebible}"
VERSIONS="${VERSIONS:-kjv asv web ylt darby}"   # public-domain English texts; confirm licenses before adding others

[ -d "$OLD" ] || { echo "Old repo not found: $OLD"; echo "(macOS folders are usually 'Documents', plural. Set OLD=... if needed.)"; exit 1; }
[ -d "$NEW/.git" ] || { echo "New repo not found (or not a git clone): $NEW"; exit 1; }
cd "$NEW"

find_one() { find "$1" -type f -name "$2" 2>/dev/null | head -n 1; }
copy() { if [ -n "$1" ] && [ -f "$1" ]; then mkdir -p "$(dirname "$2")"; cp -p "$1" "$2"; echo "ok    $2"; else echo "MISS  $2  (source not found)"; fi; }
need() { [ -n "$1" ] && [ -f "$1" ] || { echo "MISS  $2  (source not found, skipped)"; return 1; }; }

echo "== English Bible versions"
for v in $VERSIONS; do copy "$OLD/convertedJson/bibles/en/$v.json" "content/bible/$v/text.json"; done

echo "== Translations"
copy "$OLD/convertedJson/bibles/la/clvul.json" "content/translation/vulgate/text.json"

echo "== Original languages (converted to word-tagged text)"
src="$OLD/sourceMaterials/osis-bibles/he/osmhb.xml"
need "$src" "Hebrew (osmhb.xml)" && python3 scripts/admin.py add original --id wlc --lang he --file "$src" --no-check
src="$OLD/sourceMaterials/Nestle1904/Nestle1904.csv"
need "$src" "Greek (Nestle1904.csv)" && python3 scripts/admin.py add original --id nestle1904 --lang grc --file "$src" --no-check

echo "== Lexicons"
heb="$(find_one "$OLD/sourceMaterials" 'StrongHebrewDictionary.json')"
grk="$(find_one "$OLD/sourceMaterials" 'strongs-greek-dictionary*')"
args=()
[ -n "$heb" ] && args+=(--hebrew "$heb")
[ -n "$grk" ] && args+=(--greek "$grk")
if [ ${#args[@]} -gt 0 ]; then python3 scripts/admin.py add lexicon --id strongs --kind strongs "${args[@]}" --no-check; else echo "MISS  Strong's source files"; fi
web="$(find_one "$OLD/sourceMaterials/WebstersEnglishDictionary" 'dictionary.json')"
need "$web" "Webster's dictionary" && python3 scripts/admin.py add lexicon --id webster1828 --kind dictionary --file "$web" --no-check

echo "== Reference material (not used by the build)"
copy "$OLD/BIBLESTUDY_README.md" "docs/reference/old-BIBLESTUDY_README.md"
copy "$OLD/osis_based_jsontemplate.json" "docs/reference/osis_based_jsontemplate.json"
copy "$OLD/2026_03_12_strongs_mapping_evaluation.md" "docs/reference/old-strongs_mapping_evaluation.md"

echo
echo "== Size check (GitHub warns at 50 MB per file, blocks at 100 MB)"
du -sh content
big="$(find content -type f -size +50M)"
[ -z "$big" ] && echo "No files over 50 MB." || { echo "Over 50 MB:"; echo "$big"; }

echo
echo "== Building site/data (replaces any build from the first scaffold)"
python3 scripts/build.py
echo
echo "Next (optional): add the third-party Bible texts (about 470 MB download the first time):"
echo "    python3 scripts/sources.py sync && python3 scripts/build.py"
echo "Then:  python3 scripts/serve.py   and open http://localhost:8000"
