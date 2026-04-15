# Column Balancing (LPT) + Poppins Fonts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix column imbalance and missing Poppins font in the daily briefing renderer.

**Architecture:** Replace the item-count-sorted best-fit packer in `typst-common.typ` with a Longest-Processing-Time (LPT) packer that sorts subcard groups by measured height and assigns each to the currently-shortest column. Separately, extend `scripts/fetch-fonts.sh` to download all Poppins weights so Typst can resolve `brand.font-serif`.

**Tech Stack:** Typst 0.x, Bash, curl, existing Python pipeline (unchanged).

**Source spec:** `docs/superpowers/specs/2026-04-15-column-balancing-and-fonts-design.md`

---

## File Structure

- `scripts/fetch-fonts.sh` — **modify**: append a Poppins fetch loop that downloads 18 static TTFs from Google Fonts' GitHub mirror.
- `typst-common.typ` — **modify**: replace `best-fit-sort` (lines 110-115) and `pack-groups-best-fit` (lines 185-213) with a single LPT packer `pack-groups-lpt`; update `compute-layout` (lines 217-226) to call it.
- `fonts/` — **regenerated** by running `fetch-fonts.sh` with the directory cleared.

No other files change. `typst-template.typ`, `typst-spillover.typ`, and the Python pipeline are untouched.

---

## Task 1: Add Poppins fetch to `scripts/fetch-fonts.sh`

**Files:**
- Modify: `scripts/fetch-fonts.sh` (append before the final `echo "[fonts] installed:"` block)

- [ ] **Step 1: Read the current script to confirm insertion point**

Run: `cat scripts/fetch-fonts.sh`

Expected: the file ends with a JetBrains Mono `fetch_zip` call followed by an `echo "[fonts] installed:"` line. We insert the Poppins block **between** the JetBrains Mono call and the final echo.

- [ ] **Step 2: Append the Poppins fetch block**

Modify `scripts/fetch-fonts.sh` — insert this block immediately after the JetBrains Mono `fetch_zip` call and immediately before the final `echo "[fonts] installed:"` line:

```bash
# Poppins (serif display — all 18 static weights + italics)
echo "[fonts] downloading Poppins (all weights)"
POPPINS_BASE="https://raw.githubusercontent.com/google/fonts/main/ofl/poppins"
for name in \
  Poppins-Thin.ttf \
  Poppins-ThinItalic.ttf \
  Poppins-ExtraLight.ttf \
  Poppins-ExtraLightItalic.ttf \
  Poppins-Light.ttf \
  Poppins-LightItalic.ttf \
  Poppins-Regular.ttf \
  Poppins-Italic.ttf \
  Poppins-Medium.ttf \
  Poppins-MediumItalic.ttf \
  Poppins-SemiBold.ttf \
  Poppins-SemiBoldItalic.ttf \
  Poppins-Bold.ttf \
  Poppins-BoldItalic.ttf \
  Poppins-ExtraBold.ttf \
  Poppins-ExtraBoldItalic.ttf \
  Poppins-Black.ttf \
  Poppins-BlackItalic.ttf
do
  curl -fsSL "${POPPINS_BASE}/${name}" -o "fonts/${name}"
done
```

- [ ] **Step 3: Clear `fonts/` and run the script end-to-end**

Run:
```bash
rm -rf fonts/* && ./scripts/fetch-fonts.sh
```

Expected: script completes with exit code 0 and prints a final listing. If any `curl` fails, `set -euo pipefail` at the top of the script will abort — investigate the URL rather than papering over it.

- [ ] **Step 4: Verify all expected fonts landed**

Run:
```bash
ls fonts/ | grep -E '^Poppins-.*\.ttf$' | wc -l
ls fonts/ | grep -E '^Newsreader.*\.ttf$' | wc -l
ls fonts/ | grep -iE '^inter.*\.(ttf|otf)$' | wc -l
ls fonts/ | grep -iE '^jetbrainsmono.*\.(ttf|otf)$' | wc -l
```

Expected:
- 18 Poppins files
- 2 Newsreader files
- ≥1 Inter file (if this is 0, the Inter zip fetch is broken — flag it; do not mask it)
- ≥1 JetBrainsMono file (if 0, same — flag it)

- [ ] **Step 5: Commit**

```bash
git add scripts/fetch-fonts.sh
git commit -m "feat(fonts): fetch all Poppins weights in fetch-fonts.sh"
```

---

## Task 2: Replace item-count best-fit with LPT packer in `typst-common.typ`

**Files:**
- Modify: `typst-common.typ` — remove `best-fit-sort` (lines 110-115), replace `pack-groups-best-fit` (lines 185-213), update `compute-layout` (lines 217-226)

- [ ] **Step 1: Read the current file to confirm line numbers**

Run: `sed -n '108,226p' typst-common.typ`

Expected: `best-fit-sort` at 112-115, `pack-groups-best-fit` at 189-213, `compute-layout` at 217-226. If lines have shifted, adjust the edit accordingly — the function names are the anchors.

- [ ] **Step 2: Remove `best-fit-sort`**

Delete lines 110-115 from `typst-common.typ`:

```typst
// Sort subcard groups in best-fit decreasing order (largest first).
// Best-fit packing will place each group in the column with most remaining space.
#let best-fit-sort(groups) = {
  let sorted = groups.sorted(key: g => g.items.len())
  sorted.rev()
}
```

(No replacement — this helper is absorbed into the new packer.)

- [ ] **Step 3: Replace `pack-groups-best-fit` with `pack-groups-lpt`**

Replace the entire `pack-groups-best-fit` function (the block starting at `// Pack subcard groups into 3 columns using best-fit decreasing.` through the closing `}` of the function) with:

```typst
// Pack subcard groups into 3 columns using Longest-Processing-Time (LPT).
// 1. Measure every group's rendered height at col-w.
// 2. Sort by height descending.
// 3. For each group, place it in the column with the least used height
//    that still has room; overflow if none fit.
// Returns (fitted, overflow) where `fitted` is ordered column-by-column
// (col 0 first, then col 1, then col 2) so Typst's columns(3) layout
// matches the computed packing.
#let pack-groups-lpt(groups, avail-h) = {
  // 1. Measure each group once.
  let measured = groups.map(g => (group: g, h: measure-subcard(g) + 2pt))

  // 2. Sort by height descending.
  let sorted = measured.sorted(key: m => m.h).rev()

  // 3. LPT placement.
  let col-heights = (0pt, 0pt, 0pt)
  let col-groups = ((), (), ())
  let overflow = ()
  for m in sorted {
    // Find column indices sorted by current used height ascending.
    let idx = (0, 1, 2).sorted(key: i => col-heights.at(i))
    let placed = false
    for i in idx {
      if col-heights.at(i) + m.h <= avail-h {
        col-heights.at(i) += m.h
        col-groups.at(i).push(m.group)
        placed = true
        break
      }
    }
    if not placed {
      overflow.push(m.group)
    }
  }

  // Concatenate columns in order so Typst's columns(3) fills them as packed.
  let fitted = col-groups.at(0) + col-groups.at(1) + col-groups.at(2)
  (fitted, overflow)
}
```

- [ ] **Step 4: Update `compute-layout` to call the new packer**

Replace the body of `compute-layout` (lines 217-226 in the current file) so the last two lines read:

```typst
  let groups = group-by-category(source.news_items)
  pack-groups-lpt(groups, avail-h)
```

The full updated function should look like:

```typst
#let compute-layout(num, source) = {
  let header = section-header-content(num, source)
  let header-h = measure(header).height
  // Subtract running header + section header + safety margin (measurement drift)
  let avail-h = content-h - running-h - header-h - 80pt

  let groups = group-by-category(source.news_items)
  pack-groups-lpt(groups, avail-h)
}
```

- [ ] **Step 5: Build the briefing against a known-cached day and confirm it compiles**

Run:
```bash
./build.sh --no-fetch --date 2026-04-14
```

Expected: exit code 0, prints `Done: briefings/2026-04/2026-04-14/briefing.pdf (N pages)`. No Typst errors about undefined functions.

If Typst complains about `best-fit-sort` being undefined, you missed a caller — grep for it: `grep -n best-fit-sort typst-*.typ` should return no matches.

- [ ] **Step 6: Verify Poppins now resolves in the rendered PDF**

Run:
```bash
pdffonts briefings/2026-04/2026-04-14/briefing.pdf | grep -i poppins
```

Expected: at least one line containing `Poppins`. If empty, either the fonts are missing from `fonts/` (re-run Task 1 Step 3) or Typst isn't finding them (confirm `build.sh` still passes `--font-path fonts`).

- [ ] **Step 7: Visual check — balance and spillover**

Open `briefings/2026-04/2026-04-14/briefing.pdf` and each of the three news-section pages. Compare against the previous render (e.g. `git stash` + rebuild if a baseline is needed, then restore).

Expected:
- Columns on each news page end within a few lines of each other.
- Overflow (spillover PDF) count is ≤ the previous render.
- No visible regression in typography or subcard rendering.

If columns are *worse* balanced than before, capture the measured heights by temporarily adding `#repr(measured)` inside `pack-groups-lpt` and re-running — do not mask the problem with a refinement pass; fix the root cause.

- [ ] **Step 8: Commit**

```bash
git add typst-common.typ
git commit -m "feat(typst): replace item-count best-fit with LPT column packer"
```

---

## Task 3: Final verification

**Files:** none modified.

- [ ] **Step 1: Run the full pipeline on today's cached day**

Run:
```bash
./build.sh --no-fetch --date 2026-04-14
```

Expected: same as Task 2 Step 5 — clean build, page count sensible.

- [ ] **Step 2: Confirm no stale references to the old packer**

Run:
```bash
grep -rn 'best-fit-sort\|pack-groups-best-fit' . --include='*.typ'
```

Expected: no matches.

- [ ] **Step 3: Confirm Poppins is in the font list declared by the template**

Run:
```bash
grep -n 'Poppins' typst-common.typ
```

Expected: one match at `font-serif:` — the declaration we kept. No changes needed.

- [ ] **Step 4: Spot-check one more cached day if available**

Run:
```bash
ls briefings/
```

Pick any other dated folder with a cached `raw/` dir and re-run `./build.sh --no-fetch --date <that-date>`. Expected: clean build, balanced columns.

- [ ] **Step 5: No commit needed** — this task is pure verification.

---

## Self-Review Notes

- **Spec coverage:** Section 1 of spec (LPT) → Task 2. Section 2 (fonts) → Task 1. Section 3 (verification) → Task 3 + Task 2 Steps 6-7.
- **Ambiguity check:** `fitted` ordering is explicit (column-major concat). Measurement stays inside `context { … }` because `compute-layout` is already invoked from `context` in `typst-template.typ:15` — no change needed.
- **Risks flagged:** Inter/JetBrainsMono silent-fetch issue is surfaced in Task 1 Step 4 rather than being "fixed" silently — matches the spec's non-goal list.
