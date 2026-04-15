# Typography & Card Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Soften the briefing's Poppins typography and subcard chrome — smaller/lighter body, lighter inline bold, white card with a light-gray hairline.

**Architecture:** Pure value edits in `typst-common.typ` (brand tokens + subcard stroke) and `typst-template.typ` (body weight + a new `#set strong(delta: 200)` rule). No logic changes.

**Tech Stack:** Typst.

**Source spec:** `docs/superpowers/specs/2026-04-15-typography-polish-design.md`

---

## File Structure

- `typst-common.typ` — modify `brand` dict (`size-body`, `subcard`), add `card-border`, update `render-subcard` stroke.
- `typst-template.typ` — update body `#set text` weight, add `#set strong(delta: 200)`.
- No other files change. Build command is `typst compile` only — no Python pipeline.

---

## Task 1: Apply all typography and card changes

**Files:**
- Modify: `typst-common.typ` (brand dict at lines ~5-29; `render-subcard` stroke at line ~154)
- Modify: `typst-template.typ` (text set rule at lines ~99-104)

- [ ] **Step 1: Read both files to confirm current state**

Run:
```bash
cd /home/claude-team/mors/grs-daily
sed -n '5,29p' typst-common.typ
sed -n '150,160p' typst-common.typ
sed -n '99,110p' typst-template.typ
```

Expected:
- `typst-common.typ:17` has `size-body:        9.5pt,`
- `typst-common.typ:11` has `subcard:    rgb("#FBFBFA"),`
- `typst-common.typ:~154` has `stroke:    0.5pt + brand.hairline,` inside `render-subcard`
- `typst-template.typ:~103` has `weight:  300,` inside the body `#set text` block

If line numbers have drifted, use the string anchors below — they're unique.

- [ ] **Step 2: Edit `typst-common.typ` — body size, subcard color, new border token**

Replace the `subcard` line in `brand`:

```typst
  subcard:    rgb("#FBFBFA"),
```

with:

```typst
  subcard:     rgb("#FFFFFF"),
  card-border: rgb("#D0D0D0"),
```

Replace the `size-body` line:

```typst
  size-body:        9.5pt,
```

with:

```typst
  size-body:        8.5pt,
```

- [ ] **Step 3: Edit `typst-common.typ` — subcard stroke uses new token**

In `render-subcard` (the outer block defining the card), change the line:

```typst
  stroke:    0.5pt + brand.hairline,
```

to:

```typst
  stroke:    0.5pt + brand.card-border,
```

**Important:** only change the outer `render-subcard` stroke. The inner label separator (inside `#block(... stroke: (bottom: 0.5pt + brand.hairline), ...)`) stays on `brand.hairline` — it's the category divider inside the card.

- [ ] **Step 4: Edit `typst-template.typ` — body weight + strong delta**

Change the body text setup block. Current:

```typst
#set text(
  font:    brand.font-serif,
  size:    brand.size-body,
  fill:    brand.ink,
  weight:  300,
)
```

to:

```typst
#set text(
  font:    brand.font-serif,
  size:    brand.size-body,
  fill:    brand.ink,
  weight:  200,
)

#set strong(delta: 200)
```

Keep the existing `#set par(...)` block exactly as-is after this change.

- [ ] **Step 5: Compile the main PDF only (no pipeline)**

Run:
```bash
cd /home/claude-team/mors/grs-daily
typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts
```

Expected: exit 0, no output (typst is quiet on success).

- [ ] **Step 6: Compile the spillover PDF**

Run:
```bash
typst compile typst-spillover.typ briefings/2026-04/2026-04-15/briefing-spillover.pdf --font-path fonts
```

Expected: either exit 0 (if there's spillover content), or a typst error about no overflow — match the behavior `build.sh:85` already tolerates. Do not treat spillover compile failure as blocking if it's the known "no spillover" case; a real panic/syntax error is a regression.

- [ ] **Step 7: Verify fonts in rendered PDF**

Run:
```bash
pdffonts briefings/2026-04/2026-04-15/briefing.pdf | grep -iE 'poppins' | awk '{print $1}' | sort -u
```

Expected: includes at least `Poppins-ExtraLight` (body at weight 200) and `Poppins-Regular` (inline bold at weight 400 — body 200 + strong delta 200). If `ExtraLight` or `Regular` is missing, the font file may not exist in `fonts/` for that weight — check `ls fonts/ | grep -i 'Poppins-ExtraLight\|Poppins-Regular'`.

- [ ] **Step 8: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add typst-common.typ typst-template.typ
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "style(typst): softer body (8.5pt/ExtraLight), lighter bold, white card w/ #D0D0D0 border"
```

---

## Self-Review Notes

- **Spec coverage:**
  - size-body 9.5→8.5 → Step 2.
  - body weight 300→200 → Step 4.
  - strong delta 200 → Step 4.
  - subcard white → Step 2.
  - card-border token + stroke swap → Steps 2 & 3.
- **Inner vs outer stroke:** Step 3 is explicit that only the outer `render-subcard` stroke changes; the label divider keeps `hairline`.
- **Non-goals respected:** no section-header, events-table, or LPT changes.
- **No placeholders.**
