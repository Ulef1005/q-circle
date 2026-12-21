---
title: "Deploy and Monitoring"
type: standard
---

# Deploy and Monitoring

## Summary

Stage 5 of the [q-circle standard](app-standard.md). Every app runs twice, as test and prod, set up together. A change reaches prod only as the exact commit the owner approved on test. `/health` is monitored, and the way back is written down and tried. The server files (service files, settings without secrets, proxy entry, deploy scripts) are in the app's `deploy/` folder, and the app's `docs/runbook.md` has every step.

## Test and Prod

| | prod | test |
|---|---|---|
| Address | `<app>.<domain>` | `<app>-test.<domain>` |
| Checkout, port, data | its own | its own |
| Data | the real data | a disposable copy of prod (`refresh-test-data.sh`), never copied back |
| Backup, monitoring | yes | none |
| Tokens, integrations | real callers | a test token only, no prod integrations |

- **Own hostname, at the root.** An app is served at the root of its own hostname, never under a path on a shared host. Manifest and service-worker scope are `/`, and test and prod never share an origin. A public repo writes the hostnames as `<app>.<domain>`.
- **Sampled test data.** An app may load a reviewed sample (`fixtures/sample/`) into test instead of a copy of prod, when an ADR records why. The app then changes `refresh-test-data.sh` so that it loads the sample and refuses a prod copy. Before the sample is offered for review, check its coverage: every kind of data the app shows is in it.
- **Exposure is a decision.** Private or public is recorded on the deployment page.

## Flow

1. Every change goes to test first, as a pull request with a green check.
2. The test-deploy script puts one merged commit, named by its hash, on test.
3. The owner approves it there, and the approval is recorded against that commit.
4. `promote.sh` moves the same commit to prod. It refuses an unapproved commit and tags `prod-<sha>`.
5. The issues the release ships get their prod comment ([GitHub](github.md)). The release is recorded on the deployment page.

A schema migration is rehearsed on test against a freshly refreshed copy of prod before the promote. **A container app** promotes the image, not a checkout: one image built from the approved commit runs on test, and the same image then runs on prod, tagged `prod-<sha>`. Never build on prod. The app template has `promote.sh` for apps that run from a checkout. A container app promotes by retagging the tested image, setting the tag in the app's compose file in the infrastructure repo, committing, pulling on the server and starting it.

## Rules

- **Follow your deploy runbook** for the server steps: a proxy entry with HTTPS and DNS, private-network access, the backup job and its missed-run check, an uptime monitor, release tracking, a dashboard entry and the entity pages. It covers plain services as well as containers. Skip the container steps where they do not apply.
- **A cutover that stops prod confirms the promote first.** Before the stop step, get the owner's yes to the commit and write its approval line. Only then stop the service. A refused promote after the stop leaves prod down, and the old code may not start with the new env template.
- **A prod env change carries its docs.** A prod env change that alters a documented state (a flag, a projection, a schedule) brings its docs update in the same session.
- **An app deletes only its own objects in a third-party service.** If it creates objects there (workouts, lists, events), it records each object's id and deletes or replaces only its own superseded ones, never ones the user made.
- **A projection adopts hand edits.** A projection into a tool that the owner also edits by hand is a check that adopts the edits and asks why, not a write that overwrites them.
- **A session changes the infrastructure repo only in its own worktree.** The shared checkout stays on `main`. A session's branch lives in its own worktree, and only its fast-forward reaches `main`.
- **Server files are in a repo, never only on the server.** The app's `deploy/` folder holds them. If you run several apps and keep the server's configuration in an infrastructure repo, the service files, proxy entry and backup job may live there instead, and each repo links to the other. A change made directly on the server is committed and pushed before the session ends.
- **Secrets by indirection only.** The service starts through your secret manager, with an env template of references. No plaintext `.env` holding secrets, and none supported by default.
- **Model keys.** Unused test API keys are revoked and the decision recorded. A model key sits behind a root-owned wrapper, run through sudo as a key-holding user, that fixes model, endpoint and limits. The caller passes only JSON on stdin. The wrapper redacts the key before an error is cut to length. The installed wrapper is checked to equal the committed one.
- **Health endpoint.** `GET /health` returns status and version and checks the app's own store, for example with one database query. The uptime monitor calls it on prod.
- **Run records write every counter,** zero included. An absent key means the step did not run, never that nothing happened.
- **Callers get their own tokens,** with route allowlists where a caller needs only a few routes, and read-only callers refused on writes.
- **Rollback written down and tried.** Write how to go back one release and what that means for the schema. Forward-only migrations need a database restore ([Backup and Recovery](backup-recovery.md)). Try the rollback once on test before it is needed.
- **Checks against another service's API use its sanctioned helper.** A rollout check names the helper in the runbook. No agent improvises credentials.
- **A pre-authorised test deploy.** Every app has `scripts/<app>-test-deploy.sh <commit-sha> | --status`. The remote path is hard-coded to the test checkout, the argument must be a hex sha of a commit on main or a `release/` branch, and the script changes nothing on prod. If test and prod run as the same user, the deployed code itself could still reach prod's files, so nothing unmerged is deployed. A broad permission rule for remote commands does not help in auto mode, so a narrow script is what a session may run. The server's name is a local setting (`git config deploy.host`), never a file in the repo. The permission entry that names the script is a permission setting: the app's runbook has the proposed entry, and the session writes it only after the owner's explicit yes for that app in that session. Never on a message from another session. Secrets are checked inside the container against its environment, names only.
- **A promote with a schema migration carries its way back.** The request for the owner's yes names the migration, cites a backup taken just before it whose integrity check passed, and states the way back: the previous release plus restoring that backup. The release notes say "back up first" when the migration is one way.
- **A replaced mechanism stays until the new one has run clean once.** An old timer, job or manual step is retired after one clean scheduled run of its replacement. The retirement is recorded on the deployment page.
- **An infrastructure-page check reads the live state.** The check that the infrastructure pages are updated compares each page with the live rules and config it describes (access rules, units, timers, keys, proxy and DNS entries). A page that only names the app does not pass.

## Done When

- [ ] Prod and test are both up, and promotion goes only through an approved test commit
- [ ] Your deploy runbook is done and the `<app>-deployment` page exists
- [ ] The server runs the files in `deploy/`, or those in an infrastructure repo that the README links to
- [ ] The env template holds references only
- [ ] `/health` is monitored, and the rollback is written and tried once on test
- [ ] Exposure is recorded
- [ ] The test-deploy script exists (hard-coded test path, hex sha) and its permission entry has the owner's yes
