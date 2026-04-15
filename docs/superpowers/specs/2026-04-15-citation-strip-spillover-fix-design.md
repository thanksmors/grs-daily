# Citation Stripping + Spillover Font Parity

**Date:** 2026-04-15
**Status:** Draft

## Problem

1. **Events (p4) render with citation markers.** Perplexity emits inline `[1]`, `[2]`, `[1, 3]` markers in its summary text. The pipeline's Gemini rewrite in `parse-briefing.py` strips these organically for p1/p2/p3, but **p4 is intentionally not rewritten**, so markers leak into the PDF.
2. **Spillover PDF bolds are heavier than the main PDF.** `typst-spillover.typ` sets body `weight: 300` but is missing `#set strong(delta: 100)`, so inline bold falls back to Typst's default +300 delta (= weight 600) instead of matching the main template's 400 (Poppins-Regular).

## Goals

- Strip `[digits]` and `[digits, digits, …]` citation markers from all user-visible staged fields at parse time.
- Make spillover inline bold match main — weight 400.

## Changes

### `parse-briefing.py`

Extend `sanitize_string` so that, after the existing blind-spot handling, it also strips citation markers. Order of operations inside the function:

1. (existing) Handle full-field `blind spot analysis` → empty/`Risk Watch`.
2. (existing) Strip trailing `, blind spots` / `& blind spots`.
3. **(new)** Remove citation markers matching `\[\d+(?:,\s*\d+)*\]` — anywhere in the string. Collapse any double spaces that result, and strip leading spaces before punctuation (`" ."` → `"."`, `" ,"` → `","`).

Use a single compiled regex `_CITATION_RE = re.compile(r"\s*\[\d+(?:,\s*\d+)*\]")` — leading-space capture avoids the `" ."` artifact without needing a second pass.

### `typst-spillover.typ`

Immediately after the `#set text(...)` block (currently ends at line ~29), add:

```typst
#set strong(delta: 100)
```

Nothing else in the spillover file changes.

### Tests

Add to `tests/test_parse_briefing.py`:

- `test_sanitize_strips_single_citation_marker` — `"Lorem ipsum.[1]"` → `"Lorem ipsum."`
- `test_sanitize_strips_multi_citation_marker` — `"Claim here.[1, 3]"` → `"Claim here."`
- `test_sanitize_strips_midstring_citation_marker` — `"Foo[2] bar."` → `"Foo bar."`
- `test_sanitize_preserves_non_citation_brackets` — `"Acme [Holdings] Inc."` unchanged (non-numeric content inside brackets must not be stripped).

## Verification

- All pytest tests pass.
- `./venv/bin/python3 parse-briefing.py --date 2026-04-15 --no-rewrite` regenerates `staged/`.
- `grep -Eo '\[[0-9]+' briefings/2026-04/2026-04-15/staged/p4.json` returns no matches.
- `typst compile` of both main and spillover exits 0.
- `pdffonts briefing-spillover.pdf | grep -i poppins` includes `Poppins-Regular` (indicating bold now resolves to 400, not 600).

## Non-Goals

- No change to raw API caches or `filtered/` — sanitation only at the parse → staged boundary.
- No change to Gemini rewrite or any other pipeline stage.
- No change to styling/layout beyond the single `#set strong` add in spillover.
