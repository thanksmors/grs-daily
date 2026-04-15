# Body Weight Bump

**Date:** 2026-04-15
**Status:** Draft

## Problem

Body text at Poppins weight 200 reads too thin against the white card and light border.

## Change

In `typst-template.typ`:

- Body `#set text(... weight: 200, ...)` → `weight: 300` (Poppins-Light).
- `#set strong(delta: 200)` → `#set strong(delta: 100)`, so inline bold still lands at weight 400 (Poppins-Regular) instead of rising to 500.

## Non-Goals

- No change to sizes, colors, card styling, or packing logic.

## Verification

- `typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts` exits 0.
- `pdffonts …/briefing.pdf | grep -i poppins` still lists `Poppins-Regular`; body weight now resolves to `Poppins-Light`.
