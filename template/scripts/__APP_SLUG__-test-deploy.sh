#!/usr/bin/env bash
# Put a merged commit on test, or show what is there. Runs on your computer and changes only test:
#
#   scripts/__APP_SLUG__-test-deploy.sh <commit> | --status
#
# <commit> is a hash of 7 to 40 characters. It has to be on main or a release/ branch on GitHub. The server is a setting of this clone, never a file in the repo:
#
#   git config deploy.host you@your-server       (or a name from ~/.ssh/config; DEPLOY_HOST overrides it)
set -euo pipefail

usage() { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
[[ $# == 1 ]] || usage
[[ $1 == --status || $1 =~ ^[0-9a-f]{7,40}$ ]] || usage
host=${DEPLOY_HOST:-$(git -C "$(dirname "$0")" config --get deploy.host || true)}
# A plain user@server or server: nothing that ssh would read as an option.
[[ $host =~ ^([A-Za-z0-9_][A-Za-z0-9._-]*@)?[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "no server set, or not user@server" >&2; usage; }

# The script below runs on the server. It is one function, so it is read to the end before anything starts.
exec ssh "$host" bash -s -- "$1" <<'REMOTE'
main() {
    set -euo pipefail
    export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
    test=$HOME/__APP_SLUG__-test
    if [[ $1 == --status ]]; then
        git -C "$test" log --oneline -1
        systemctl --user is-active __APP_SLUG__-test.service
        return
    fi
    git -C "$test" fetch -q origin
    # The code runs as the user that also runs prod, so only main and release/ branches get here.
    # GitHub has to protect both: this script cannot see whether a commit was reviewed.
    [[ -n $(git -C "$test" for-each-ref --contains "$1" refs/remotes/origin/main refs/remotes/origin/release/) ]] ||
        { echo "this commit is not on main or a release/ branch" >&2; return 1; }
    git -C "$test" checkout -q --detach "$1"
    "$test/.venv/bin/pip" install -q -r "$test/requirements.txt"
    version=$(cd "$test" && .venv/bin/python -c 'from __APP_PKG__ import __version__; print(__version__)')
    systemctl --user restart __APP_SLUG__-test.service
    "$test/.venv/bin/python" "$test/deploy/with_secrets.py" "$test/deploy/__APP_SLUG__-test.env.tpl" -- \
        "$test/.venv/bin/python" "$test/deploy/health.py" __APP_TEST_PORT__ "$version"
    git -C "$test" log --oneline -1
}
main "$@" </dev/null
REMOTE
