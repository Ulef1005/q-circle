#!/usr/bin/env python3
"""Table tests for commit-guard.py (plain Python; pytest runs the table through `test_table`).

    python3 test_commit_guard.py

Feeds the PreToolUse hook JSON to commit-guard.py (next to this file) via subprocess and checks the
exit code (0 allow, 2 block) and, for blocks, the stderr text. Prints PASS/FAIL; exit 1 on any failure.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
GUARD = None   # set in main(): a copy of the guard in a temp checkout that has its own gh-bot.toml
ENV = {**os.environ, "Q_CIRCLE_CONFIG": "/nonexistent/q-circle.toml"}
TAIL = "The owner can run the command themselves with the `!` prefix."

HEREDOC_OK = '''git commit -m "$(cat <<'EOF'
Fix the thing

Longer body with -- dashes and git add -A text inside.

Co-Authored-By: X <x@example.com>
EOF
)" -- docs/a.md docs/b.md'''

HEREDOC_NO_PATHS = '''git commit -m "$(cat <<'EOF'
Fix the thing -- a.md

Body mentions -- paths but only inside the message.
EOF
)"'''

HEREDOC_THEN_PUSH = HEREDOC_OK + " && git push"


# (name, command, expected exit, substring stderr must contain for blocks)
A, B = 0, 2
CASES = [
    # rule 1: git commit
    ("commit path-limited", 'git commit -m "msg" -- a.md b.md', A, None),
    ("sudo -n hides no pipe", "sudo -n scripts/check.sh | tail -5", B, "pipefail"),
    ("sudo -n hides no sweep", "sudo -n git add -A", B, "git add"),
    ("pipe check into tail", "scripts/check.sh | tail -5", B, "pipefail"),
    ("pipe bash check, stderr merged", "bash scripts/check.sh 2>&1 | tail -5", B, "pipefail"),
    ("pipe deploy script", "cd /x && scripts/test-deploy.sh abc1234 | tail -3", B, "pipefail"),
    ("pipe compose build", "docker compose up -d --build 2>&1 | tail -3", B, "pipefail"),
    ("pipe inside bash -c", "set -o pipefail; bash -c 'scripts/check.sh | tail'", B, "pipefail"),
    ("pipe before pipefail", "scripts/check.sh | tail; set -o pipefail", B, "pipefail"),
    ("pipe after pipefail off", "set -o pipefail; set +o pipefail; scripts/check.sh | tail", B, "pipefail"),
    ("pipe with newline after bar", "scripts/check.sh |\ntail -3", B, "pipefail"),
    ("pipe around bash -c", "bash -c 'scripts/check.sh' 2>&1 | tail -20", B, "pipefail"),
        ("pipe with space and newline after bar", "scripts/check.sh | \ntail -3", B, "pipefail"),
    ("command -v lookup", "command -v check.sh | head -1", A, None),
    ("check plan only", "scripts/check.sh --plan | head -20", A, None),
    ("bash -o pipefail -c", "bash -o pipefail -c 'scripts/check.sh | tail'", A, None),
    ("pipe after a comment line", "echo starting # run tests\nscripts/check.sh | tail -5", B, "pipefail"),
    ("pipe after heredoc with apostrophe", "cat <<'EOF' > note.txt\ndon't\nEOF\nscripts/check.sh | tail -5", B, "pipefail"),
    ("pipe after comment with apostrophe", "# don't skip\nscripts/check.sh | tail", B, "pipefail"),
    ("pipe of a subshell", "(cd /repo && scripts/check.sh) | tail -20", B, "pipefail"),
    ("pipe of a brace group", "{ cd /repo && scripts/check.sh; } | tail -5", B, "pipefail"),
    ("pipe into a subshell", "scripts/check.sh | (tail -5)", B, "pipefail"),
    ("pipefail only in a subshell", "( set -o pipefail ); scripts/check.sh | tail", B, "pipefail"),
    ("pipefail off in a cluster", "set -o pipefail; set +eo pipefail; scripts/check.sh | tail", B, "pipefail"),
    ("set -- is not an option", "set -- pipefail; scripts/check.sh | tail", B, "pipefail"),
    ("bash +o pipefail -c", "bash +o pipefail -c 'scripts/check.sh | tail'", B, "pipefail"),
    ("pipe bash -euo pipefail script", "bash -euo pipefail scripts/check.sh | tail -5", B, "pipefail"),
    ("pipe around bash -euo pipefail -c", "bash -euo pipefail -c 'scripts/check.sh' | tail -5", B, "pipefail"),
    ("pipefail in a brace group", "{ set -o pipefail; }; scripts/check.sh | tail", A, None),
    ("set with plus and minus", "set +o xtrace -o pipefail; scripts/check.sh | tail", A, None),
    ("heredoc body is text", "cat <<'EOF' > doc.md\nbash scripts/check.sh | tail\nEOF", A, None),
    ("commented pipe", "ls # scripts/check.sh | tail", A, None),
    ("docker logs of a service named build", "docker compose logs build | tail -20", A, None),
    ("pipe promote script", "~/x/promote.sh abc | head -5", B, "pipefail"),
    ("tests alone are not covered", "python3 -m pytest -q | tail -3", A, None),
    ("lint alone is not covered", "python3 scripts/lint.py | tail -3", A, None),
    ("npm test is not covered", "npm run test | tail", A, None),
    ("pipe with substitution argument", "scripts/test-deploy.sh $(git rev-parse HEAD) | tail -5", B, "pipefail"),
    ("pipe build with substitution tag", "docker build -t a:$(git rev-parse --short HEAD) . | tail -20", B, "pipefail"),
    ("pipe inside a substitution", "x=$(scripts/check.sh | tail -1)", B, "pipefail"),
    ("pipe with line continuation", "scripts/check.sh \\\n  | tail -5", B, "pipefail"),
    ("pipe build over two lines", "docker compose -f x.yml \\\n  up -d --build | tail -20", B, "pipefail"),
    ("pipe after hyphenated heredoc", "cat <<EOF-END > n\nhi\nEOF-END\nscripts/check.sh | tail -5", B, "pipefail"),
    ("PIPESTATUS in a comment", "# not PIPESTATUS\nscripts/check.sh | tail -5", B, "pipefail"),
    ("pipe of a timed group", "time { scripts/check.sh; } | tail -5", B, "pipefail"),
    ("substitution into tail", "echo $(date) | tail -1", A, None),
    ("pipe with pipefail", "set -o pipefail; scripts/check.sh | tail -5", A, None),
    ("pipe with set -euo pipefail", "set -euo pipefail\nscripts/check.sh | tail", A, None),
    ("pipe reads pipestatus", "scripts/check.sh | tail; echo $pipestatus", A, None),
    ("pipe check into grep", "python3 scripts/repo-status.py --fetch | grep blocking", A, None),
    ("pipe other command", "git log --oneline | head -5", A, None),
    ("check then separate tail", "scripts/check.sh > out.txt; tail -5 out.txt", A, None),
    ("check or tail fallback", "scripts/check.sh || tail -5 out.txt", A, None),
    ("deploy status", "scripts/test-deploy.sh --status | tail -2", A, None),
    ("cat of a check script", "cat scripts/check.sh | head -20", A, None),
    ("quoted mention", "echo 'scripts/check.sh | tail'", A, None),
    ("commit no paths", "git commit -m x", B, "--"),
    ("commit dangling --", "git commit -m x --", B, "--"),
    ("commit -- empty path", "git commit -m x -- ''", B, "--"),
    ("commit amend no paths", "git commit --amend --no-edit", B, "--"),
    ("commit amend with paths", "git commit --amend --no-edit -- a.md", A, None),
    ("commit -am with paths", "git commit -am x -- a", B, "--"),
    ("commit -a separate", "git commit -a -m x -- a", B, "--"),
    ("commit --all", "git commit --all -m x -- a", B, "--"),
    ("commit -i", "git commit -i -m x -- a", B, "staged"),
    ("commit --include", "git commit --include -m x -- a", B, "staged"),
    ("commit --inc", "git commit --inc -m x -- a", B, "staged"),
    ("commit -uno", "git commit -uno -m x -- a", A, None),
    ("commit -qi", "git commit -qi -m x -- a", B, "staged"),
    ("commit attached message with an i", "git commit -mfix -- a", A, None),
    ("commit -ma", "git commit -ma -- a", B, "--"),
    ("commit -qa", "git commit -qa -m x -- a", B, "--"),
    ("commit message looks like -a", 'git commit -m "-a thing" -- a.md', A, None),
    ("commit bare", "git commit", B, "--"),
    ("commit -F no paths", "git commit -F msg.txt", B, "--"),
    ("commit sweep pathspec .", "git commit -m x -- .", B, "--"),
    ("heredoc with paths", HEREDOC_OK, A, None),
    ("heredoc without paths", HEREDOC_NO_PATHS, B, "--"),
    ("heredoc then push", HEREDOC_THEN_PUSH, A, None),
    ("push delete refspec", "git push origin :old-branch", B, "deletes `old-branch`"),
    ("push force delete refspec", "git push origin +:old-branch", B, "deletes `old-branch`"),
    ("push --delete", "git push origin --delete old-branch", B, "deletes branches or tags"),
    ("push -d", "git push -d origin old-branch", B, "deletes branches or tags"),
    ("push combined -fd", "git push -fd origin old-branch", B, "deletes branches or tags"),
    ("push --prune", "git push --prune origin", B, "deletes branches or tags"),
    ("push --mirror", "git push --mirror origin", B, "deletes branches or tags"),
    ("push in -C after cd", "cd /x && git -C repo push origin :gone", B, "deletes `gone`"),
    ("push in bash -c", "bash -c 'git push origin :gone'", B, "deletes `gone`"),
    ("push plain", "git push -q origin main", A, None),
    ("push refspec with source", "git push origin HEAD:refs/heads/feature", A, None),
    ("push -u", "git push -u origin feature", A, None),
    ("push dry-run delete", "git push --dry-run origin :old-branch", A, None),
    ("push -o value is no refspec", "git push -o :x origin main", A, None),
    ("push -n dry run", "git push -n origin :old-branch", A, None),
    ("push -o -n is no dry run", "git push -o -n origin :old", B, "deletes `old`"),
    ("push --no-dry-run", "git push --dry-run --no-dry-run origin :old", B, "deletes `old`"),
    ("push abbreviated --del", "git push origin --del old", B, "deletes branches or tags"),
    ("push abbreviated --mir", "git push --mir origin", B, "deletes branches or tags"),
    ("push -o attached value with d", "git push -omerge_request.description=x origin main", A, None),
    ("push bare colon matching", "git push origin :", A, None),
    ("push after unparsable quote", "echo don't; git push origin :old", B, "deletes on the remote"),
    ("push with hash in word", "git push origin a#b :gone", B, "deletes on the remote"),
    ("push through op run", "op run --env-file=x -- git push origin :old", B, "deletes on the remote"),
    ("push through ssh", "ssh box 'cd /opt/stack && git push origin :old'", B, "deletes on the remote"),
    ("gh api delete ref", "gh api -X DELETE repos/o/r/git/refs/heads/x", B, "git/refs"),
    ("push mention in comment", "ls # x; git push origin :old", A, None),
    ("push after VAR= unparsable", "echo don't; GIT_TERMINAL_PROMPT=0 git push origin :old", B, "deletes on the remote"),
    ("push after sudo unparsable", "echo don't; sudo git push origin :old", B, "deletes on the remote"),
    ("push colon quoted name unparsable", "echo don't; git push origin :\"old\"", B, "deletes on the remote"),
    ("push ssh unquoted", "ssh box git -C /opt/stack push origin :old", B, "deletes on the remote"),
    ("push through eval", "eval git push origin :old", B, "deletes on the remote"),
    ("push --prune-tags", "git push --prune-tags origin", B, "deletes branches or tags"),
    ("gh api graphql deleteRef", "gh api graphql -f query='mutation { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'", B, "git/refs"),
    ("push abbreviated --m", "git push --m origin", B, "deletes branches or tags"),
    ("push ssh quoted refspec", "ssh box 'cd /opt/stack && git push origin \":old\"'", B, "deletes on the remote"),
    ("push op run quoted refspec", "op run --env-file=x -- git push origin ':old'", B, "deletes on the remote"),
    ("push unparsable quoted refspec", "echo don't; git push origin \":old\"", B, "deletes on the remote"),
    ("push ssh -o -n no dry run", "ssh box 'git push -o -n origin :old'", B, "deletes on the remote"),
    ("push ssh dry run", "ssh box 'git push --dry-run origin :old'", A, None),
    ("gh api delete ref, path first", "gh api repos/o/r/git/refs/heads/x --method DELETE", B, "git/refs"),
    ("gh api delete ref, quoted verb", "gh api -X 'DELETE' repos/o/r/git/refs/heads/x", B, "git/refs"),
    ("push", "git push", A, None),
    ("commit then push", "git commit -m x -- f && git push", A, None),
    ("commit redirect only", "git commit -m x -- 2>&1", B, "--"),
    ("commit paths then redirect", "git commit -m x -- f >/dev/null 2>&1", A, None),
    # global options
    ("-C dir no paths", "git -C /x commit -m y", B, "--"),
    ("-C dir with paths", "git -C /x commit -m y -- f", A, None),
    ("-c kv no paths", "git -c user.name=t commit -m y", B, "--"),
    ("--git-dir= no paths", "git --git-dir=/x/.git --work-tree=/x commit -m y", B, "--"),
    ("--git-dir sep with paths", "git --git-dir /x/.git --no-pager commit -m y -- f", A, None),
    ("-P no paths", "git -P commit -m y", B, "--"),
    ("abs git path", "/usr/bin/git commit -m y", B, "--"),
    # wrappers / env / shells
    ("env var assignment path-limited", "env GIT_AUTHOR_NAME=a git commit -m x -- f", A, None),
    ("leading VAR=x no paths", "GIT_EDITOR=true git commit", B, "--"),
    ("nice -n wrapper", "nice -n 5 git commit -m x", B, "--"),
    ("bash -c commit", "bash -c 'git commit -m x'", B, "--"),
    ("zsh -c commit with paths", "zsh -c 'git commit -m x -- f'", A, None),
    ("nested bash -c", "sh -c \"bash -c 'git commit -m x'\"", B, "--"),
    ("if-then commit", "if true; then git commit -m x; fi", B, "--"),
    ("cd then commit", "cd /x && git commit -m x", B, "--"),
    ("newline separated", "git status\ngit commit -m x", B, "--"),
    # rule 2: git add
    ("add -A", "git add -A", B, "git add"),
    ("add --all", "git add --all", B, "git add"),
    ("add -u", "git add -u", B, "git add"),
    ("add --update", "git add --update", B, "git add"),
    ("add .", "git add .", B, "git add"),
    ("add ./", "git add ./", B, "git add"),
    ("add :/", "git add :/", B, "git add"),
    ("add *", "git add '*'", B, "git add"),
    ("add -- .", "git add -- .", B, "git add"),
    ("add -Av", "git add -Av", B, "git add"),
    ("add -C dir .", "git -C /x add .", B, "git add"),
    ("add paths", "git add a.md ./dir/b.md", A, None),
    ("add -p", "git add -p", A, None),
    ("add -N", "git add -N file", A, None),
    ("add -- path", "git add -- a.md", A, None),
    # rule 3: chained stage-and-commit
    ("add && commit", "git add a.md && git commit -m x -- a.md", B, "separate steps"),
    ("add ; commit", "git add a.md; git commit -m x -- a.md", B, "separate steps"),
    ("add then bash -c commit", "git add a.md && bash -c 'git commit -m x -- a.md'", B, "separate steps"),
    ("bash -c add+commit", "bash -c 'git add a && git commit -m x -- a'", B, "separate steps"),
    ("add && status", "git add a && git status", A, None),
    # rule 4: not git calls / other subcommands
    ("echo git commit", 'echo "git commit"', A, None),
    ("grep commit", "grep commit file", A, None),
    ("log --grep", "git log --grep=commit", A, None),
    ("commit-tree", "git commit-tree HEAD^{tree}", A, None),
    ("commit-graph", "git commit-graph write", A, None),
    ("status", "git status", A, None),
    ("diff", "git diff", A, None),
    ("stash", "git stash", A, None),
    ("rebase continue", "git rebase --continue", A, None),
    ("merge no-edit", "git merge --no-edit", A, None),
    ("merge continue", "GIT_EDITOR=: git merge --continue", A, None),
    ("echo heredoc-ish add", "echo 'git add -A && git commit'", A, None),
    # rule 5: unparseable
    ("unbalanced commit", "git commit -m 'oops", B, "could not parse"),
    ("unbalanced non-git", "echo 'oops", A, None),
    ("unbalanced git without commit", "git log --format='%h", A, None),
    # a comment's newline must not hide the next line 
    ("comment hides next-line commit", "git status # x\ngit commit -m y", B, "-- <paths>"),
    ("comment then path-limited commit", "git status # x\ngit commit -m y -- a.md", A, None),
    ("comment hides next-line add+commit", "git add a.md # x\ngit commit -m y -- a.md", B, "separate steps"),
    ("issue ref in multi-line message", 'git commit -m "Fix #134\n\nBody line" -- a.md', A, None),
    # accepted false block: a message line that starts with a git command is scanned as one; the
    # quote-aware splitter tried instead let real commands through 
    # message files: a shared temp dir only through this session's scratchpad ; session_id "sid1"
    ("-F from shared /tmp", "git commit -F /tmp/claude-502/msg.txt -- a.md", B, "scratchpad"),
    ("--file= from shared /tmp", "git commit --file=/tmp/msg.txt -- a.md", B, "scratchpad"),
    ("-F attached from /private/tmp", "git commit -F/private/tmp/m.txt -- a.md", B, "scratchpad"),
    ("-F from own scratchpad", "git commit -F /private/tmp/claude-502/proj/sid1/scratchpad/m.txt -- a.md", A, None),
    ("-F from another session's scratchpad", "git commit -F /private/tmp/claude-502/proj/sid2/scratchpad/m.txt -- a.md", B, "scratchpad"),
    ("-F from the repo", "git commit -F .git/MSG -- a.md", A, None),
    ("-F - (stdin)", "git commit -F - -- a.md", A, None),
    ("-F relative after cd /tmp", "cd /tmp && git commit -F msg.txt -- a.md", B, "scratchpad"),
    ("-qF clustered from /tmp", "git commit -qF /tmp/x -- a.md", B, "scratchpad"),
    ("-qF attached from /tmp", "git commit -qF/tmp/x -- a.md", B, "scratchpad"),
    ("-qF from the repo", "git commit -qF .git/MSG -- a.md", A, None),
    ("-F through a variable", "git commit -F \"$TMPDIR/msg\" -- a.md", B, "variable"),
    ("git add inside multi-line message", 'git commit -m "Fix #134\ngit add -A\nDocument it" -- a.md', B, None),
    ("git add inside single-quoted message", "git commit -m 'Fix #1\ngit add -A' -- a.md", A, None),
    ("quote inside comment, commit next line", "git status # don't\ngit commit -m y", B, "-- <paths>"),
    ("apostrophe in heredoc body hides no commit",
     "cat <<'EOF'\ndon't\nEOF\ngit commit -m x # author's note", B, "-- <paths>"),
    ("apostrophe in <<- heredoc body hides no commit",
     "cat <<-EOF\n\tdon't\n\tEOF\ngit commit -m x # it's", B, "-- <paths>"),
    ("heredoc body with git add is data",
     "cat > f <<'EOF'\ngit add -A\nEOF\ngit commit -m x # note -- a.md", B, None),
    ("here-string is no heredoc", "cat <<<EOF # header\ngit commit -m x", B, "-- <paths>"),
    ("hyphenated delimiter matched whole",
     "cat <<EOF-END\nhello\nEOF-END\ntrue # header\ngit commit -m x", B, "-- <paths>"),
    ("unterminated heredoc drops nothing", "cat <<EOF # x\ngit commit -m x", B, "-- <paths>"),
    ("double-quoted delimiter", 'cat <<"EOF"\ndon\'t\nEOF\ngit commit -m x # it\'s', B, "-- <paths>"),
    ("escaped heredoc delimiter", "cat <<\\EOF\ndon't\nEOF\ngit commit -m x # it's", B, "-- <paths>"),
    ("continued line then comment", "echo hi \\\n# don't\ngit commit -m x # it's", B, "-- <paths>"),
    ("heredoc then path-limited commit",
     "cat <<'EOF'\ndon't\nEOF\ngit commit -m x -- a.md # it's", A, None),
]

# rule 6: gh writes on a bot repo (gh-bot.toml); "{repodir}" is a temp checkout with a github.com
# remote for your-name/reading-list, "{other}" one for an unlisted repo. (name, command, cwd key, exit)
GH_CASES = [
    ("gh comment with -R", "gh issue comment 12 -R your-name/reading-list -b hi", None, B),
    ("gh comment --repo=", "gh issue comment 12 --repo=your-name/reading-list --body hi", None, B),
    ("gh comment case-insensitive", "gh issue comment 12 -R Your-Name/Reading-List -b x", None, B),
    ("gh pr review not bot's", "gh pr review 3 -a -R your-name/other-app", None, A),
    ("gh api --hostname", "gh api --hostname github.com repos/your-name/reading-list/issues/5/comments -f body=hi", None, B),
    ("gh cd -- target", "cd -- {repodir} && gh issue comment 5 -b hi", None, B),
    ("gh body mentions URL", "gh issue comment 5 -b 'see https://github.com/your-name/reading-list/issues/1'", "other", A),
    ("gh -R before command", "gh -R your-name/reading-list issue comment 5 -b hi", None, B),
    ("gh --repo before sub", "gh issue --repo your-name/reading-list comment 5 -b hi", None, B),
    ("gh body URL other repo", "gh issue comment 5 -b https://github.com/your-name/other-app/issues/1", "repo", B),
    ("gh relative cd from start", "(cd /tmp); cd ../repo; gh issue comment 5 -b hi", "other", B),
    ("gh exported GH_REPO", "export GH_REPO=your-name/reading-list; gh issue comment 5 -b hi", "other", B),
    ("gh api pulls not bot's", "gh api -X PUT repos/your-name/reading-list/pulls/3/merge", None, A),
    ("gh close via cwd", "gh issue close 5", "repo", B),
    ("gh comment after cd", "cd {repodir} && gh issue comment 5 -b x", None, B),
    ("gh label create", "gh label create bug -R your-name/reading-list", None, B),
    ("gh api POST", "gh api repos/your-name/reading-list/issues/5/comments -f body=x", None, B),
    ("gh api -X PATCH", "gh api -X PATCH repos/your-name/reading-list/issues/5", None, B),
    ("gh in bash -c", "bash -c 'gh issue comment 1 -R your-name/reading-list -b x'", None, B),
    ("gh view allowed", "gh issue view 5 -R your-name/reading-list", None, A),
    ("gh list via cwd", "gh issue list", "repo", A),
    ("gh api GET", "gh api repos/your-name/reading-list/issues/5", None, A),
    ("gh api --method GET", "gh api --method GET repos/your-name/reading-list/issues", None, A),
    ("gh other repo", "gh issue comment 1 -R your-name/other-app -b x", None, A),
    ("gh other repo via cwd", "gh issue comment 1 -b x", "other", A),
    ("gh no repo known", "gh issue comment 1 -b x", None, A),
    ("gh-bot wrapper", "python3 scripts/gh-bot.py --repo your-name/reading-list -- issue comment 5 -b x", None, A),
    ("echo gh text", "echo 'gh issue comment 5 -R your-name/reading-list'", None, A),
    ("gh URL argument", "gh issue comment https://github.com/your-name/reading-list/issues/5 -b hi", "other", B),
    ("gh GH_REPO prefix", "GH_REPO=your-name/reading-list gh issue comment 5 -b hi", None, B),
    ("gh HOST/OWNER/REPO", "gh issue comment 5 -R github.com/your-name/reading-list -b hi", None, B),
    ("gh api attached field", "gh api repos/your-name/reading-list/issues/5/comments -fbody=hi", None, B),
    ("gh api attached -X", "gh api -XPATCH repos/your-name/reading-list/issues/5", None, B),
    ("gh api --input=", "gh api repos/your-name/reading-list/issues --input=p.json", None, B),
    ("gh subshell cd keeps cwd", "(cd /tmp && pwd); gh issue comment 5 -b hi", "repo", B),
    ("gh failed cd keeps cwd", "cd /missing || gh issue comment 5 -b hi", "repo", B),
    ("gh api GET with fields", "gh api -X GET repos/your-name/reading-list/issues -f state=open", None, A),
    ("gh api graphql in repo", "gh api graphql -f query='mutation{x}'", "repo", A),
    ("gh api placeholder in repo", "gh api repos/{owner}/{repo}/issues/5/comments -f body=x", "repo", B),
    ("gh code-scanning dismiss", "gh api -X PATCH repos/your-name/reading-list/code-scanning/alerts/1 -f state=dismissed", None, A),
]

# raw stdin payloads (not built from a command)
RAW = [
    ("non-Bash tool", json.dumps({"tool_name": "Edit", "tool_input": {"command": "git commit -m x"}}), A),
    ("empty command", json.dumps({"tool_name": "Bash", "tool_input": {"command": ""}}), A),
    ("missing command", json.dumps({"tool_name": "Bash", "tool_input": {}}), A),
    ("missing tool_input", json.dumps({"tool_name": "Bash"}), A),
    ("invalid JSON", "{not json", A),
    ("empty stdin", "", A),
]


RC = "python3 scripts/reviewer-chain.py . staged --author claude"
# (name, command, run_in_background, expected exit)
REVIEW_CASES = [
    ("review in the foreground", RC, False, B),
    ("review tracked in the background", RC, True, A),
    ("review tracked, piped, redirect", RC + " 2>&1 | tail -5", True, A),
    ("review after cd, foreground", "cd ~/code/x && " + RC, False, B),
    ("review by absolute venv python", "/a/.venv/bin/python -I /a/scripts/opencode-review.py . HEAD", False, B),
    ("review run directly", "scripts/opencode-review.py . HEAD", False, B),
    ("review inside bash -c", "bash -c 'python3 scripts/claude-review.py . HEAD'", False, B),
    ("review detached with &", RC + " > out.txt 2>&1 &", True, B),
    ("review under nohup", "nohup " + RC, True, B),
    ("review under setsid", "setsid " + RC, True, B),
    ("outer nohup around bash -c", "nohup bash -c '" + RC + "'", True, B),
    ("outer & around bash -c", "bash -c '" + RC + "' > out.log 2>&1 &", True, B),
    ("setsid -f", "setsid -f " + RC, True, B),
    ("setsid then env", "setsid env FOO=1 " + RC, True, B),
    ("setsid bash -c", "setsid bash -c '" + RC + "'", False, B),
    ("nohup by path", "/usr/bin/nohup " + RC, True, B),
    ("zsh disown", "zsh -c '" + RC + " &|'", True, B),
    ("a value named nohup", "LOG=/tmp/nohup " + RC, True, A),
    ("bash -lc, foreground", "bash -lc '" + RC + "'", False, B),
    ("timeout, foreground", "timeout 1800 " + RC, False, B),
    ("gtimeout with options, foreground", "gtimeout -k 5 --signal=INT 30m " + RC, False, B),
    ("timeout, tracked", "timeout 1800 " + RC, True, A),
    ("review help", "python3 scripts/reviewer-chain.py --help", False, A),
    ("reading the script", "cat scripts/reviewer-chain.py", False, A),
    ("testing the script", "python3 -m pytest -q scripts/test_reviewer_chain.py", False, A),
    ("naming the script", "grep -n reviewer-chain.py README.md", False, A),
    ("drafting chain is not a review", "python3 scripts/coder-chain.py . brief.md", False, A),
]


def run(stdin):
    return subprocess.run([sys.executable, str(GUARD)], input=stdin, capture_output=True, text=True, env=ENV)


def make_guard(root):
    """Copy the guard into <root>/scripts with a gh-bot.toml that lists one bot repo."""
    d = Path(root) / "scripts"
    d.mkdir()
    for name in ("commit-guard.py", "loopconfig.py"):
        shutil.copy(SCRIPTS / name, d / name)
    (d / "gh-bot.toml").write_text('[bots."your-name/reading-list"]\n')
    return d / "commit-guard.py"


def main():
    global GUARD
    with tempfile.TemporaryDirectory() as guard_tmp:
        GUARD = make_guard(guard_tmp)
        _main()


def _main():
    fails = 0
    total = 0
    for name, cmd, code, needle in CASES:
        total += 1
        p = run(json.dumps({"tool_name": "Bash", "session_id": "sid1", "tool_input": {"command": cmd}}))
        problems = []
        if p.returncode != code:
            problems.append(f"exit {p.returncode}, want {code}")
        if code == B:
            err = p.stderr.strip()
            if not err:
                problems.append("empty stderr")
            if needle and needle not in err:
                problems.append(f"stderr lacks {needle!r}")
            if not err.endswith(TAIL):
                problems.append("stderr does not end with the `!` prefix sentence")
            if "\n" in err:
                problems.append("stderr is not one line")
        elif p.stderr.strip():
            problems.append("stderr on allow")
        if problems:
            fails += 1
            print(f"FAIL  {name}: {'; '.join(problems)}\n      cmd={cmd!r}\n      stderr={p.stderr.strip()!r}")
        else:
            print(f"PASS  {name}")
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {}
        for key, url in (("repo", "git@github.com:your-name/reading-list.git"),
                         ("other", "https://github.com/your-name/other-app.git")):
            d = Path(tmp) / key
            subprocess.run(["git", "init", "-q", str(d)], check=True)
            subprocess.run(["git", "-C", str(d), "remote", "add", "origin", url], check=True)
            dirs[key] = str(d)
        for name, cmd, cwd_key, code in GH_CASES:
            total += 1
            cmd = cmd.replace("{repodir}", dirs["repo"])
            payload = {"tool_name": "Bash", "tool_input": {"command": cmd}}
            if cwd_key:
                payload["cwd"] = dirs[cwd_key]
            p = run(json.dumps(payload))
            err = p.stderr.strip()
            problems = []
            if p.returncode != code:
                problems.append(f"exit {p.returncode}, want {code}")
            if code == B and ("gh-bot.py" not in err or not err.endswith(TAIL)):
                problems.append("stderr lacks gh-bot.py or the tail")
            if problems:
                fails += 1
                print(f"FAIL  {name}: {'; '.join(problems)}\n      cmd={cmd!r}\n      stderr={err!r}")
            else:
                print(f"PASS  {name}")
    for name, cmd, background, code in REVIEW_CASES:
        total += 1
        p = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd, "run_in_background": background}}))
        err = p.stderr.strip()
        if p.returncode != code or (code == B and "tracked background job" not in err):
            fails += 1
            print(f"FAIL  {name}: exit {p.returncode}, want {code}; stderr={err!r}")
        else:
            print(f"PASS  {name}")
    for name, stdin, code in RAW:
        total += 1
        p = run(stdin)
        if p.returncode != code:
            fails += 1
            print(f"FAIL  {name}: exit {p.returncode}, want {code}; stderr={p.stderr.strip()!r}")
        else:
            print(f"PASS  {name}")
    with tempfile.TemporaryDirectory() as tmp:
        own = "/private/tmp/claude-502/s/111111111111/scratchpad"
        old = "/private/tmp/claude-502/s/222222222222/scratchpad"
        other = "/private/tmp/claude-502/s/333333333333/scratchpad"

        def env(path, kind="attachment"):
            return json.dumps({"type": kind, "attachment": {"type": "environment",
                                                            "snapshot": {"scratchpadDirectory": path}}})
        transcript = Path(tmp) / "t.jsonl"
        quoted = json.dumps({"type": "user", "message": {"content": env(other)}})
        transcript.write_text("\n".join([env(old), env(own), quoted, env(other, "user"),
                                         'broken "scratchpadDirectory"', env("/private/tmp")]) + "\n")
        for name, path, record, code in (
                ("-F from the recorded scratchpad", own + "/m.txt", transcript, A),
                ("-F from a quoted or non-attachment path", other + "/m.txt", transcript, B),
                ("-F from an earlier recorded scratchpad", old + "/m.txt", transcript, B),
                ("-F out of the scratchpad with ..", own + "/../m.txt", transcript, B),
                ("-F from a sibling with the same prefix", own + "-x/m.txt", transcript, B),
                ("-F with an unreadable transcript", own + "/m.txt", Path(tmp) / "none", B),
                ("-F without a transcript", own + "/m.txt", None, B)):
            total += 1
            payload = {"tool_name": "Bash", "session_id": "sid1",
                       "tool_input": {"command": f"git commit -F {path} -- a.md"}}
            if record:
                payload["transcript_path"] = str(record)
            p = run(json.dumps(payload))
            if p.returncode != code:
                fails += 1
                print(f"FAIL  {name}: exit {p.returncode}, want {code}; stderr={p.stderr.strip()!r}")
            else:
                print(f"PASS  {name}")
    print(f"\n{total - fails}/{total} passed")
    sys.exit(1 if fails else 0)


def test_table():
    """The gate runs pytest over scripts/test_*.py, which collects nothing from a table script without this."""
    with pytest_exit() as done:
        main()
    assert done == [0]


@contextlib.contextmanager
def pytest_exit():
    done = []
    try:
        yield done
    except SystemExit as e:
        done.append(e.code)


if __name__ == "__main__":
    main()
