# Column Balancing (LPT) + Poppins Fonts

**Date:** 2026-04-15
**Status:** Draft

## Problem

Two issues in the briefing renderer:

1. **Column packing no longer balances well.** Current logic in `typst-common.typ` sorts subcard groups by *item count* descending, then best-fit packs them into 3 columns. Item count is a poor proxy for rendered height (a 2-item group with long summaries can be taller than a 3-item group with short ones), so columns end up uneven and content spills over unnecessarily.
2. **Poppins is declared but not available.** `typst-common.typ:13` sets `font-serif: ("Poppins", "Inter", "Helvetica Neue")`. `build.sh` restricts Typst to `--font-path fonts`, and `fonts/` contains only Newsreader TTFs. Typst silently falls back to the default, so the intended Poppins look never renders. As a side finding, `fonts/` also lacks Inter and JetBrainsMono, suggesting the existing `fetch_zip` calls have been failing silently.

## Goals

- Minimize spillover first; among packings that fit the same number of groups, pick the most balanced.
- Make Poppins actually render, in all weights used by the templates.
- Keep the public shape of `compute-layout` unchanged so callers (`typst-template.typ`, `typst-spillover.typ`) are untouched.

## Non-Goals

- No changes to category grouping, rank order, or the 3-column geometry.
- No change to which fonts are declared in `brand` — only the fetch script.
- No refinement pass beyond LPT (swap-based balancing explicitly deferred; revisit only if LPT proves insufficient in practice).

## Approach

### 1. Column balancing — Longest Processing Time (LPT)

Replace `best-fit-sort` and `pack-groups-best-fit` in `typst-common.typ` with a single LPT-based packer.

Algorithm:

1. For each group, measure its rendered height at `col-w` once; build an array of `(group, height)` pairs.
2. Sort the array by `height` descending.
3. Initialize `col-heights = (0pt, 0pt, 0pt)` and `col-groups = ((), (), ())`.
4. For each `(group, h)` in sorted order:
   - Consider columns in ascending order of current used height (the LPT rule: place next into the least-loaded column).
   - Place the group in the first column where `used + h <= avail-h`.
   - If no column fits it, append to `overflow`.
5. Return `(fitted, overflow)` in the same order `compute-layout` returns today.

Notes:

- Measurement stays inside a `context { … }` block, same as today (`measure-subcard` already requires it).
- The `+2pt` safety margin per group and `80pt` section safety margin in `compute-layout` are preserved.
- `fitted` ordering: groups should appear in the rendered PDF in placement order so Typst's column flow matches the packing. We will return `fitted` as the concatenation of `col-groups.0 + col-groups.1 + col-groups.2` (Typst's `columns(3)` fills column 1, then 2, then 3), so the user sees the exact packing we computed.

### 2. Fonts — add Poppins to `scripts/fetch-fonts.sh`

Append a Poppins section to the script that downloads all 18 static TTFs directly from the Google Fonts GitHub mirror (`github.com/google/fonts/raw/main/ofl/poppins/`):

- `Poppins-Thin.ttf`, `Poppins-ExtraLight.ttf`, `Poppins-Light.ttf`, `Poppins-Regular.ttf`, `Poppins-Medium.ttf`, `Poppins-SemiBold.ttf`, `Poppins-Bold.ttf`, `Poppins-ExtraBold.ttf`, `Poppins-Black.ttf`
- Italic counterparts: `Poppins-ThinItalic.ttf`, `Poppins-ExtraLightItalic.ttf`, `Poppins-LightItalic.ttf`, `Poppins-Italic.ttf`, `Poppins-MediumItalic.ttf`, `Poppins-SemiBoldItalic.ttf`, `Poppins-BoldItalic.ttf`, `Poppins-ExtraBoldItalic.ttf`, `Poppins-BlackItalic.ttf`

Implementation: a `for` loop over the filename list, each issuing `curl -fsSL <url> -o fonts/<name>`.

`build.sh:50-52` already gates `fetch-fonts.sh` on `fonts/` being empty, so fetch is one-time per environment. To repopulate existing checkouts, run `rm -rf fonts/* && ./scripts/fetch-fonts.sh` once.

### 3. Verification

- `./build.sh --no-fetch --date 2026-04-14` runs end-to-end without errors.
- `pdffonts briefings/2026-04/2026-04-14/briefing.pdf` lists `Poppins-*` entries.
- Visual inspection of each of the three news sections: columns end within a few lines of each other, and the overflow count is no greater than before the change.
- Inter and JetBrainsMono are also present in `fonts/` after the clean repopulate (confirms unrelated silent-fetch suspicion is resolved).

## Affected Files

- `typst-common.typ` — replace `best-fit-sort` + `pack-groups-best-fit` with LPT packer; `compute-layout` body becomes a single call.
- `scripts/fetch-fonts.sh` — add Poppins fetch loop.

## Risks

- **Measurement cost:** LPT measures each group once (same as today). No regression.
- **Column flow ordering:** Typst's `columns(3)` fills left-to-right; returning `fitted` in column order keeps the on-page layout matching the packer's intent.
- **Poppins availability:** if a specific weight 404s, the `curl -fsSL` will fail the script (via `set -euo pipefail`), surfacing the problem rather than silently skipping.
