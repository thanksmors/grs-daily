# Citation Strip + Spillover Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Strip Perplexity `[N]` citation markers from staged JSON, and give spillover PDF the same bold weight as the main PDF.

**Architecture:** Extend `sanitize_string` in `parse-briefing.py` with a citation regex; add `_sanitize_event` so `load_events_section` runs summaries through sanitization (today it only sanitizes `digest_section`). Add `#set strong(delta: 100)` to `typst-spillover.typ`.

**Tech Stack:** Python (pytest), Typst.

**Source spec:** `docs/superpowers/specs/2026-04-15-citation-strip-spillover-fix-design.md`

**Build quirk:** `parse-briefing.py` lives at the repo root. Run via `./venv/bin/python3 parse-briefing.py --date 2026-04-15 --no-rewrite`. `assets/` is a symlink to `briefings/2026-04/2026-04-15/staged/` after any build.

---

## File Structure

- `parse-briefing.py` — add `_CITATION_RE`, extend `sanitize_string`, add `_sanitize_event` helper, call it inside `load_events_section`.
- `tests/test_parse_briefing.py` — add 4 new tests for the citation regex + 1 test that `load_events_section` sanitizes summaries.
- `typst-spillover.typ` — add `#set strong(delta: 100)` after `#set text(...)`.

---

## Task 1: Add citation-stripping to `sanitize_string` (TDD)

**Files:**
- Modify: `parse-briefing.py`
- Test: `tests/test_parse_briefing.py`

- [ ] **Step 1: Write failing tests for `sanitize_string`**

Append to `tests/test_parse_briefing.py`:

```python
def test_sanitize_strips_single_citation_marker():
    out = pb.sanitize_string("Lorem ipsum.[1]")
    assert out == "Lorem ipsum."


def test_sanitize_strips_multi_citation_marker():
    out = pb.sanitize_string("Claim here.[1, 3]")
    assert out == "Claim here."


def test_sanitize_strips_midstring_citation_marker():
    out = pb.sanitize_string("Foo[2] bar.")
    assert out == "Foo bar."


def test_sanitize_preserves_non_numeric_brackets():
    # Brackets around non-digit content must be preserved.
    out = pb.sanitize_string("Acme [Holdings] Inc.")
    assert out == "Acme [Holdings] Inc."
```

- [ ] **Step 2: Run the tests to confirm they fail**

Run:
```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/python3 -m pytest tests/test_parse_briefing.py -k citation -v
```

Expected: 4 failures. Each test's output should show the input string was returned with the citation marker still present.

- [ ] **Step 3: Add `_CITATION_RE` and extend `sanitize_string`**

In `parse-briefing.py`, find the line:
```python
_BLIND_SPOT_RE = re.compile(r"\s*(?:&|and)?\s*blind\s+spots?", re.IGNORECASE)
```

Immediately after it, add:
```python
# Match Perplexity-style citation markers like "[1]" or "[1, 3, 5]".
# Consume a leading space (if any) so we don't leave " ." artifacts.
_CITATION_RE = re.compile(r"\s*\[\d+(?:,\s*\d+)*\]")
```

Then, inside `sanitize_string`, immediately before the final `return cleaned` line, add one line so the function ends as:

```python
    cleaned = _BLIND_SPOT_RE.sub("", s).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"\s*[,&]\s*$", "", cleaned)
    cleaned = _CITATION_RE.sub("", cleaned)
    return cleaned
```

Also apply the same citation-stripping to the two early returns in `sanitize_string` — the `"Risk Watch"` branch and the compound-section branch. Update them as follows:

Replace:
```python
    if re.fullmatch(r"\s*blind\s+spot\s+analysis\s*", s, re.IGNORECASE):
        return "Risk Watch"
```
with:
```python
    if re.fullmatch(r"\s*blind\s+spot\s+analysis\s*", s, re.IGNORECASE):
        return "Risk Watch"
    # Before other short-circuits, strip citation markers so they can't skew
    # the regexes below. Apply to the full string.
    s = _CITATION_RE.sub("", s)
```

This ensures citation markers are stripped before any branch returns. Keep the final `_CITATION_RE.sub("", cleaned)` — it's a safety net for inputs that enter the blind-spot-strip branch and have markers in the middle.

- [ ] **Step 4: Run citation tests to confirm they pass**

Run:
```bash
./venv/bin/python3 -m pytest tests/test_parse_briefing.py -k citation -v
```

Expected: all 4 pass.

- [ ] **Step 5: Run the full test suite to confirm no regressions**

Run:
```bash
./venv/bin/python3 -m pytest tests/ -v
```

Expected: all existing tests pass, plus the 4 new ones.

- [ ] **Step 6: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add parse-briefing.py tests/test_parse_briefing.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(parse): strip Perplexity citation markers in sanitize_string"
```

---

## Task 2: Apply sanitization to event fields (TDD)

**Background:** `load_events_section` in `parse-briefing.py` currently sanitizes only `digest_section`. Each event's `summary` (and other user-visible fields) skips sanitization, which is why `[1]` markers survive into p4 in `staged/`. Task 1 made `sanitize_string` capable of stripping citations, but it still has to be called on event fields.

**Files:**
- Modify: `parse-briefing.py`
- Test: `tests/test_parse_briefing.py`

- [ ] **Step 1: Write failing test for event sanitization**

Append to `tests/test_parse_briefing.py`:

```python
def test_load_events_sanitizes_summary_citations(tmp_path):
    fixture = {
        "digest_section": "Events",
        "events_and_opportunities": [
            {
                "rank": 1,
                "name": "Example Expo",
                "event_date": "2099-01-01",
                "location": "Manila",
                "summary": "Key event drives exports.[1]",
                "link": "https://example.com",
            }
        ],
    }
    p = tmp_path / "p4.json"
    p.write_text(json.dumps(fixture))
    out = pb.load_events_section(p, brief_date="2026-01-01")
    assert out["events_and_opportunities"][0]["summary"] == "Key event drives exports."
```

Confirm `json` is imported at the top of `tests/test_parse_briefing.py`. If it isn't, add `import json` near the other top-level imports.

- [ ] **Step 2: Run the test to confirm it fails**

Run:
```bash
./venv/bin/python3 -m pytest tests/test_parse_briefing.py::test_load_events_sanitizes_summary_citations -v
```

Expected: FAIL with assertion showing `"Key event drives exports.[1]"` was returned unchanged.

- [ ] **Step 3: Add `_sanitize_event` and call it in `load_events_section`**

In `parse-briefing.py`, immediately after `_sanitize_news_item` add:

```python
def _sanitize_event(ev: dict) -> dict:
    out = dict(ev)
    for field in ("name", "summary", "location"):
        if field in out:
            out[field] = sanitize_string(out[field])
    return out
```

Then update `load_events_section` so that after filtering and sorting, events are sanitized. Current function ends with:

```python
    events.sort(key=lambda e: e.get("event_date", ""))
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "events_and_opportunities": events,
    }
```

Change to:

```python
    events.sort(key=lambda e: e.get("event_date", ""))
    events = [_sanitize_event(e) for e in events]
    return {
        "digest_section": sanitize_string(raw.get("digest_section", "")),
        "events_and_opportunities": events,
    }
```

- [ ] **Step 4: Run the new test to confirm it passes**

Run:
```bash
./venv/bin/python3 -m pytest tests/test_parse_briefing.py::test_load_events_sanitizes_summary_citations -v
```

Expected: PASS.

- [ ] **Step 5: Run the full test suite**

Run:
```bash
./venv/bin/python3 -m pytest tests/ -v
```

Expected: all green.

- [ ] **Step 6: Commit**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add parse-briefing.py tests/test_parse_briefing.py
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "feat(parse): sanitize event summary/name/location fields"
```

---

## Task 3: Match spillover bold weight to main PDF

**Files:**
- Modify: `typst-spillover.typ`

- [ ] **Step 1: Read current state**

Run:
```bash
sed -n '24,36p' typst-spillover.typ
```

Expected: the `#set text(...)` block ends with `weight:  300,`, followed by a blank line, followed by `#set par(...)`.

- [ ] **Step 2: Add `#set strong(delta: 100)`**

In `typst-spillover.typ`, after the closing `)` of the `#set text(...)` block and before the blank line separating it from `#set par(...)`, insert:

```typst
#set strong(delta: 100)
```

The resulting block should look like:

```typst
#set text(
  font:    brand.font-serif,
  size:    brand.size-body,
  fill:    brand.ink,
  weight:  300,
)
#set strong(delta: 100)

#set par(
  justify: true,
  leading: 0.5em,
  spacing: 0.65em,
)
```

- [ ] **Step 3: Commit typography fix before re-rendering**

```bash
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" add typst-spillover.typ
git -c user.email="itranario@oakdriveventures.com" -c user.name="Ian Tranario" commit -m "style(typst): spillover bold delta matches main (100)"
```

---

## Task 4: Re-render staged JSON and PDFs

**Files:** none modified (pure pipeline invocation + verification).

- [ ] **Step 1: Re-run parse only (skip Gemini rewrite, skip Perplexity fetch)**

Run:
```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/python3 parse-briefing.py --date 2026-04-15 --no-rewrite
```

Expected: completes without errors. `briefings/2026-04/2026-04-15/staged/p4.json` is regenerated.

- [ ] **Step 2: Verify `[N]` markers are gone from staged p4**

Run:
```bash
grep -Eo '\[[0-9]+[^]]*\]' briefings/2026-04/2026-04-15/staged/p4.json
```

Expected: no output. If anything matches, inspect the offending field and determine whether the regex missed a variant (e.g. whitespace inside the brackets). Do not silently extend the regex without adding a test that reproduces the miss.

- [ ] **Step 3: Recompile both PDFs**

Run:
```bash
typst compile typst-template.typ briefings/2026-04/2026-04-15/briefing.pdf --font-path fonts
typst compile typst-spillover.typ briefings/2026-04/2026-04-15/briefing-spillover.pdf --font-path fonts
```

Expected: both exit 0 (silent).

- [ ] **Step 4: Verify spillover now uses Poppins-Regular for bold**

Run:
```bash
pdffonts briefings/2026-04/2026-04-15/briefing-spillover.pdf | grep -i poppins | awk '{print $1}' | sort -u
```

Expected: includes `Poppins-Regular` (weight 400 = body 300 + delta 100) in addition to `Poppins-Light` (body). If `Poppins-SemiBold` or `Poppins-Bold` appears instead, the delta was not applied — re-check `typst-spillover.typ`.

- [ ] **Step 5: Spot-check the rendered PDFs visually**

Open both PDFs. Event summaries in the main PDF should no longer show `[1]`, `[2]`, etc. Bolded inline phrases in spillover should read at the same visual weight as in the main PDF (neither thicker nor thinner).

- [ ] **Step 6: No commit needed** — this task is pure verification.

---

## Self-Review Notes

- **Spec coverage:**
  - Citation regex → Task 1.
  - Apply to all user-visible staged fields including p4 events → Tasks 1 & 2 together (Task 1 extends `sanitize_string`; Task 2 ensures it's actually called on event fields — the spec didn't call this out explicitly but it's required for the fix to affect p4).
  - Spillover `#set strong(delta: 100)` → Task 3.
  - Tests for single/multi/midstring/preserves-non-numeric → Task 1 Step 1 (all 4).
  - Re-render verification → Task 4.
- **Type consistency:** `_sanitize_event` mirrors `_sanitize_news_item`; both take and return `dict`. `_CITATION_RE` added adjacent to `_BLIND_SPOT_RE` with matching naming.
- **No placeholders.**
- **Added value not in spec:** Task 2 is required because the spec's Goal ("strip from staged fields") couldn't be met by the regex alone — `load_events_section` had to start invoking `sanitize_string` on event fields. Surfaced explicitly here.
