#!/usr/bin/env bash
# One-time GitHub set-up for an app repo: what "Use this template" and a plain push do not give you.
#
#   scripts/github-setup.sh --repo OWNER/REPO [--dry-run]
#
# Run it again after a change to .github/labels.json. It uses your own `gh` login, because the agents' GitHub App may not change
# settings. It holds no secret.
#
#   1. Labels from .github/labels.json (created or updated; nothing is deleted).
#   2. Issues on, branches deleted after the merge, Dependabot alerts and security fixes on.
#   3. Can the agents' GitHub App reach the repo? (gh-bot.py of q-circle, beside this repo or around it; GH_BOT=/path/to/gh-bot.py if it is elsewhere)
#   4. The settings you switch on yourself once the repo is public.
set -euo pipefail

usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

REPO=""; DRY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) REPO="${2:-}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) usage ;;
    *) echo "unknown argument: $1" >&2; usage 2 ;;
  esac
done
[[ "$REPO" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]] || { echo "--repo OWNER/REPO is required" >&2; usage 2; }
command -v gh >/dev/null || { echo "gh is not installed" >&2; exit 2; }
command -v python3 >/dev/null || { echo "python3 is not installed" >&2; exit 2; }

cd "$(dirname "$0")/.."
LABELS=.github/labels.json
[[ -f "$LABELS" ]] || { echo "missing $LABELS" >&2; exit 2; }

run() {
  if [[ $DRY -eq 1 ]]; then { printf 'dry-run:'; printf ' %q' "$@"; echo; } >&2; else "$@"; fi
}

echo "== 1. labels from $LABELS"
python3 - "$LABELS" <<'PY' | while IFS=$'\t' read -r name color description; do
import json, sys
for row in json.load(open(sys.argv[1])):
    for key in ("name", "color", "description"):
        value = row[key]
        if not isinstance(value, str) or "\t" in value or "\n" in value:
            raise SystemExit(f"labels.json: bad {key} in {row}")
    print(row["name"], row["color"], row["description"], sep="\t")
PY
  run gh label create "$name" --repo "$REPO" --color "$color" --description "$description" --force >/dev/null \
    && echo "   $name" || { echo "   $name: failed" >&2; exit 1; }
done

echo "== 2. issues on; head branches deleted on merge; Dependabot alerts and automated security fixes on"
run gh repo edit "$REPO" --enable-issues --delete-branch-on-merge >/dev/null
run gh api --method PUT "repos/$REPO/vulnerability-alerts" >/dev/null
run gh api --method PUT "repos/$REPO/automated-security-fixes" >/dev/null

echo "== 3. the agents' GitHub App"
GH_BOT="${GH_BOT:-../q-circle/scripts/gh-bot.py}"
[[ -f "$GH_BOT" || ! -f ../.claude/skills/app-new/SKILL.md ]] || GH_BOT=../scripts/gh-bot.py   # run from q-circle's own template/
if [[ -x "$GH_BOT" || -f "$GH_BOT" ]]; then
  if [[ $DRY -eq 1 ]]; then
    echo "   dry-run: python3 $GH_BOT --repo $REPO --check"
  elif python3 "$GH_BOT" --repo "$REPO" --check; then
    echo "   bot reaches $REPO"
  else
    echo "   it cannot: add $REPO to the GitHub App (GitHub, Settings, Applications, the App, Configure),"
    echo "   and add a block for it to scripts/gh-bot.toml in q-circle"
  fi
else
  echo "   gh-bot.py not found at $GH_BOT: check the GitHub App on $REPO yourself"
fi

cat <<EOF
== 4. when the repo is public, switch these on yourself:
   - Settings, Code security: secret scanning with push protection, private vulnerability reporting, CodeQL default setup
   - Settings, Branches: protect main and release/* against force-push and deletion, and require a pull request with a passing check
   - Settings, Pages: source "GitHub Actions", once pages.yml is in place (docs/workflows/README.md)
EOF
