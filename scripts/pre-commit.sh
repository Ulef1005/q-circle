#!/bin/bash
# The commit tier of the repo's gate: `scripts/check.sh --tier commit`, when the repo's check.sh has tiers (the gate
# table at its top says what runs). Warnings never block.
#
# Install (once per clone; the hook serves every worktree): cp scripts/pre-commit.sh .git/hooks/pre-commit
# It runs the gate of the worktree that commits, so a worktree on an older base keeps its own rules.
# Bypass: commit with --no-verify (deliberate, and it should feel deliberate).
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 0

if grep -q -e '--tier' scripts/check.sh 2>/dev/null; then
  exec bash scripts/check.sh --tier commit
fi

# A repo without a commit tier has nothing to run here: its whole gate runs before the pull request and in CI.
exit 0
