#!/usr/bin/env bash
# One command that tests the site. See tests/browser/README.md.
#
#   scripts/test_site.sh setup     once: install the test browser (asks for your password for system libraries)
#   scripts/test_site.sh stage     run everything against stage (first time: add --url https://...)
#   scripts/test_site.sh prod      the same against production
#   scripts/test_site.sh local     against site/ on this computer, after a build
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
home="${THEBIBLE_TEST_HOME:-$HOME/.cache/thebible-test}"
py="$home/venv/bin/python"

if [ "${1:-}" = setup ]; then
  mkdir -p "$home/tmp"
  export TMPDIR="$home/tmp" # /tmp on a small server cannot hold the download
  [ -x "$py" ] || python3 -m venv "$home/venv" || { echo "Could not create the environment. On Debian or Ubuntu: sudo apt install python3-venv" >&2; exit 2; }
  "$py" -m pip install --quiet --upgrade 'playwright==1.63.0'
  "$py" -m playwright install --with-deps --only-shell chromium
  echo "Ready. Now run: scripts/test_site.sh stage --url https://..."
  exit 0
fi

# The browser keeps shared memory in the temporary folder. Where /tmp is a small RAM disk, a check that loads many pages
# fills it, scripts fail to load (net::ERR_INSUFFICIENT_RESOURCES) and the page stays on "Loading…". So use the disk.
if [ -z "${TMPDIR:-}" ] && mkdir -p "$home/tmp" 2>/dev/null; then export TMPDIR="$home/tmp"; fi

[ -x "$py" ] || py=python3 # the other tests still run; the browser checks are reported as not run
exec "$py" "$root/tests/browser/run.py" "$@"
