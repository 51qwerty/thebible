#!/usr/bin/env bash
# Convenience wrapper: runs scripts/migrate_from_old_repo.sh (this repo's current migration) from the repo root.
exec bash "$(cd "$(dirname "$0")" && pwd)/scripts/migrate_from_old_repo.sh" "$@"
