---
title: "Open-source release"
type: standard
---

# Open-source release

## Summary

Stage 8 of the [q-circle standard](app-standard.md), optional. An app is released as open source from its canonical GitHub repo after a publication review. It needs a licence, a clean history and a repeatable release step. Each item below is marked **Must**, **Should** or **Later**: every Must has to pass before the repo goes public, every Should is done first or recorded as skipped with a reason, and a Later follows the first release. The owner switches the repo to public, never an agent.

## Rules

- **Record the decision** on the project page: what is released, under which licence, and whether the website or a demo is public.
- **The licence is complete:** a `LICENSE` with year and holder filled in, and the licences of third-party code and assets kept beside them.
- **Review before the first push.** Run a secret scan over the whole history. Check for personal data, host names, local addresses, absolute paths and real test data. Fix each finding, or publish from a fresh repo (next rule). Record the result on the project page.
- **The canonical repo is on GitHub.** If the app's history holds anything that must not become public, make a new private repo from a snapshot of the tree and publish that. The old repo stays as a private archive and is never made public. Code keeps landing by pull request ([GitHub](github.md)). The README says which repo is canonical and who merges.
- **Going public is the owner's own act**, after every Must is green.
- **Release by tag.** A version tag with release notes from `CHANGELOG.md`. Every release follows the checklist in section 9, kept as `RELEASING.md` in the app repo.
- **The GitHub Action runs `scripts/check.sh`** on pushes and pull requests, so the public gate equals the private one ([Repo and checks](repo-checks.md)).
- **Say how to report.** The repo says how to report an issue or a vulnerability, even if the answer is "issues only".
- **A public face is optional.** A static site built from the README and the docs, a demo built from sample data where the app can show one, and picture assets. Until the release, the README says the project is not released yet. The site includes the user docs under `/docs/` ([Maintenance](maintenance.md)). An app with its own domain follows [Website](website.md).
- **Back up the repos** with one job that keeps a copy of every repo, the archive included, on a second machine.

## Checklist

### 1. Rights and licence

- [ ] **Must** `LICENSE` at the repo root, an OSI-approved licence, year and holder filled in.
- [ ] **Must** Upstream and third-party notices kept. If you build on MIT code, its copyright and permission notice stays wherever its code remains. Vendored code and assets keep their own licences beside them.
- [ ] **Must** Every file is yours to license or has a licence you comply with. Check images, fonts, icons and data too: some Creative Commons variants forbid commercial use.
- [ ] **Must** Dependency licences fit the outbound licence. A source-available licence (BSL, SSPL) is not open source.
- [ ] **Must** No employer claims the work. Check it, do not assume it.
- [ ] **Should** Contributor terms are decided and written down. The licence covers inbound contributions by default. A DCO sign-off is the light option; a CLA only for an express patent grant or later relicensing.
- [ ] **Should** A list of dependencies with their licences (an SBOM) can be produced on request.
- [ ] **Later** Machine-readable licensing: SPDX identifiers and the REUSE layout.

### 2. Name and third-party terms

- [ ] **Must** The name is checked: similar projects, trademark databases, a web search, a matching domain and handles.
- [ ] **Must** Other people's trademarks are respected. Read the owner's fan or brand policy. Typical limits: never their logo; their name only as a plain reference, never in your domain or repo name; their copyrighted instructions and photos not copied; a disclaimer that you are not affiliated. A disclaimer does not cure an improper use.
- [ ] **Must** The terms of every third-party API or catalogue are read: redistribution, caching, attribution, commercial use. Nothing of theirs is bundled beyond what the terms allow, and each user brings their own key.
- [ ] **Should** The README states whether the app collects data or contacts anyone.

### 3. Content scrub

- [ ] **Must** No valid credential anywhere in what is published. Run a secret scanner over the whole published history (the tree, for a fresh-start snapshot) and switch push protection on.
- [ ] **Must** No personal or household data, real purchase or account lines, host names, local addresses, absolute paths or internal URLs. Fixtures are synthetic.
- [ ] **Must** Issues and pull requests are written as if public from the first one. Issues become public with the repo and a history scrub does not touch them.
- [ ] **Should** The result of the review is recorded on the project page.

### 4. Community files

- [ ] **Must** `README`: what it does and why, how to start, where to get help, whether it is production-ready and whether contributions are accepted.
- [ ] **Must** `CONTRIBUTING`: how to report a bug or suggest a feature, how to set up and run the tests, which contributions are wanted, what is out of scope.
- [ ] **Must** `SECURITY.md` with a published reporting process, and GitHub private vulnerability reporting switched on. First response to a report within 14 days.
- [ ] **Should** `CODE_OF_CONDUCT` adopted from an existing standard (Contributor Covenant) with a real contact, not written from scratch.
- [ ] **Should** Issue templates in `.github/ISSUE_TEMPLATE`, so GitHub's community profile shows complete (it scores README, code of conduct, contributing, licence, security policy and issue templates). The app template ships `enhancement.md`, `bug.md` and one for ideas. The filer's part asks for the job ("When ___, I want to ___, so I can ___"), who they are, how they do it today and a no-personal-data checkbox. Below a divider, maintainers fill an outline after triage, including whether a new design is needed. Hard prerequisites go in GitHub's Relationships field (Blocked by, sub-issues); softer links stay in prose.
- [ ] **Should** The issue queue is current, organised and labelled before the announcement.
- [ ] **Should** A `CHANGELOG.md` and release notes a human can read.

### 5. Security and supply chain

- [ ] **Must** Secret scanning with push protection, Dependabot alerts, and a `.github/dependabot.yml` for version updates. On some plans, branch protection, secret scanning and private vulnerability reporting need a public repo. Switch those on at the flip and check the repo settings afterwards.
- [ ] **Should** CodeQL default setup. The default branch is protected against force-push and deletion. It requires the `check` to pass before a merge.
- [ ] **Should** Workflows have least privilege: a read-only top-level `permissions:`, write only per job. The `check` workflow also grants `pull-requests: read`, because the secret scanner action lists a pull request's commits and otherwise fails every pull request with a 403. Actions and base images are pinned by commit SHA or digest. No dangerous workflow patterns.
- [ ] **Later** An SBOM attached to releases; build provenance for any published image or binary, verified with `gh attestation verify`; signed releases.
- [ ] **Later** Work toward the OpenSSF Best Practices "passing" badge and read the Scorecard result. Use them as a measure, not a gate.

### 6. Build, quality and release

- [ ] **Must** Builds and tests run from a clean clone with documented commands. The GitHub Action runs `scripts/check.sh`.
- [ ] **Must** Releases carry a unique version (SemVer), a git tag and release notes. Deployments follow tags, or `main` with checks.
- [ ] **Should** A linter or warnings enabled and addressed; static analysis before a major release.
- [ ] **Should** Someone unfamiliar with the project follows the README on a fresh machine before the flip.

### 7. Launch and after

- [ ] **Must** The order: repo private, every Must above green, the owner makes it public, version tag and release notes, then announce, if at all.
- [ ] **Must** The canonical repo and who merges are written in the README.
- [ ] **Should** Support expectations are stated: bug reports acknowledged, vulnerabilities answered within 14 days. "Issues only" is an acceptable policy if it says so.
- [ ] **Later** Renames and repo splits follow a recorded request. The project stays visibly maintained.

### 8. Risks that depend on the app

Add the items that apply to your app.

- [ ] **Must** If the app builds on another project's code, the upstream notice stays next to yours until a code audit shows no upstream code is left. A README note that the app was inspired by it is a courtesy, not a substitute.
- [ ] **Must** Fixtures are synthetic. A fixture copied from real data fails section 3.
- [ ] **Must** The terms of each outside service the app reads are read and recorded. The app ships no catalogue data or images of theirs.
- [ ] **Must** Name and wording follow the brand policy of any brand the app is about (section 2).
- [ ] **Must** Font, icon and design-kit licences are listed.
- [ ] **Should** Decide whether a container image is published (a registry, provenance, SBOM) or the release is source and compose files only.

### 9. Release checklist (every release)

An app that releases keeps a `RELEASING.md` in its repo: this checklist made concrete for the app, used as a copy-and-tick list in the release pull request. A release is a `vX.Y.Z` tag on `main`. The tag is the last step of the repository work, not the first. Everything up to step 4 is on `main` and green before it.

1. **Decide.**
   - [ ] **Must** The version number (SemVer): patch for fixes, minor for new functions, major only when something users rely on breaks.
   - [ ] **Must** The milestone's issues are closed or moved, and its gate issue says the phase is done.
   - [ ] **Must** Schema: if the release changes the data schema, it has an in-place upgrade step and a migration test. The way back is the backup, not an older version.
   - [ ] **Must** `main` is green (the `check` workflow) and the code review of everything since the last tag is done.
2. **Write the documents.**
   - [ ] **Must** Changelog: `Unreleased` becomes the release heading with version, schema and date, and a fresh empty `Unreleased` opens above it. One user-facing bullet per change. A test pins the heading order.
   - [ ] **Must** User docs: every new function has a how-to guide and, for a whole workflow, a tutorial with pictures. A guide says which version it exists since. The docs build passes in strict mode as part of `check.sh`. The stale report is empty or each page on it has a reason ([App docs standard](app-docs-standard.md)).
   - [ ] **Must** Upgrade guide: a row for from, to, schema, what runs and how to go back.
   - [ ] **Must** Reference and contract: settings, CLI, API contract and the ADRs of this release's decisions are current. The contract checks in `check.sh` enforce the API part.
   - [ ] **Should** README feature text and the pinned install steps are current.
3. **Pictures, website, demo.**
   - [ ] **Must** Pictures of a changed screen are regenerated, and each one is opened and checked. They are not gate baselines.
   - [ ] **Must** Screen gate: every changed approved screen has its baselines replaced with the owner's written approval recorded in `design/APPROVALS.md`, and the gate is green on the deciding platform.
   - [ ] **Should** The public site and the static demo are built from `main` by a workflow. The sources hold the version text. The demo is opened after the deploy.
4. **The release pull request:** one PR, "Release X.Y.Z", that changes only version pins and release text.
   - [ ] **Must** The version file and the image tag agree (a test fails if they differ).
   - [ ] **Must** Every place the install steps pin the version is bumped (README, landing page, compose link, CLI reference, `llms` text). A test fails if one is left behind.
   - [ ] **Must** The changelog heading, the upgrade row and the `Since` labels are set. `check.sh` is green, the PR is green and merged. The merge commit is the release.
5. **Tag.**
   - [ ] **Must** On the owner's word, the session tags the merge commit and pushes the tag. An app that runs in production is there first ([GitHub](github.md), Release Order). The release notes are the changelog section.
   - [ ] **Must** If an image is published: a workflow builds it for the target architectures, runs a fresh-install smoke test, then pushes the version, minor and major tags (and `latest` for a stable release) with provenance and an SBOM attestation. Nothing is pushed unless a repository variable says so.
   - [ ] **Must** Verify the image: the tags exist and point at one multi-architecture manifest, the attestations verify, and `latest` and the short tags moved only for the highest stable release.
   - [ ] **Must** Fresh install in a clean folder, following the README with the new tag: it starts, creates its data, and the health route reports the version and schema.
   - [ ] **Must** Upgrade: a copy of a real data set from the previous release opens with the new image, and the app's own check is clean.
6. **After the tag.**
   - [ ] **Must** The live site shows the version, the changelog page, the new docs and the demo.
   - [ ] **Should** A listing template for a self-hosting platform is updated if its requirements changed.
   - [ ] **Should** The release is announced where the project is discussed, linking the changelog section.
   - [ ] **Must** Each issue the release closes has an implemented note: what changed, its tests, the version, and screenshots for screens.
   - [ ] **Must** The maintainer's own instances are upgraded through the upgrade guide. For a schema change, take and check a backup first.

**If something is wrong after the tag:** never move or recreate a published tag. Fix on `main` and release the next patch version. The release workflow may rebuild an existing tag by hand, and the short tags only ever move to the highest stable release.

## Sources

The external lists are general guidance, not legal advice.

- [Open Source Guides: Starting a project](https://opensource.guide/starting-a-project/)
- [Open Source Guides: Legal](https://opensource.guide/legal/)
- [OpenSSF Best Practices Badge, passing criteria](https://www.bestpractices.dev/en/criteria/0)
- [OpenSSF Scorecard checks](https://github.com/ossf/scorecard/blob/main/docs/checks.md)
- [Google: releasing open source](https://opensource.google/documentation/reference/releasing)
- [GitHub: community profiles](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/about-community-profiles-for-public-repositories)
- [GitHub blog: six security settings](https://github.blog/security/6-security-settings-every-github-maintainer-should-enable-this-week/)
- [GitHub: artifact attestations](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations/using-artifact-attestations-to-establish-provenance-for-builds)
- [REUSE specification](https://reuse.software/spec/)
- [Contributor Covenant](https://www.contributor-covenant.org/)

## Done When

- [ ] The decision is on the project page
- [ ] Every Must in sections 1 to 8 passes; each Should is done or skipped with a reason
- [ ] The publication review is recorded
- [ ] `RELEASING.md` exists in the repo and the first release followed it
- [ ] The owner has switched the repo to public
