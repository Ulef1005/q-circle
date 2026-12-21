#!/usr/bin/env bash
# GATE TABLE: q-circle's gate (q-circle standard, Repo & checks; Test Standard § Gates).
# A change to this table or to this file needs the owner's yes: the commit carries `Gate-Approved: <date> "<words>"`.
# Tiers: land = this script on your computer before a pull request; ci = this script in .github/workflows/check.yml.
#
# id         tier       trigger   catches
# files      land, ci   always    a required top-level file is missing or empty
# private    land, ci   always    a local network address; and your own list of names, hosts and repos, kept outside
#                                 the repo (see private() below)
# tests      land, ci   not pages a shipped script's tests fail (pytest over scripts/)
# tokens     land, ci   not pages design tokens out of step with their sources
# frames     land, ci   not pages a frame, icon, component preview or site page out of step with design/sources
# secrets    land, ci   always    secrets in the history and the working copy (CI: the workflow's gitleaks step)
#
# "not pages": skipped when session-worktree.py lands a change (it sets CHECK_BASE) that touches only Markdown pages in
# wiki/ and roles/. Without CHECK_BASE, and always on GitHub, every step runs.
#
# Every step runs, so one failure cannot hide another; the failed steps are listed at the end.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PYTHON=${PYTHON:-python3}
failed=()
step() {
  local name=$1
  shift
  echo "== $name"
  "$@" || failed+=("$name")
}

pages_only() {
  # true when CHECK_BASE...HEAD changes something, and only .md files in wiki/ and roles/; any doubt means false
  [[ -n ${CHECK_BASE:-} && -z ${CI:-} && -z ${GITHUB_ACTIONS:-} ]] || return 1
  local changed
  changed=$(git -c core.quotePath=false diff --name-only --no-renames "$CHECK_BASE"...HEAD) || return 1
  [[ -n $changed ]] && ! grep -qvE '^(wiki|roles)/.*\.md$' <<< "$changed"
}

files() {
  local f rc=0
  for f in README.md LICENSE LICENSE-docs CHANGELOG.md standard/README.md roles/README.md skills/README.md \
           scripts/README.md template/README.md site/README.md; do
    [[ -s $f ]] || { echo "missing or empty: $f"; rc=1; }
  done
  return $rc
}

private() {
  # Tracked files, plus untracked, not ignored ones on your computer (in CI only the checkout: an action's report is
  # not the repo). The pattern lives only in this file, so this one path is excluded from the search.
  #
  # Your own list of names, hosts and paths never goes into the repo: put a Perl-style regular expression in
  # Q_CIRCLE_PRIVATE_PATTERN, or in the file ~/.config/q-circle/private-pattern (one line), and in CI in a
  # repository secret of the same name. A match never prints the pattern.
  # In CI only the file names are printed: the log of a public repo is public too.
  local rc=0 show=-n untracked=--untracked extra=${Q_CIRCLE_PRIVATE_PATTERN:-} file=~/.config/q-circle/private-pattern
  [[ -n ${CI:-} ]] && untracked= show=-l
  # The built-in list: addresses of a home or office network, which never belong in a public repo.
  git grep $show -IE $untracked '(^|[^0-9.])(192\.168|10\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}([^0-9.]|$)' \
    -- . ':(exclude)scripts/check.sh' || rc=$?
  grep_result $rc "a local network address found" || return 1
  [[ -z $extra && -f $file ]] && extra=$(head -n 1 "$file")
  if [[ -z $extra ]]; then
    echo "no private pattern of your own set (Q_CIRCLE_PRIVATE_PATTERN or $file): built-in list only"
    return 0
  fi
  rc=0
  git grep $show -IiP $untracked -e "$extra" -- . ':(exclude)scripts/check.sh' || rc=$?
  grep_result $rc "a detail on your own private list found"
}

grep_result() {
  case $1 in
    0) echo "$2"; return 1 ;;
    1) return 0 ;;
    *) echo "ERROR: the private-detail search failed (git grep exit $1)"; return 1 ;;
  esac
}

tests() {
  if ! "$PYTHON" -c "import pytest" >/dev/null 2>&1; then
    echo "FAILED: pytest is not installed for $PYTHON (pip install -r requirements-dev.txt, or set PYTHON)"
    return 1
  fi
  PYTHONPATH=scripts "$PYTHON" -m pytest -q -p no:cacheprovider scripts
}

tokens() {
  local rc=0
  "$PYTHON" design/sources/tokens.py check design || rc=1
  "$PYTHON" design/sources/tokens_base.py check design || rc=1
  return $rc
}

secrets() {
  if [[ -n ${GITHUB_ACTIONS:-} ]]; then
    # the workflow step after the gitleaks action sets the marker only when the scan succeeded
    if [[ ${GATE_SECRET_SCAN:-} == "done" ]]; then
      echo "Secret scan: the workflow's gitleaks step is this run's scan."
      return 0
    fi
    echo "ERROR: on GitHub the secret scan is the workflow's gitleaks step, and it did not run or did not pass"
    return 1
  fi
  if ! command -v gitleaks >/dev/null 2>&1; then
    echo 'FAILED: gitleaks is not installed, so the secret scan cannot run (https://github.com/gitleaks/gitleaks#installing).'
    return 1
  fi
  local rc=0 base tree f repo=$PWD
  gitleaks detect --no-banner --redact || rc=1
  # History alone misses what is not committed yet: scan a copy of every tracked and untracked, not ignored file too.
  base=$(mktemp -d) || return 1
  # an interrupted scan leaves no copy of the tree behind, and ends the run
  trap 'rm -rf "$base"' EXIT
  trap 'rm -rf "$base"; trap - EXIT; exit 130' INT TERM
  tree=$base/tree
  mkdir "$tree" || { rm -rf "$base"; return 1; }
  if git ls-files -z --cached --others --exclude-standard > "$base/list"; then
    while IFS= read -r -d '' f; do
      if [[ -f $f ]]; then
        mkdir -p "$tree/$(dirname -- "$f")" && cp -p -- "$f" "$tree/$f" || { echo "ERROR: cannot copy $f for the secret scan"; rc=1; }
      fi
    done < "$base/list"
    (cd "$tree" && gitleaks dir --no-banner --redact --gitleaks-ignore-path "$repo/.gitleaksignore" .) || rc=1
  else
    echo 'ERROR: git ls-files failed; working-copy secret scan not run'
    rc=1
  fi
  rm -rf "$base"
  trap - EXIT INT TERM
  return $rc
}

step files files
step private private
if pages_only; then
  echo "Only pages in wiki/ and roles/ changed: tests, tokens and frames skipped"
else
  step tests tests
  step tokens tokens
  step frames "$PYTHON" design/sources/frames_check.py
fi
step secrets secrets

if ((${#failed[@]})); then
  printf 'FAILED: %s\n' "${failed[*]}"
  exit 1
fi
echo 'All checks passed'
