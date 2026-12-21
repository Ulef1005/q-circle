---
title: "App docs: screenshots"
type: standard
---

# App docs: screenshots

## Summary

How the screenshots of an app's docs are made, annotated, named and shown. Every tutorial shot exists for a desktop and a phone screen, in light and dark, with numbered call-outs. A script makes them from a demo world of real pictures, and no shot shows a missing-picture tile. The hub is [App docs standard](app-docs-standard.md).

## What gets a shot

- **Tutorials** carry annotated shots, one per step that is about a screen. **How-tos** get plain cropped shots, no call-outs.
- **Four captures per shot:** a desktop shot (a 1024 CSS px viewport at device scale 2, so a 2048 px file) and a phone shot (390 px), each in light and dark. The docs column is only about 700 to 800 px wide, so a wider capture would shrink further. A mobile-first app may be phone-only.
- **Cropped** to the area the step is about: the union of the crop selectors plus 28 px. A list shows the first rows the step needs, not all of them.

## How they are shown

- Each shot is a `<picture data-app-screens>`: the phone shot as a `<source media="(max-width: 600px)">`, the desktop shot as the `<img>` (with `#only-light` or `#only-dark`). The reader's screen picks.
- A small switch (**Match my screen**, **Desktop**, **Phone**; `docs/assets/screens.js`) serves a reader who uses the app on another device. The choice stays in that browser. Without scripts, the media query still picks.
- A phone shot shown on a wide screen stays phone-sized (300 px).
- **File name:** `tut-<name>-<layout>-<width>-<theme>.png`, for example `tut-add-phone-390-dark.png`. A shot always has all four files.
- **Alt text** says what the picture shows, including what each call-out marks, and ends with a full stop. It never starts "Screenshot of" and never names the layout, because the reader may see either.

## Call-outs

- **Style:** the element ringed in the app's accent colour, with an ink disc and paper digits at its top left corner. In dark mode the disc is paper with ink digits; the page's tokens do the inversion.
- **How they are drawn:** as HTML overlays at capture time, from each element's box, after the fonts have loaded and the viewport has its final size. Nothing depends on timing. A mark is a selector and a number.
- **Placement.** The default is the box's top left corner. Where that would cover the first characters of a text line, the mark says `right` (the disc after the box) or `above` (the disc above it). Mark a box with padding, such as a button, a bar or a field, in preference to a bare text line.
- **Inside a modal dialog.** A dialog opened with `showModal()` lives in the browser's top layer, which hides overlays added to the page body. A mark whose element sits in a modal dialog is drawn inside that dialog. A sheet or dialog shot shows the sheet alone over a plain background, because the rows behind it would otherwise fall inside the crop.
- **A call-out marks something the reader can use.** It never sits on a disabled control.

## Pictures

- **Real pictures, no placeholders.** The shots show the real pictures of the demo world. A missing picture is fetched, or another item is chosen. A stand-in picture of another item is not a fix. If the pictures are not under the app's licence, a notice beside them says so.
- **A real-data demo world needs a picture for every item a captured screen shows.** List the items first, send the list to whoever owns the pictures, and prefer screens that need only the primary pictures.
- **The capture fails on any missing-picture tile.** The detector knows every tile shape the app draws, not only the main one: a "No image" text, a picture box without an image, and a tile that holds only a number. It also fails on a picture that did not load. It ignores elements that are not rendered, such as the inside of a closed `<details>`. Every crop selector must match something visible. The message names the item, so the picture can be added. When a screen draws a new tile shape, add the shape to the detector in the same change.
- **Not a missing picture:** a tile the design draws on purpose, such as a plain icon. A tile that shows a picture when one exists and a label when it does not is a placeholder, even if the label is a word like "sheet".

## Making and regenerating

- **A script of the app's own makes them** from its demo world. The world is clock-frozen and seeded, so a screen is the same every run.
- **Regenerate** when a screen changes, in the change that changes it.
- **The binding check is Linux CI.** A CI job renders every tutorial shot twice and fails unless the two sets are byte-identical. Linux and macOS differ by a pixel, and a large macOS batch can differ by a few bytes, so a local run is not the authority.
- **Open every picture before handing it over,** light and dark, desktop and phone. The checks do not see a call-out hidden behind a sheet or sitting on a digit.

## Done When

- [ ] Tutorials have annotated shots in four captures; how-tos have plain cropped shots
- [ ] `<picture data-app-screens>` with the phone source and the desktop image; the switch on the site
- [ ] `tut-<name>-<layout>-<width>-<theme>.png` names, all four files present; alt text without the layout
- [ ] Call-outs in the ink-and-accent style, drawn by the script; no mark on text it would cover, none on a disabled control
- [ ] Real pictures only, with a licence notice beside them where needed
- [ ] The capture fails on every tile shape the app draws; the picture list was sent before the shot was made
- [ ] The byte-identical check passes on Linux CI
- [ ] Every picture opened and looked at
