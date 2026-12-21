---
title: "Idea and Spec"
type: standard
---

# Idea and Spec

## Summary

Stage 1 of the [q-circle standard](app-standard.md). An app starts as a plan on a project page, and the spec lives there. The
repo carries a pointer to that spec, plus the exact contracts that only make sense next to the code. The stage ends when
the owner has approved the plan and has set the app's goal, its measure and its scope.

## Rules

- **Plan first.** `/app-new` (Part 1) writes the project page, the app page and the product variation. `/project-review`
  stress-tests the plan on a cleared context. Nothing is built before the owner approves the plan.
- **The spec lives on the project page:** use cases, scope, phases with checks you can verify, and the open questions. The
  README's first paragraph says what the app does and links the spec.
- **Contracts live beside the code.** An interface that other systems depend on (an API shape, an import format) gets a
  versioned contract file in the repo, for example `CONTRACT.md`, with a dated note for every change.
- **Open decisions are listed, not assumed.** A provisional choice is marked provisional in the README until it is decided.
- **Two things are decided here, not later.** First, where the repo lives: on GitHub, private, until the app is released.
  Second, whether an open-source release is intended ([OSS release](oss-release.md)). Both go on the project page.
- **Goal, measure and scope are set before the stage ends.** `/app-new` creates the product variation
  `roles/product/<app>/product-<app>.md` with a `Goal and Measure` section and a `Scope` section, each reading "Not set yet".
  The owner sets them in a session, and the decision log records the owner's words. The stage does not finish while one is
  unset. An app that is already past this stage sets them at the product session's first start. An app with no goal and no
  measure cannot be judged at a milestone gate.
- **The app page exists from here.** `/app-new` creates `wiki/apps/<app>-app.md` beside the project page, with the stages as
  its status table. The project page keeps the phases. The stages are a checklist, not a plan.
- **A discovery document sits beside the variation:** `roles/product/<app>/product-<app>-discovery.md`. It holds the
  evidence behind each rating and behind the order of the milestones, so a rating can be challenged later against what it
  rested on. It holds reasons and links, never a copy of an issue or a milestone.

## Done When

- [ ] The project page is written, reviewed and approved by the owner
- [ ] The README's first paragraph states the purpose and links the project page
- [ ] Each interface that other systems use has a versioned contract file
- [ ] Open decisions are listed in the README
- [ ] Repo home and open-source intent are decided on the project page, and the app page exists
- [ ] The product variation exists, and the owner has set its goal, measure and scope
