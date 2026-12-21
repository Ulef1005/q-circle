---
title: "Code Refactor"
type: standard
---

# Code Refactor

## Summary

Stage 11 of the [q-circle standard](app-standard.md), optional. A round simplifies an app's code and leaves its behaviour unchanged. The first goal is one place that reads each concept. The second is less complexity, with no number as a target. Batches of model requests produce findings. A finding becomes a change only after it is verified in the repo. A round is not a bug or security review and never replaces the review before land.

## When

Only when the owner starts a round for an app. Each round runs on a release tag, or a pre-release tag the owner sets (for example `v1.2.1-rc.1`), never on a moving branch. It has its own milestone straight after that tag, before feature milestones, and a patch release follows it, so refactor code ships apart from features. The owner sets a time box for each round. What is left stays as issues.

## Settings and Scope

- **Settings live in the app repo,** in one file: the paths in scope, the chunks and token budget, the keep-list, the hard gate, further checks per area, the models and the route for each, and output limits.
- **Keep-list:** what may never be removed or merged, such as upgrade and migration steps, the public API, command-line and tool contracts, and the health endpoint. It is part of the prompts and is checked in phase 4.
- **Findings** are JSON in one shared schema. Each names a file and a symbol that exist at the tag, the evidence and a risk. No naming or formatting nits. A change of behaviour is risk `high` and is the owner's decision.
- **Routes:** each model family goes to its own provider, limited to named providers with fallbacks off. All use the same findings schema.

## Spend and Data

- **No paid request, the dry run included, without the owner's yes** to the round's models and its estimated cost. The yes is given on the expected cost, with the ceiling shown beside it. The ceiling stays the hard stop, and each phase's actual cost is posted on its issue.
- **A key for batch work is its own key,** never a coder or reviewer key, with its own spending limit set before the first paid request.
- **The code in scope leaves the machine,** to the provider. Check the provider's retention, and delete each batch once its results are downloaded. Send only listed paths, and refuse files that look like secrets.

## Phases

All requests share a cached prefix: instructions, the repo's rules, repo map, static report, findings schema and keep-list. From phase 2 on it also holds the data-model brief. Check in the dry run that the caching works on your route before the cost estimate relies on it.

| Phase | Does | Passes when |
|---|---|---|
| 0 Prepare | local reports, chunks, prompts, token count, a one-request dry run | every file in scope is in exactly one chunk, each within the budget; the cost estimate is shown; the dry-run reply is complete and matches the schema |
| 1 Data model | one request: data-model brief and findings | the owner has written OK on the brief, checked against the app's data-model page |
| 2 Modules | one request per chunk: findings and a concept inventory (helper, purpose, reads, writes) | every chunk has a complete, valid result |
| 3 Synthesis | compares the inventories, merges and ranks work packages | every finding is in a package, merged into another, or dropped with its reason; concepts with more than one reader are listed |
| 4 Verify and apply | the app session applies verified packages | each package is merged, or closed with its reason |

- **A cut-off or invalid reply is never used.** Split the chunk or raise the limit and resend, at most twice, then stop and report.
- **Phase 3's roadmap is checked by a script** before the owner sees it: every finding placed, every package naming existing files. A reply that fails is resent once with the checker's report.
- **Upgrade test before phase 4.** Where the app has released databases, the hard gate gains an upgrade test from a real database of every released version. It is green before the first package merges.
- **Dead code is always "unverified"** in batch results. Before a removal, phase 4 searches the whole repo: templates, scripts, tests and entry points registered by decorators or configuration.

## Applying Findings

- Packages become `housekeeping` issues in a milestone that the product role places. File them only after the owner approves the package list. Each has its target state, tests and dependencies. A package that changes behaviour leaves the round as its own issue in a later milestone.
- Packages that touch the same concept or the same files share one branch and pull request. The grouping is fixed in the phase 3 roadmap and approved with the package list. Pull requests reviewed separately may land together as one batch merge on a green check.
- **Phase 4 may be written by headless Claude subagents** ([Coding Delegation](coding-delegation.md)). A package with a defined target state may be written directly in its own worktree. Packages that share no files may run in parallel. Merges go one at a time. The review before land is unchanged.
- A round may split packages between sessions by file set. Record the split on the issues (assignee or label) before work starts, not only in a message. One session holds the test host at a time.
- **The hard gate is green before the first package and for every one,** with benchmarks unchanged. Checks outside the gate (such as a screen gate) run when a package touches their area.
- **Screen checks on the deciding platform.** A gate that checks screens cites a screen-gate run on the platform the approved baselines were made on. A comparison of two runs on another platform does not count, and the gate names the gap if no such run exists.
- A refactor pull request may add tests (characterisation tests first, kept afterwards). It changes or deletes no existing test, benchmark reference or API contract without the owner's word. A guard test's allowlist key may follow a function the package splits or renames, with its reason text and assertions unchanged.
- Before merge, each package runs its touched tests plus the repo's guard tests (tests that scan the code base), even where the local gate skips the suite.
- **Before the gate,** run the whole-module review round ([GitHub](github.md)) on the round's range. Run a second whole-module pass only when more than the fix pull requests landed after its snapshot. Where sync or integration code was touched, the gate includes a live check on the test host against real accounts.
- A pattern worth preventing goes into the repo's agent instructions, if the repo keeps lessons there.

## Results

Results stay outside the app repo and are never committed: downloaded right after each batch, with the findings and a roadmap file giving each finding's state.

## Done When

- [ ] The owner started the round, on a release or pre-release tag
- [ ] The settings file has the keep-list and the hard gate
- [ ] The spending limit is set, and the owner said yes to models and cost
- [ ] Phases 0 to 3 passed
- [ ] Every package is merged or closed with its reason
- [ ] The static report before (at the tag) and after is recorded on the app's project page. Line count, complexity and maintainability figures are reported, not targeted. Line count may rise when functions are split, so the report shows functions and average complexity beside it
