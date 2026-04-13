# Morning Intelligence Briefing — Layout V2 Design

**Date:** 2026-04-14
**Scope:** Layout refinements to the redesigned JSON→Typst briefing pipeline
**Files affected:** `typst-template.typ`, `parse-briefing.py`, `tests/test_parse_briefing.py`, `tests/fixtures/p1-test.json`

---

## Changes

### 1. News item layout — date moves to links row

**Current:** Headline and published date share a 2-column grid row. Date is top-right, headline left.

**New:** Headline gets full width on its own row. Published date moves to the links row, placed before the source domains with a `|` separator. Row becomes: `2026·04·13 | BLOOMBERG ↗  CNBC ↗`

### 2. Remove article limit

**Current:** `load_news_section` takes `top_n=9`, truncating to 9 items.

**New:** Pass all items through. Remove `top_n` parameter or set it high enough to include everything.

### 3. Max 4 items per subsection

**Current:** Category subcards contain all items for that category.

**New:** Hard cap of 4 items per subcard. If a category has >4 items, create a second subcard for the same category with the next 4 items, and so on. This keeps subcards short enough to avoid column-overflow issues.

### 4. Remove masthead — universal header

**Current:** Page 1 has a large centered masthead (date, "Morning Intelligence", topics, rules). Pages 2+ have a compact running header.

**New:** Delete the `masthead()` function entirely. The running header (date · title · page number) appears on **all** pages including page 1. Section content starts immediately below.

### 5. Header/footer margins

**Current:** Header and footer sit tight against the page edge.

**New:** Add ~0.5cm top padding above the header and ~0.5cm bottom padding below the footer so they breathe.

### 6. Events table column reorder

**Current:** Event | Description | Date | Location | Link (5 columns, 20/42/10/18/10%)

**New:** # | Date | Event (link below name) | Description | Location (5 columns, 5/11/22/43/19%)

- `#` — running index count (1, 2, 3...), monospace, muted, heading "#"
- `Date` — event date in 2026·05·22 format
- `Event` — bold event name, clickable domain link on a second line below
- `Description` — event summary, wider column
- `Location` — event location

### 7. Events sort and filter

**Current:** Events sorted by `event_date` descending (latest first).

**New:**
- Sort ascending (earliest first)
- Filter out events where `event_date < today`
- Skip entries where `event_date` is empty (export opportunities)
- Today's date determined from `brief-meta.json` date field

### 8. Clickable links

**Current:** Source domains and event links are plain text (e.g., "BLOOMBERG ↗").

**New:** Wrap in Typst `link()` so they become clickable hyperlinks in the PDF. Display text stays the same (domain + ↗).

### 9. Subcards stay whole

**Current:** `render-subcard` has `breakable: true`.

**New:** Set `breakable: false` so subcards never split across columns.

### 10. Section 3 title override

**Current:** Section 3 title comes from p1 `digest_section` after sanitization.

**New:** Ensure the rendered title reads "Global Macro, Vietnam Expansion & Risk Watch".

### 11. Parser test updates

Update `parse-briefing.py` and tests:
- Remove or raise `top_n` cap
- Change events sort from descending to ascending
- Add date filtering (skip past events, skip empty event_date)
- Update `tests/fixtures/p1-test.json` digest_section to "Global Macro, Vietnam Expansion & Blind Spots"
- Update test assertions to match new behavior
