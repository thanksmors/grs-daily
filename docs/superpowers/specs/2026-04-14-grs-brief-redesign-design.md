# Morning Intelligence — Briefing Redesign

**Date:** 2026-04-14
**Status:** Design (pending implementation)

## Goal

Replace the legacy Markdown→Quarto→Typst pipeline with a pure JSON→Typst pipeline that produces a printer-friendly, editorial-minimalist briefing PDF from four daily JSON inputs. CEO priorities: clear section labels and groupings, readable body text, no decorative cruft.

## Inputs

Four JSON files dropped into the project root each day, named `p1-YYYYMMDD.json`, `p2-YYYYMMDD.json`, `p3-YYYYMMDD.json`, `p4-YYYYMMDD.json`. (The current naming is inconsistent — `p1- 20260414.json` has a stray space; the parser must tolerate optional whitespace and either `-` or no separator before the date.)

- **p1, p2, p3** — news items. Schema: `digest_section` (string), `news_items` (array of `{rank, published_date, headline, category, summary, sources[]}`).
- **p4** — events. Schema: `digest_section` (string), `events_and_opportunities` (array of `{rank, name, type, announcement_date, event_date, location, summary, link}`).

## Section order in output

Reordered from input numbering for editorial flow:

| § | Source | Section title | Page |
|---|---|---|---|
| 01 | p2 | Philippine Core Operations & Finance | 1 |
| 02 | p3 | Philippine Real Estate & Tourism Assets | 1 |
| 03 | p1 | Global Macro, Vietnam & Risk Watch | 2 |
| 04 | p4 | Strategic Expos, Trade Events & Export Opportunities | 2 |

A forced `pagebreak()` precedes §03 to guarantee global content starts on page 2. §04 flows immediately after §03 on the same page; if the table overflows, Typst handles spillover naturally to page 3.

## Pipeline architecture

Pure JSON → Typst. Quarto and the Pandoc Lua filter are removed entirely.

```
p[1-4]-YYYYMMDD.json
        │
        ▼
parse-briefing.py     (sanitize + normalize + stage)
        │
        ▼
assets/p1.json, p2.json, p3.json, p4.json, brief-meta.json
        │
        ▼
typst-template.typ    (reads JSON, renders sections directly)
        │
        ▼
typst compile main.typ briefing.pdf
```

### `parse-briefing.py` (rewrite)

Single-pass script. Responsibilities:

1. Glob the four input files by prefix (`p1*`, `p2*`, `p3*`, `p4*`), tolerating spaces in filenames. Pick the most recently dated file for each prefix.
2. For each of p1, p2, p3: load JSON, sort `news_items` by `rank` ascending, take **top 9**, and write to `assets/p1.json` (etc.) with the same schema.
3. For p4: load JSON, sort `events_and_opportunities` by `event_date` **descending** (most recent at top, calendar order), keep **all entries**, write to `assets/p4.json`.
4. **Sanitize "blind spot" tokens** in any user-visible string (`digest_section`, `category`, `headline`, `summary`). Specifically: rewrite `digest_section` of p1 from `"Global Macro, Vietnam & Blind Spots"` to `"Global Macro, Vietnam & Risk Watch"`. Apply a generic regex (`/\s*&?\s*blind spot[s]?/i`) to all other fields so future drift is caught.
5. Write `assets/brief-meta.json` with `{date: "YYYY-MM-DD", topics: [...]}`. Date is parsed from the input filename. Topics is a static list (carried over from the existing `STATIC_MASTHEAD_TOPICS`).

No retry loop, no card-stripping, no Quarto invocation.

### `typst-template.typ` (rewrite)

Top-level entry point (also serves as `main.typ` — we collapse the two). Reads:

```typst
#let meta = json("assets/brief-meta.json")
#let p1 = json("assets/p1.json")
#let p2 = json("assets/p2.json")
#let p3 = json("assets/p3.json")
#let p4 = json("assets/p4.json")
```

Defines two render functions:

- `render-news-section(section-num, source)` — emits eyebrow + title + 1.5pt rule, then a `columns(3, gutter: 14pt)` block containing **subsection cards grouped by category** (see "Subsection grouping" below). Each card holds its category items (no per-item category eyebrow); items show headline + right-aligned date, summary, sources.
- `render-events-table(section-num, source)` — emits eyebrow + title + 1.5pt rule, then a full-width `table` with column ratios `(20%, 42%, 10%, 18%, 10%)`, header row in small uppercase sans with a 1.5pt bottom rule, body rows with 0.5pt hairline separators and no vertical rules.

Document body sequence:

```typst
#masthead(meta)            // page 1 only
#render-news-section(1, p2)
#render-news-section(2, p3)
#pagebreak()
#render-news-section(3, p1)
#render-events-table(4, p4)
#footer-rule()             // last page only
```

A `set page(header: ...)` rule emits the **running header** on pages ≥ 2: left = `"14 APR 2026 · OAK DRIVE VENTURES"`, center = `"Morning Intelligence"` (small serif), right = `"PAGE N"`. Hairline 0.5pt rule below. Suppressed on page 1 via Typst's first-page header hiding pattern.

The **footer** appears on the last page only: 0.5pt rule above, right-aligned monospace text `"POWERED BY OPUS & PERPLEXITY"` (Gemini removed; Opus and Perplexity retained).

### Page geometry

- A4 paper.
- Margins: 1.0 cm all sides (unchanged from current).
- Pure black on white.
- **Color palette (darkened for CEO accessibility — eyesight constraint):**
  - **Body / headlines / section titles:** `#111111` (off-black, unchanged)
  - **Secondary text** (eyebrows, dates, sources, subsection labels, footer): `#363634` (was `#787774`)
  - **Hairline rules** (column dividers, row separators, subcard borders, header underlines): `#5A5A58` (was `#C8C8C8`)
  - **Subcard fill:** `#FBFBFA` (warm bone)
  - **Heavy section rule under section title:** `#111111`, 1.5pt

## Typography

Per the minimalist-skill stack, all printer-friendly:

| Role | Font | Fallbacks |
|---|---|---|
| Body / headlines | Newsreader | Source Serif 4, Georgia |
| Eyebrows / table headers / labels | Helvetica Neue | Switzer, system-ui |
| Source links / dates / monospace | JetBrains Mono | SF Mono |

Sizes:

| Element | Size | Notes |
|---|---|---|
| Masthead wordmark | 32 pt | "Morning Intelligence", serif, weight 700 |
| Section title | 22 pt | Newsreader serif, weight 700, tracking −0.02em |
| Item headline | 12 pt | Newsreader serif, weight 700, tracking −0.01em, line-height 1.18 |
| Body summary | 10.5 pt | Newsreader serif, weight 400, line-height 1.42 (was 9 pt) |
| Section eyebrow ("SECTION 01") | 8 pt | Helvetica Neue, tracking 0.18em, uppercase |
| **Subcard category label** | 7 pt | Helvetica Neue, tracking 0.16em, uppercase, with hairline underline |
| Source labels / pubdate | 7 pt | JetBrains Mono, tracking 0.05em, uppercase |
| Table body | 9 pt | Newsreader serif |
| Table header | 7 pt | Helvetica Neue, tracking 0.16em, uppercase |
| Running header | 8 pt | Helvetica Neue, tracking 0.18em |

**Removed:** The per-item category eyebrow (7pt sans uppercase) is **gone** — category is now indicated by the subcard label only, never repeated on each item.

Drop the current decorative fonts: UnifrakturMaguntia, Playfair Display, Special Elite. Update `fonts/` directory and `scripts/fetch-fonts.sh` to fetch Newsreader, Helvetica Neue (or a permissive substitute like Inter Display or Switzer if licensing blocks Helvetica), and JetBrains Mono.

## Subsection grouping (category-as-card)

The CEO wants items of the same `category` grouped visually within a section. Each unique category becomes a **subcard** rendered inside the section's `columns(3)` block.

### Grouping algorithm (in `render-news-section`)

1. Take the section's pre-staged top-9 items (already sorted by `rank` ascending by the parser).
2. **Stable-sort by category**, preserving rank order within each category. The first item of each category determines its display order, so the highest-ranked category appears first.
3. **Bucket** consecutive items sharing the same category into a list of `(category, items[])` pairs.
4. Render each bucket as one `block(stroke: 0.5pt + hairline, fill: #FBFBFA, inset: 8pt, radius: 2pt, breakable: true)` — the **subcard**.
5. Drop all subcards in order into a single `columns(3, gutter: 14pt)` container. Typst flows them L→R, T→B and balances column heights.

### Subcard structure

```
┌───────────────────────────────────┐
│ CATEGORY LABEL ───────────        │  ← 7pt sans uppercase + hairline underline
│                                   │
│ Headline goes here       2026·04·13│  ← grid: headline left (1fr), date right (auto), top-aligned
│ Summary paragraph...              │
│ SOURCE1 ↗  SOURCE2 ↗              │
│                                   │
│ Next headline            2026·04·12│
│ Summary...                        │
│ SOURCE ↗                          │
└───────────────────────────────────┘
```

- **Single-item subcards are first-class** — no minimum item count; a category with one item still gets its own card.
- **`breakable: true`** so a large card can split across columns; the border continues on the next column piece.
- **No item count badge** on the label — just the category name.

### Item layout inside a subcard

Each item is itself a `block(breakable: false, below: 7pt)`:

1. **Headline row:** `grid(columns: (1fr, auto), align: (left + top, right + top), gutter: 6pt)` with the headline (bold serif, 12pt) on the left and the published date (monospace 7pt uppercase, `YYYY·MM·DD`) on the right. Top-aligned so the date sits next to the first line of the headline even if the headline wraps.
2. **Summary** — 10.5pt serif paragraph, justified.
3. **Sources** — monospace uppercase domain labels with `↗` arrow, joined by two spaces, on a new line below the summary.

**No category eyebrow on items** — the subcard label already shows the category once.

### Section isolation

Each `render-news-section(...)` call produces its own `columns(3)` container plus a trailing `v(0.6cm)` gap. Because each container has a measurable height computed from its longest column, the next section starts cleanly below — no encroachment between sections sharing the same page. Sections do **not** use `block(breakable: false)`; if §01 + §02 cannot fit on page 1, §02 spills naturally before the forced `pagebreak()` for §03.

## Events table layout (Layout A, "Hairline rows")

Single `table` element, full content width:

- Columns: `(20%, 42%, 10%, 18%, 10%)` — Event, Description, Date, Location, Link.
- Header row: small uppercase sans labels, 1.5 pt rule below.
- Body rows: 0.5 pt hairline rule below each row, no vertical rules.
- Cell padding: 6 pt horizontal, 6 pt vertical.
- Event name: bold serif, 9.5 pt.
- Description: regular serif, 9 pt.
- Date: monospace `YYYY·MM·DD` (use `event_date` from JSON), 8 pt, white-space nowrap.
- Location: serif, 8.5 pt.
- Link: monospace uppercase **domain only** (extracted from URL), 7 pt, with `↗` suffix.

## Files: created, rewritten, deleted

**Rewritten:**
- `parse-briefing.py` — purpose changes from MD→QMD to JSON sanitize/stage
- `typst-template.typ` — full rewrite, becomes self-contained entry point
- `build.sh` — reduces to `python3 parse-briefing.py && typst compile typst-template.typ briefing.pdf --font-path fonts`

**New:**
- `assets/p1.json`, `assets/p2.json`, `assets/p3.json`, `assets/p4.json` — staged sanitized copies (gitignored)
- `assets/brief-meta.json` — written by parser (gitignored)

**Deleted:**
- `typst-show.typ` (Quarto template partial — no longer needed)
- `grid-cards.lua` (Pandoc Lua filter — Quarto-specific)
- `generate-assets.py`, `generate_assets_lib.py` (cartoon/quote/Gemini logic — feature removed)
- `cartoon-prompt.md`, `assets/cartoon-cache/`, `assets/cartoon-current.png`, `assets/cartoon-placeholder.png` (cartoon assets — feature removed)
- `perplexity.md`, `perplexity-brief.qmd`, any `_build-brief.qmd` (legacy Markdown pipeline)
- `Executive Prompts(2).md` if it documents the removed flow (verify before deletion)

**Updated:**
- `requirements.txt` — drop `python-dotenv`, Gemini SDK, anything tied to `generate_assets_lib`. Keep only what `parse-briefing.py` uses (likely just stdlib).
- `scripts/fetch-fonts.sh` — fetch Newsreader, Helvetica Neue (or substitute), JetBrains Mono; remove UnifrakturMaguntia, Playfair Display, Special Elite, Source Serif 4 if not used elsewhere.

**Kept as-is:**
- `fonts/` directory (contents updated by fetch script)
- `.gitignore` (ensure `assets/*.json` and `briefing.pdf` are listed)

## Removed features (explicit)

The following are **not part of the new briefing** and all supporting code/assets are deleted:

- Hero block (top-story 2-column layout)
- Editorial cartoon
- Pull quote in footer
- "Powered by Gemini" in footer (Gemini dropped; Opus & Perplexity retained)
- 1-page retry loop in `build.sh`
- Per-item color accents
- Section/category color coding
- Any decorative "blackletter" or typewriter fonts
- The literal phrase "blind spot(s)" anywhere in user-visible output

## Open implementation questions (deferred)

These are intentionally not decided in this spec — the implementer should pick during build, surfacing if blocked:

1. Exact Helvetica Neue substitute if licensing prevents bundling it (likely Inter Display or Switzer — both pass the minimalist-skill ban list since the ban targets *Inter*, not *Inter Display*; verify).
2. Whether `columns()` in Typst supports column rules natively or requires manual `place()` workarounds.
3. The exact regex used to extract a clean "domain label" from an arbitrary source URL (current parser has this logic in `extract_domain` — port it).

## Success criteria

- `./build.sh` produces `briefing.pdf` from the four JSON files in under 5 seconds with no Quarto, no Gemini, no network calls.
- PDF is 2 pages in the typical case (3 if events list overflows). No 1-page-cap retry behavior.
- Page 1 contains masthead + §01 + §02. Page 2 starts with §03 and continues into §04.
- Body text is visibly larger and more readable than the current 9 pt baseline.
- The phrase "blind spot" appears nowhere in the rendered PDF.
- Footer reads "POWERED BY OPUS & PERPLEXITY".
- All four sections show their section number, title, and items.
- News sections (§01, §02, §03) display items grouped by category into subcards (warm-bone fill, 0.5pt hairline border, category label at top). The category appears **once per subcard, never repeated on individual items**.
- Each news item shows headline + right-aligned published date on the same row, summary paragraph, and source labels.
- Secondary text (eyebrows, dates, sources, subcard labels, hairline rules) renders in `#363634` and `#5A5A58` — clearly readable for the CEO and visibly distinct from the `#111111` body text.
