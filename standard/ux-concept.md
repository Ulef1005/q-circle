---
title: "UX Concept"
type: standard
---

# UX Concept

## Summary

Stage 7 of the [q-circle standard](app-standard.md). Before screens are built, the app has a written UX concept: a list of every
screen, the interaction rules and an offline contract. It runs before the stack decision (stage 3) and is approved as plain
black-and-white wireframes that show the functions, with no brand and no colour. The branded screens in light and dark come
in [stage 2](identity-design.md), after a working proof. The `design-builder` skill, step 2, draws the wireframes.

## Rules

- **A concept document** in `docs/ux-concept/`: navigation, the main flows, and how state is shown (synced, queued, failed).
- **A screen inventory** as a manifest file (screen, purpose, components, states), and one black-and-white wireframe per
  function in `design/mockups/`. The branded screens follow in stage 2 as `design/screens/manifest.json` and
  `design/screens/NN-<screen>/`.
- **Interaction rules.** Undo for changes that can be reversed. Confirmation only for changes that destroy something.
  Read-only controls are shown as such. A permission prompt is explained before it appears.
- **A first-run flow derives its steps from the app's data.** Each step's "done" is read from what the app holds (a source
  is connected, a key is stored, the collection is not empty). Only the user's own choices are stored (skipped, read). So
  the flow cannot claim a step that did not happen, work done on other screens counts, it resumes at the first open step and
  stays reachable after the first run.
- **A bulk action is one batch.** Where the app has a job queue, a bulk action shows as one row with its progress, its
  failures and a Cancel, not one row per item. Interactive work runs ahead of it.
- **A server-rendered page that must stay live refetches its own URL and swaps marked slots.** The server stays the one source
  of truth for what the page shows, new items appear too, and there is no second rendering of states in JavaScript and no new
  JSON endpoint just for the refresh. Back off while nothing changes (5 seconds up to 60), start again on a change or when the
  tab becomes visible, and do not poll while the page is hidden. This is the default for live admin and status views.
- **An offline contract** says which reads work offline, which writes queue and replay, what expires, and what the user sees
  meanwhile. For a PWA that means the manifest, and a service worker whose precache list covers every module the shell
  imports. API responses are never cached.
- **A resumed PWA picks up a new shell.** A resumed app does not reload by itself, so an installed app can keep running the
  old shell after a deploy. The page checks for a new service worker when it returns to the foreground and reloads once on
  `controllerchange`. A test proves that an open page on the old shell ends on the new one with one reload.
- **A wait says what is happening.** Over 1 second, the app shows what it is doing. Over 10 seconds, it shows its steps or its
  progress and can be cancelled. A wait that people can follow feels shorter than an empty one.
- **Every tap answers within 0.1 seconds.** The control looks pressed or changed at once, before any answer from the network.
- **The platform's patterns first.** Navigation, gestures and menus follow what people know: Apple's Human Interface Guidelines on
  iPhone and iPad, [Material 3](https://m3.material.io/) on Android. They guide patterns, sizes and behaviour; the app's own design
  decides the look. Never copy Apple's fonts, symbols or design kits into an app: their licence covers Apple platforms only. A new
  pattern needs one line in the concept that says why.
- **Each screen shows what is needed now.** The manifest names its main actions. What is rarely used sits behind "More" or in a box
  that folds.
- **A speed budget in the gate.** On the test machine, the main screens show their first content in under 2.5 seconds (LCP) and
  answer a tap in under 200 ms (INP). The rendered tests in `scripts/check.sh` measure it. A screen over budget fails, or carries an
  exception with an end date.
- **An accessibility baseline:** labelled controls, focus returning to where the user was, 44 px touch targets, reduced
  motion. axe-core runs on every approved screen, light and dark, and a serious or critical finding fails the gate. What it cannot
  check, such as the order of focus, is checked by hand. Record what was checked in a browser and what was not.
- **An app that already works** may skip the wireframes. The owner chooses, and the skip is written down with the owner's
  words.

## Done When

- [ ] Concept document and screen manifest are written, and the owner approved the wireframes in writing
- [ ] The offline contract is written, and the service worker matches it
- [ ] Waits over 1 second are explained, over 10 seconds with progress and Cancel; a tap answers within 0.1 seconds
- [ ] New patterns have a reason, and each screen's main actions are in the manifest
- [ ] The speed budget and axe-core run in the gate
- [ ] The accessibility baseline is checked, and what is unverified is named
