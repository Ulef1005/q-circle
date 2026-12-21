# The review page

One private page per app. Every round is a new version of the same page, so the owner keeps one link. In Claude Code, publish it as
an artifact. Without artifacts, build a local HTML file and send the owner its path. Pictures are files next to the page, never inside
it as `data:` text.

## At the top

- The app, the step, the round and the date
- What you ask the owner for
- The open questions, each with your recommendation

## Then one section per item

- **The picture.** For a screen: light mode, once at phone width and once on a desktop. Next to it the screen as it is today, if there
  is one. If the function has shipped, list every difference between the picture and the app, so that the owner can choose.
- **One line:** what it is and what it follows from.
- **A badge:** *from the approved design*, *my suggestion*, *changed since round N* or *approved*.
- **The seven rules:** passed, or the rule it breaks and why.

## What the owner approves

Two views per screen. The rest follows from them without another question: dark mode, the other widths and the states they imply. Where
the two views leave something open, choose, and write the choice into `APPROVALS.md` as "derived, not approved". A change to what the two
views show goes back to the owner.

## The answer

The owner answers in writing, for each item or for the round: "the top bar is approved", "change the empty state". Approved items move into
`design/` with their line in `APPROVALS.md`. The others go into the next round.

## Between rounds

- Build the page again from `design/sources/`. Approved items must come out the same, byte for byte.
- Keep the old pictures of what changed.
- Give every inline SVG its own id prefix. Two pictures that use the same id on one page show the same drawing.
