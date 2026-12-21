#!/usr/bin/env bash
# Bring the commit the owner approved on test to prod. Runs on the server, as the user the app runs as:
#
#   ~/__APP_SLUG__-test/deploy/promote.sh <commit>
#
# It refuses a commit that is not on test right now, or that has no line "approved <full hash>" in the approvals file.
# docs/runbook.md says how to write that line and how to go back.
set -euo pipefail
umask 0077
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

fail() { echo "promote: $*" >&2; exit 1; }
[[ $# == 1 ]] || fail 'usage: promote.sh <commit>'
prod=$HOME/__APP_SLUG__
test=$HOME/__APP_SLUG__-test
approvals=$HOME/.local/share/__APP_SLUG__/approvals.log

commit=$(git -C "$test" rev-parse --verify --quiet --end-of-options "$1^{commit}") || fail "test does not know the commit $1"
[[ $(git -C "$test" rev-parse HEAD) == "$commit" ]] || fail 'this commit is not the one on test'
[[ -z $(git -C "$test" status --porcelain) ]] || fail 'the test checkout has changes that are not committed'
grep -Fxqs "approved $commit" "$approvals" || fail "no approval: $approvals has no line 'approved $commit'"
[[ -z $(git -C "$prod" status --porcelain) ]] || fail 'the prod checkout has changes that are not committed'
git -C "$prod" fetch -q origin
git -C "$prod" cat-file -e "$commit^{commit}" 2>/dev/null || fail 'the commit is not on origin'
# The commit before stays written down until a run is through, so a second try after a broken one still knows it.
note=$HOME/.local/share/__APP_SLUG__/promote-before
[[ -s $note ]] || git -C "$prod" rev-parse HEAD > "$note"
before=$(<"$note")
tag=prod-$(git -C "$prod" rev-parse --short=12 "$commit")

back() {
    echo "promote: it stopped half way. Prod may already run the new code. Read the log: journalctl --user -u __APP_SLUG__.service" >&2
    echo "promote: the commit before was $before. The way back is in docs/runbook.md, Going back." >&2
}
trap back ERR
trap 'back; exit 1' HUP INT TERM

git -C "$prod" checkout -q --detach "$commit"
"$prod/.venv/bin/pip" install -q -r "$prod/requirements.txt"
version=$(cd "$prod" && .venv/bin/python -c 'from __APP_PKG__ import __version__; print(__version__)')
systemctl --user restart __APP_SLUG__.service
"$prod/.venv/bin/python" "$prod/deploy/with_secrets.py" "$prod/deploy/__APP_SLUG__.env.tpl" -- \
    "$prod/.venv/bin/python" "$prod/deploy/health.py" __APP_PORT__ "$version"
systemctl --user enable -q __APP_SLUG__.service   # from now on it also starts with the server
git -C "$prod" tag -f "$tag" "$commit" >/dev/null
rm -f "$note"

echo "Prod runs $commit, version $version. Tag: $tag (only on this server)."
echo "The commit before: $before"
