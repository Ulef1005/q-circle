# Design check

Every pull request that changes __APP_TITLE__'s screens or `design/` answers these points.

## The seven rules

- [ ] **Say:** each changed screen has one message, its title says it, and there is one main action.
- [ ] **Unify:** the same thing looks the same and has the same name everywhere.
- [ ] **Condense:** the content fills the screen, not the frame around it.
- [ ] **Check:** nothing misleads: contrast passes, bars start at zero, scales are shared.
- [ ] **Express:** the right control, list, table or chart for the job.
- [ ] **Simplify:** no shadow, gradient, icon or label without a job.
- [ ] **Structure:** the content is in the order of the task, on the grid.

## Approval

- [ ] Every screen, component or logo shown has its line in [APPROVALS.md](APPROVALS.md). A new or changed one went through a
      review round first.
- [ ] The built app matches its approved screens: the screenshot check in `scripts/check.sh` passes.
- [ ] A gap between the app and its design is an issue, not an exception.

## Content

- [ ] Committed screens show made-up content only: no real names, health, money or places, no text or images of others.
- [ ] Every image has a loading state and a failed state. Photos are not inverted in dark mode.

## Themes, sizes and use

- [ ] Checked in light and dark, the logo too.
- [ ] Checked at 390 and the app's wider sizes, and at 320 and 375 with the longest content: nothing runs past the right edge.
- [ ] Every text has a contrast of 4.5:1 (3:1 from 24 px).
- [ ] Every control is at least 44 px, with a visible focus and a pressed state.
- [ ] Every empty state says what is empty and offers one way on.

## __APP_TITLE__'s own rules

- [ ] <the rules in BRAND.md that a change breaks most easily>
