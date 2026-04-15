# Packing Density & Typography Tightening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reduce spillover by freeing reserved column space, densifying category groups, and capping same-category repeats — while tightening body/header typography.

**Architecture:** Five small edits in `typst-common.typ`: two brand tokens, one default arg, one subtraction constant, and a ≤10-line extension to `pack-groups-lpt` that enforces a per-category cap of 2 subcards per page.

**Tech Stack:** Typst only. No Python changes.

**Source spec:** `docs/superpowers/specs/2026-04-15-packing-density-design.md`

---

## File Structure

- `typst-common.typ` — 5 edits across existing functions. No new functions, no new files.

No test file changes (Typst isn't unit-tested in this project; verification is PDF inspection).

---

## Task 1: Tighten body and section-header sizes

**Files:**
- Modify: `typst-common.typ` (brand dict, around lines 17 and 19)

- [ ] **Step 1: Confirm current values**

Run:
```bash
cd /home/claude-team/mors/grs-daily
grep -n 'size-body\|size-section' typst-common.typ | head
```

Expected: `size-body:        8.5pt,` and `size-section:     15pt,` in the brand dict.

- [ ] **Step 2: Edit size-body**

Change:
```typst
  size-body:        8.5pt,
```
to:
```typst
  size-body:        8pt,
```

- [ ] **Step 3: Edit size-section**

Change:
```typst
  size-section:     15pt,
```
to:
```typst
  size-section:     12pt,
```

- [ ] **Step 4: Do NOT commit yet** — typography and packing changes commit together after verification in Task 4.

---

## Task 2: Increase default group size and tighten safety margin

**Files:**
- Modify: `typst-common.typ` — `group-by-category` default arg (around line 86), `compute-layout` margin (around line 221)

- [ ] **Step 1: Edit `group-by-category` default**

Change the signature:
```typst
#let group-by-category(items, max-per-group: 3) = {
```
to:
```typst
#let group-by-category(items, max-per-group: 5) = {
```

No other change to this function.

- [ ] **Step 2: Edit `compute-layout` safety margin**

Inside `compute-layout`, change:
```typst
  let avail-h = content-h - running-h - header-h - 80pt
```
to:
```typst
  let avail-h = content-h - running-h - header-h - 30pt
```

- [ ] **Step 3: Do NOT commit yet** — combined commit in Task 4.

---

## Task 3: Enforce per-category cap of 2 subcards per page in `pack-groups-lpt`

**Files:**
- Modify: `typst-common.typ` — `pack-groups-lpt` function

- [ ] **Step 1: Read current `pack-groups-lpt`**

Run:
```bash
sed -n '180,220p' typst-common.typ
```

Expected: `pack-groups-lpt` currently measures each group, sorts desc by height, and for each measured item iterates column indices sorted by used-height ascending; places in the first column that fits, else overflow.

- [ ] **Step 2: Add category-count tracking and cap**

Replace the body of `pack-groups-lpt` so the full function reads:

```typst
// Pack subcard groups into 3 columns using Longest-Processing-Time (LPT).
// 1. Measure every group's rendered height at col-w.
// 2. Sort by height descending.
// 3. Enforce per-category cap (max 2 subcards of the same category per page).
// 4. For each group, place it in the column with the least used height
//    that still has room; overflow if none fit.
// Returns (fitted, overflow) where `fitted` is ordered column-by-column
// (col 0 first, then col 1, then col 2) so Typst's columns(3) layout
// matches the computed packing.
#let pack-groups-lpt(groups, avail-h) = {
  // 1. Measure each group once.
  let measured = groups.map(g => (group: g, h: measure-subcard(g) + 2pt))

  // 2. Sort by height descending.
  let sorted = measured.sorted(key: m => m.h).rev()

  // 3. LPT placement with per-category cap.
  let col-heights = (0pt, 0pt, 0pt)
  let col-groups = ((), (), ())
  let overflow = ()
  let cat-counts = (:)
  for m in sorted {
    let cat = m.group.category
    let cat-used = cat-counts.at(cat, default: 0)
    if cat-used >= 2 {
      // Category cap reached for this page — defer remaining chunks.
      overflow.push(m.group)
      continue
    }
    // Find column indices sorted by current used height ascending.
    let idx = (0, 1, 2).sorted(key: i => col-heights.at(i))
    let placed = false
    for i in idx {
      if col-heights.at(i) + m.h <= avail-h {
        col-heights.at(i) += m.h
        col-groups.at(i).push(m.group)
        cat-counts.insert(cat, cat-used + 1)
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

Key differences from the previous version:
- A `cat-counts` dict tracks how many subcards of each category have been placed so far.
- Before the column-fit search, if `cat-counts[cat] >= 2`, the group skips straight to `overflow`.
- On successful placement, `cat-counts[cat]` increments.

- [ ] **Step 3: Do NOT commit yet** — combined commit next.

---

## Task 4: Render and verify

**Files:** none modified in this task; it runs the pipeline and validates.

- [ ] **Step 1: Compile main PDF**

Run:
```bash
cd /home/claude-team/mors/grs-daily
typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts
```

Expected: exit 0, silent.

- [ ] **Step 2: Compile spillover PDF**

Run:
```bash
typst compile typst-spillover.typ briefings/2026-04/2026-04-15/briefing-spillover.pdf --font-path fonts
```

Expected: exit 0 if there's still overflow; or a benign "no content" failure if overflow is now empty.

- [ ] **Step 3: Record page counts**

Run:
```bash
pdfinfo briefings/2026-04/2026-04-15/briefing.pdf 2>/dev/null | grep ^Pages
pdfinfo briefings/2026-04/2026-04-15/briefing-spillover.pdf 2>/dev/null | grep ^Pages
```

Expected:
- Main: 4 pages (unchanged — section count is fixed).
- Spillover: fewer than 2 pages (the prior value). **1 page or 0 pages is success; 2 pages means the change did not reduce spillover and should be investigated before committing.**

- [ ] **Step 4: Visual spot-check**

Open `briefing.pdf`. For each of the three news pages (pages 1, 2, 3), confirm:

- No category label appears more than twice on the page.
- No column's content visibly runs past the footer area (indicating the reduced 30pt margin still leaves enough slack).
- Section-header size feels right (12pt).
- Body text size feels right (8pt).

If content clips past the footer, change `- 30pt` to `- 50pt` in `compute-layout` and re-render before committing.

- [ ] **Step 5: Commit all four changes together**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add typst-common.typ
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(typst): denser packing (max-per-group 5, 30pt margin, per-category cap 2) + 8pt body/12pt headers"
```

Note: Tasks 1-3 intentionally defer their commits so the whole change ships in one reviewable patch — the four edits are interdependent (shrinking margin alone could cause clipping; enlarging groups alone may make spillover worse without the cap; typography tweaks are low-risk cosmetic and share the patch).

---

## Self-Review Notes

- **Spec coverage:**
  - size-body 8.5→8pt → Task 1.
  - size-section 15→12pt → Task 1.
  - max-per-group default 3→5 → Task 2.
  - 80pt→30pt margin → Task 2.
  - Per-category cap of 2 → Task 3.
  - Render verification w/ spillover-count check → Task 4.
  - Dial-back fallback (50pt if clipping) → Task 4 Step 4.
- **Type consistency:** `cat-counts` dict methods (`.at(..., default: ...)`, `.insert(...)`) are Typst-native dict APIs used correctly.
- **No placeholders.**
- **No Python changes** — confirmed; spec's non-goals respected.
