# Design check

The check in the Definition of Done for any change to q-circle's website or `design/`. A pull request that touches `site/` or `design/` answers each point.

## SUCCESS (Hichert), the governing rules

- [ ] **Say:** each changed page conveys one message; its title or claim states it; one primary action.
- [ ] **Unify:** the same thing looks and is named the same everywhere (station, zone, role, handoff, decision log); no new variant for an existing meaning.
- [ ] **Condense:** dense without clutter; the top bar stays thin.
- [ ] **Check:** visually honest: contrast passes, counts come from `stations.json`, no number implies more than the data.
- [ ] **Express:** the right row, card, bar or command block for the job.
- [ ] **Simplify:** nothing decorative; no shadow, gradient, icon or label without a job.
- [ ] **Structure:** content in the order of the loop and of the task, on the grid.

## Approval

- [ ] Every page, component, icon or base asset shown is approved in writing and has its line in [APPROVALS.md](APPROVALS.md); a new or changed one went through a review round first.
- [ ] `python3 design/sources/frames_check.py` passes: every committed frame and site page is exactly what `design/sources/` makes. A difference is rebuilt or taken to a review round, never committed by hand.
- [ ] No gap is recorded as an exception in the skill or the docs. A gap is an issue.

## Content

- [ ] Frames and pages use synthetic examples only (issue #42, the reading list); no real personal data, no private repo or app names.
- [ ] Third-party names and marks (GitHub, Claude) appear only as plain words, never altered and never as part of q-circle's mark.

## q-circle's own rules

- [ ] The person in the loop is "you" on the site and "the user" in `agent-guide.md`; no person is named (the build's private-name check passes).
- [ ] Sentence case; labels and commands keep their exact spelling; every command is valid shell, placeholders included.
- [ ] Role colours mark roles only; done is the success green, waiting is your colour; no new colour without a token.
- [ ] Icons from `design/icons/` only, always beside a word, `aria-hidden`.
- [ ] A page that does not exist yet is listed and tagged, never a dead link.

## Both themes and every size

- [ ] Checked in light and dark, the logo included.
- [ ] Checked at 390 and 1280, and at 320 and 375 with the longest content: nothing runs past the right edge (`shoot.py` reports overflow-x).
- [ ] Every text pair passes 4.5:1 (3:1 at 24 px and up): `python3 design/sources/tokens.py check design`.

## Use

- [ ] Every control is a 44 px target with a visible focus ring and a pressed state.
- [ ] Animations stop for `prefers-reduced-motion` and never carry the only copy of a message.
