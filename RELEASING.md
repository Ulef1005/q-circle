# Releasing q-circle

Copy this list into the release pull request and tick it. It is section 9 of
[oss-release.md](standard/oss-release.md), made concrete for this repo. q-circle has no image, no database and no schema, so
those steps are left out. A release is a `vX.Y.Z` tag on `main`; the tag comes last, on the maintainer's word.

1. **Decide**
   - [ ] The version: patch for fixes, minor for new parts, major when a copy made earlier would have to change.
   - [ ] The milestone's issues are closed or moved.
   - [ ] What came from the private repo is carried over, and contributions since the last tag are carried back.
2. **Write**
   - [ ] `CHANGELOG.md`: `Unreleased` becomes `X.Y.Z` with the date, and an empty `Unreleased` opens above it.
   - [ ] The version: `plugin/.claude-plugin/plugin.json` and `VERSION` in `design/sources/home.py` (a test compares them with the changelog).
   - [ ] What was tested, and what was not: `TESTED` in `design/sources/home.py` and the status line in `README.md`.
3. **Website**
   - [ ] Pages rebuilt from `design/sources`, pictures shot again, and each changed page opened and looked at in light, dark and phone width.
   - [ ] `design/sources/video.py` run again if the story changed.
4. **Pull request** "Release X.Y.Z"
   - [ ] `bash scripts/check.sh` is green on your computer, with your list of private names.
   - [ ] `claude plugin validate ./ --strict` and `claude plugin validate ./plugin --strict` pass.
   - [ ] The pull request is green and merged, and `check` is green on `main`.
5. **Before the tag**, against the public repo, because a published tag cannot be moved
   - [ ] The website is published again, and its version line and changed pages are right.
   - [ ] `claude plugin install q-circle --marketplace Ulef1005/q-circle` works with an empty Claude configuration, and the coach answers.
6. **Tag**
   - [ ] `python3 scripts/gh-bot.py --repo Ulef1005/q-circle -- release create vX.Y.Z --target <full SHA of the commit on main> --notes-file <the changelog section>`
7. **After the tag**, signed out
   - [ ] The release page is right, and its tag points at that commit.
   - [ ] A new copy from the template passes its own check.
   - [ ] Each closed issue has a note: what changed, what was tested, the version.

Never move or recreate a published tag. If something is wrong, fix it on `main` and release the next patch version.
