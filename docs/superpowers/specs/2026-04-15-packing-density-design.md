# Packing Density & Typography Tightening

**Date:** 2026-04-15
**Status:** Draft

## Problem

After switching to LPT packing, main-briefing pages still push 2 full pages of spillover. Root cause: the atom being packed (category group of up to 3 items) is too coarse, and `compute-layout` reserves `80pt` of column height as measurement slack — an inch per page that no algorithm can use. Secondary: body and section-header sizes feel slightly off after the Poppins switch.

## Goals

- Cut spillover by freeing reserved vertical space and letting categories produce denser atoms, while keeping category repetition on a page to a visible maximum of 2 subcards.
- Tighten body text to 8pt, lift section headers to 16pt.

## Changes

All edits in `typst-common.typ`.

### Typography

- `brand.size-body`: `8.5pt` → `8pt`
- `brand.size-section`: `15pt` → `12pt`

### Grouping

- Default for `group-by-category(items, max-per-group: 3)` → `max-per-group: 5`
- No caller passes this argument today, so the default change is the whole change.

### Per-category cap during packing

Extend `pack-groups-lpt` to enforce: **at most 2 subcards of the same category fit on a page**. Any additional subcards of that category are forced into `overflow`, even if they would fit geometrically.

Implementation sketch:

```typst
let cat-counts = (:)
// ... after measurement & sorting by height desc, inside the for-loop:
let cat = m.group.category
let cat-used = cat-counts.at(cat, default: 0)
if cat-used >= 2 {
  overflow.push(m.group)
} else {
  // existing column-fit logic; on successful placement:
  cat-counts.insert(cat, cat-used + 1)
}
```

The cap check happens *before* column-fit search, so a third subcard of "Tourism" overflows even if column 2 has room.

### Safety margin

In `compute-layout`:

- `avail-h = content-h - running-h - header-h - 80pt` → `- 30pt`

This reclaims ~50pt per column (~15pt × 3 columns actually; just ~50pt of header-reserve per page). Roughly one extra subcard fits per news page.

## Non-Goals

- No change to `filter-briefings.py` or dedup logic (Jaccard already runs; further tuning is separate).
- No change to rendering (`render-subcard`, `render-news-item`) beyond what brand-token changes imply.
- No change to events page or spillover file's structure.

## Verification

- `typst compile typst-template.typ ...` and the spillover compile both exit 0.
- `pdfinfo briefings/2026-04/2026-04-15/briefing.pdf` shows 4 pages (unchanged).
- `pdfinfo briefings/2026-04/2026-04-15/briefing-spillover.pdf` page count is **less than** the prior 2 pages.
- Manual check on each news page: no category has more than 2 subcards visible.
- If the 30pt safety margin causes a visible last-line clip or overflow, bump to 50pt and re-render; do not silently push back to 80pt.

## Affected Files

- `typst-common.typ` — 5 small edits (2 tokens, 1 default arg, 1 packer extension, 1 subtraction constant).
