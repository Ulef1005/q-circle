#!/usr/bin/env bash
# Give test a fresh copy of prod's data. Runs on the server, as the user the app runs as. Prod keeps running.
# What was in test's database is gone afterwards. Nothing is ever copied from test to prod.
set -euo pipefail
umask 0077
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

[[ $# == 0 ]] || { echo 'usage: refresh-test-data.sh' >&2; exit 2; }
data=$HOME/.local/share
test=$HOME/__APP_SLUG__-test
db=$data/__APP_SLUG__-test/__APP_SLUG__.db

# The copy is made and checked first: if that fails, test still has its old data and still runs.
echo "prod's data:"
"$test/.venv/bin/python" "$test/deploy/dump_db.py" "$data/__APP_SLUG__/__APP_SLUG__.db" "$db.fresh"
trap 'systemctl --user start __APP_SLUG__-test.service' EXIT   # whatever happens next, test runs again
systemctl --user stop __APP_SLUG__-test.service
rm -f "$db-wal" "$db-shm"   # SQLite would otherwise write the old changes into the new file
mv "$db.fresh" "$db"
trap - EXIT
systemctl --user start __APP_SLUG__-test.service
echo 'Test runs on the copy.'
