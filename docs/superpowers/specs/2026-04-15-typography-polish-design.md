# Typography & Card Polish

**Date:** 2026-04-15
**Status:** Draft

## Problem

After enabling Poppins, several visual values no longer feel right:

- Body text is too dense (9.5pt regular-weight).
- Inline bold (`**...**` → `strong`) renders at weight ~600 against a 300-weight body — too heavy.
- Subcard background (`#FBFBFA`) and dark border (`#5A5A58`) together read as too boxed/heavy.

## Goals

Make the body lighter and smaller, soften bold, and turn the subcard into a white card with a light gray hairline.

## Changes

All edits are to `typst-common.typ` and `typst-template.typ`.

### `typst-common.typ`

- `brand.size-body`: `9.5pt` → `8.5pt`
- `brand.subcard`: `rgb("#FBFBFA")` → `rgb("#FFFFFF")`
- Add `brand.card-border: rgb("#D0D0D0")` (new entry, used only by `render-subcard` stroke).
- `render-subcard` stroke: `0.5pt + brand.hairline` → `0.5pt + brand.card-border`. The inner "category" separator line (stroke on the label block) stays on `brand.hairline` so that division remains visible.

### `typst-template.typ`

- Body `#set text(weight: 300, ...)` → `weight: 200` (Poppins ExtraLight).
- Add `#set strong(delta: 200)` near the other `#set` rules so inline bold lands at weight 400 (Poppins Regular), not the Typst default of +300 on top of a 200 base.

## Non-Goals

- No change to section headers (15pt / weight 500).
- No change to the events-table row styling.
- No change to mono or sans fonts.
- No change to the packing logic just landed in LPT.

## Verification

- `typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts` exits 0.
- `typst compile typst-spillover.typ briefings/2026-04/2026-04-15/briefing-spillover.pdf --font-path fonts` exits 0 (or cleanly errors out if no spillover; match existing `build.sh` behavior).
- `pdffonts …/briefing.pdf` shows `Poppins-ExtraLight`, `Poppins-Regular` entries in addition to whatever the section headers use.
- Visual check: body feels airier, bold no longer "thuds," subcards read as white with a faint divider.

## Affected Files

- `typst-common.typ` — 3 value changes + 1 new brand key.
- `typst-template.typ` — 1 weight change + 1 new `#set` rule.
