# Perplexity API Automation & Date-Folder Pipeline — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the manual 4-tab Perplexity-web workflow with a single-command automated pipeline that fetches the daily briefing via Perplexity API, organizes runs into dated folders, and renders the PDF.

**Architecture:** New `fetch-briefings.py` fires 4 parallel Perplexity `sonar-pro` calls (async+httpx) with JSON-schema-validated structured outputs, `search_recency_filter="week"` (replaces the "last 7 days" rule), and `response_format` (replaces the "NO FLUFF / valid JSON" rules). Output lands in `briefings/YYYY-MM/YYYY-MM-DD/raw/`. Existing `parse-briefing.py` is thinly wrapped to read that layout and write `briefings/.../staged/`. A `build.sh` symlink (`assets -> briefings/.../staged`) preserves the current Typst template without change.

**Tech Stack:** Python 3 + `httpx` (async HTTP), `python-dotenv`, `jsonschema`, existing `pytest`, Typst, bash.

**Spec:** `docs/superpowers/specs/2026-04-15-perplexity-api-automation-design.md`

---

## File Structure

**New files:**
- `fetch-briefings.py` — async API client, validation, retry, atomic write, logging
- `prompts/p1.md`, `p2.md`, `p3.md`, `p4.md` — trimmed user prompts (mechanical rules removed)
- `prompts/_system_analyst.md` — shared system prompt for p1/p2/p3
- `prompts/_system_events.md` — system prompt for p4
- `schemas/news_section.json` — JSON schema for p1/p2/p3 responses
- `schemas/events_section.json` — JSON schema for p4 responses
- `.env.example` — documents `PPLX_API_KEY` shape
- `README.md` — setup + daily use
- `tests/test_fetch_briefings.py` — unit tests for the new fetcher
- `tests/fixtures/pplx-response-news.json` — canned API response for tests
- `tests/fixtures/pplx-response-events.json` — canned API response for tests

**Modified files:**
- `parse-briefing.py` — add CLI flags (`--date`, `--briefings-dir`) that route reads/writes through `briefings/YYYY-MM/YYYY-MM-DD/{raw,staged}/`. Existing `run_pipeline()` signature preserved so existing tests keep passing.
- `build.sh` — add `--no-fetch`, `--force-fetch`, `--date YYYY-MM-DD` flags; orchestrate fetch → symlink → parse → compile → move PDFs into today's folder.
- `requirements.txt` — add `httpx`, `python-dotenv`, `jsonschema`.
- `.gitignore` — add `.env`, `briefings/**/raw/`, `briefings/**/staged/`, `briefings/**/run.log`; remove `*.pdf` (PDFs now in git per spec).

**Untouched:** `typst-template.typ`, `typst-spillover.typ`, `typst-common.typ`. They keep reading `assets/*.json`; we symlink `assets -> briefings/<date>/staged` before compiling.

---

## Task 1: Dependencies, gitignore, .env.example

**Files:**
- Modify: `requirements.txt`
- Modify: `.gitignore`
- Create: `.env.example`

- [ ] **Step 1: Update `requirements.txt`**

Overwrite with:

```
pytest>=8.0.0
httpx>=0.27
python-dotenv>=1.0
jsonschema>=4.0
```

- [ ] **Step 2: Install deps to verify**

Run: `pip install -r requirements.txt`
Expected: all four packages install cleanly.

- [ ] **Step 3: Update `.gitignore`**

Replace the current file contents with:

```
# Secrets
.env

# Per-run intermediate artifacts (PDFs are kept in git)
briefings/**/raw/
briefings/**/staged/
briefings/**/run.log

# Legacy assets symlink / staging (pre-automation; may exist transiently)
assets/

# Fonts (downloaded, not vendored)
fonts/*
!fonts/.gitkeep

# Brainstorm session files
.superpowers/

# Python
__pycache__/
*.pyc
.pytest_cache/
.venv/
venv/

# Editor
.vscode/
.idea/
*.swp
.DS_Store
```

Note: we removed the `*.pdf`, `briefing.pdf`, and `assets/p*.json` root ignores. PDFs inside `briefings/` are tracked going forward. The legacy root-level `briefing.pdf` won't be regenerated (PDFs now live per-day), so no accidental commits there.

- [ ] **Step 4: Create `.env.example`**

```
# Copy this file to `.env` and fill in your key. `.env` is gitignored.
# Get a key at https://www.perplexity.ai/settings/api
PPLX_API_KEY=pplx-your-key-here
```

- [ ] **Step 5: Commit**

```bash
git add requirements.txt .gitignore .env.example
git commit -m "chore: add httpx/dotenv/jsonschema deps and .env.example"
```

---

## Task 2: JSON schemas

**Files:**
- Create: `schemas/news_section.json`
- Create: `schemas/events_section.json`
- Create: `tests/test_schemas.py`

- [ ] **Step 1: Write failing test `tests/test_schemas.py`**

```python
"""Tests for the JSON schemas used by fetch-briefings.py."""
import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"


def _load(name):
    return json.loads((SCHEMAS / name).read_text())


def test_news_schema_accepts_valid_payload():
    schema = _load("news_section.json")
    payload = {
        "digest_section": "Global Macro, Vietnam & Risk Watch",
        "news_items": [
            {
                "rank": i,
                "published_date": "2026-04-14",
                "headline": f"Headline {i}",
                "category": "Macro",
                "summary": "First sentence. Second sentence.",
                "sources": ["https://example.com/a"],
            }
            for i in range(1, 13)
        ],
    }
    Draft202012Validator(schema).validate(payload)


def test_news_schema_rejects_too_few_items():
    schema = _load("news_section.json")
    payload = {
        "digest_section": "X",
        "news_items": [
            {
                "rank": 1, "published_date": "2026-04-14", "headline": "H",
                "category": "C", "summary": "S.", "sources": ["https://e.com"],
            }
        ],
    }
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(payload)


def test_news_schema_rejects_missing_sources():
    schema = _load("news_section.json")
    payload = {
        "digest_section": "X",
        "news_items": [
            {"rank": i, "published_date": "2026-04-14", "headline": "H",
             "category": "C", "summary": "S.", "sources": []}
            for i in range(1, 13)
        ],
    }
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(payload)


def test_events_schema_accepts_valid_payload():
    schema = _load("events_section.json")
    payload = {
        "digest_section": "Strategic Expos, Trade Events & Export Opportunities",
        "events_and_opportunities": [
            {
                "rank": i,
                "name": f"Event {i}",
                "type": "Expo/Event",
                "announcement_date": "2026-01-15",
                "event_date": "2026-08-10",
                "location": "Manila, PH",
                "summary": "First sentence. Second sentence.",
                "link": "https://example.com/event",
            }
            for i in range(1, 11)
        ],
    }
    Draft202012Validator(schema).validate(payload)
```

- [ ] **Step 2: Run — should fail (files missing)**

Run: `pytest tests/test_schemas.py -v`
Expected: FileNotFoundError on `schemas/news_section.json`.

- [ ] **Step 3: Create `schemas/news_section.json`**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["digest_section", "news_items"],
  "additionalProperties": false,
  "properties": {
    "digest_section": {"type": "string", "minLength": 1},
    "news_items": {
      "type": "array",
      "minItems": 10,
      "maxItems": 15,
      "items": {
        "type": "object",
        "required": ["rank", "published_date", "headline", "category", "summary", "sources"],
        "additionalProperties": false,
        "properties": {
          "rank": {"type": "integer", "minimum": 1},
          "published_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
          "headline": {"type": "string", "minLength": 1},
          "category": {"type": "string", "minLength": 1},
          "summary": {"type": "string", "minLength": 1},
          "sources": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "format": "uri"}
          }
        }
      }
    }
  }
}
```

- [ ] **Step 4: Create `schemas/events_section.json`**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["digest_section", "events_and_opportunities"],
  "additionalProperties": false,
  "properties": {
    "digest_section": {"type": "string", "minLength": 1},
    "events_and_opportunities": {
      "type": "array",
      "minItems": 10,
      "maxItems": 12,
      "items": {
        "type": "object",
        "required": ["rank", "name", "type", "announcement_date", "event_date", "location", "summary", "link"],
        "additionalProperties": false,
        "properties": {
          "rank": {"type": "integer", "minimum": 1},
          "name": {"type": "string", "minLength": 1},
          "type": {"type": "string", "enum": ["Expo/Event", "Export Opportunity"]},
          "announcement_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
          "event_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
          "location": {"type": "string", "minLength": 1},
          "summary": {"type": "string", "minLength": 1},
          "link": {"type": "string", "format": "uri"}
        }
      }
    }
  }
}
```

- [ ] **Step 5: Run — should pass**

Run: `pytest tests/test_schemas.py -v`
Expected: 4 passing.

- [ ] **Step 6: Commit**

```bash
git add schemas/ tests/test_schemas.py
git commit -m "feat: add JSON schemas for Perplexity structured outputs"
```

---

## Task 3: Prompt files (system + per-section)

**Files:**
- Create: `prompts/_system_analyst.md`
- Create: `prompts/_system_events.md`
- Create: `prompts/p1.md`
- Create: `prompts/p2.md`
- Create: `prompts/p3.md`
- Create: `prompts/p4.md`

These are plain text read verbatim by `fetch-briefings.py`. No code. No tests needed — they're just strings. Correctness is verified by the end-to-end smoke test later.

- [ ] **Step 1: `prompts/_system_analyst.md`**

```
You are an executive intelligence analyst for a holding company CEO with
interests in lending, microfinance, e-commerce, advertising, marketing,
real estate, hotels/resorts, and investments. Write punchy, direct,
active-voice sentences. Each summary is exactly 2 sentences:
(1) core event, (2) business impact + strategic action. Rank items by
business impact to the CEO (index 0 = highest). Consolidate duplicate
stories across sources into one item with multiple URLs.
```

- [ ] **Step 2: `prompts/_system_events.md`**

```
You are an executive intelligence analyst for a holding company CEO with
interests in lending, microfinance, e-commerce, advertising, marketing,
real estate, hotels/resorts, and investments. Write punchy, direct,
active-voice sentences. Each summary is exactly 2 sentences:
(1) what the event/opportunity is, (2) why the CEO or a delegate should
attend/investigate. Rank by business impact and networking value
(index 0 = highest). Consolidate duplicate listings into one entry.
All events must be scheduled in the future (today or later, within 12 months).
```

- [ ] **Step 3: `prompts/p1.md`**

```
Produce 13–15 news items covering:

- World Macro & Tech: Iran conflict and its implications on global oil; AI advances and their immediate business applications/disruptions.
- Vietnam Expansion: Vietnam macroeconomic updates; emerging e-commerce trends in Vietnam; regulatory or business environment news relevant to foreign holding companies entering Vietnam.
- Global E-commerce: Major shifts in global e-commerce, supply chain, and digital consumer behavior.
- Risk Watch: Identify 2–3 emerging macroeconomic threats, technological shifts, or cross-industry opportunities that a holding company in the aforementioned sectors might be missing.

Set digest_section to "Global Macro, Vietnam & Risk Watch".
```

- [ ] **Step 4: `prompts/p2.md`**

```
Produce 15 news items covering:

- Philippine Macro: Philippine politics and economy; current interest rates, inflation data, and exchange rates.
- Philippine E-commerce & Retail: Major shifts in Philippine e-commerce, digital consumer behavior, supply chain updates, and local retail trends.
- Philippine Consumer Finance (High Priority): SSS and GSIS pension news/updates; new rules or regulations affecting consumer finance and pension loans; news regarding specific industry players (Asialink, Esquire, ASA Microfinance, etc.).
- Advertising: News regarding outdoor advertising regulations or innovations in the Philippines.

Set digest_section to "Philippine Core Operations & Finance".
```

- [ ] **Step 5: `prompts/p3.md`**

```
Produce 10–12 news items covering:

- Metro Manila Premium Real Estate: Updates on luxury condos and commercial office space specifically in BGC and Makati; data on current pricing, price changes, and occupancy/vacancy rates.
- Key Tourism Assets (Palawan, Siargao, Boracay, El Nido):
  * Infrastructure: New or planned developments for airports, roads, seaports, and hospitals in these specific areas.
  * Property Value Drivers: Any new massive real estate developments, government zoning changes, or beachfront festivals/trends that might alter the value of surrounding real estate.

Set digest_section to "Philippine Real Estate & Tourism Assets".
```

- [ ] **Step 6: `prompts/p4.md`**

```
Produce 10–12 upcoming future events or export opportunities covering:

- Expos & Events: Upcoming future expos the CEO or their executive team may want to attend in the Philippines, Hong Kong, Singapore, Vietnam, or China.
- Target Expo Sectors: SME (Philippines), Tourism, Health Food, E-Commerce, Outdoor Advertising.
- Blind-spot Expo Sectors: Fintech/Digital Lending (crucial for microfinance), PropTech (for real estate/hotels), and MarTech/AI (for advertising/marketing).
- Export: High-value Philippine export opportunities, new trade corridors, or relevant trade agreements.

Events must be scheduled in the future (today or later, within 12 months).
The announcement_date can be older than today. Use type "Expo/Event" for
scheduled events and "Export Opportunity" for trade/export items.

Set digest_section to "Strategic Expos, Trade Events & Export Opportunities".
```

- [ ] **Step 7: Commit**

```bash
git add prompts/
git commit -m "feat: add per-section prompts and shared system prompts"
```

---

## Task 4: `fetch-briefings.py` — path resolution & skeleton

**Files:**
- Create: `fetch-briefings.py`
- Create: `tests/test_fetch_briefings.py`

This task only lays down pure functions (no network). Everything testable in isolation.

- [ ] **Step 1: Write failing tests**

Create `tests/test_fetch_briefings.py`:

```python
"""Tests for fetch-briefings.py."""
import importlib.util
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "fetch_briefings", ROOT / "fetch-briefings.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_briefings"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_day_dir_layout():
    fb = _load()
    d = date(2026, 4, 15)
    out = fb.day_dir(Path("/tmp/briefings"), d)
    assert out == Path("/tmp/briefings/2026-04/2026-04-15")


def test_raw_exists_requires_all_four(tmp_path):
    fb = _load()
    day = tmp_path / "2026-04" / "2026-04-15"
    (day / "raw").mkdir(parents=True)
    # Only 3 of 4 present
    for n in ("p1", "p2", "p3"):
        (day / "raw" / f"{n}.json").write_text("{}")
    assert fb.raw_is_complete(day) is False
    (day / "raw" / "p4.json").write_text("{}")
    assert fb.raw_is_complete(day) is True


def test_today_ph_returns_manila_date(monkeypatch):
    fb = _load()
    # Just assert it returns a `date` object; real TZ behavior is trusted to zoneinfo.
    d = fb.today_ph()
    assert isinstance(d, date)
```

- [ ] **Step 2: Run — should fail**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: FileNotFoundError on `fetch-briefings.py`.

- [ ] **Step 3: Create `fetch-briefings.py` skeleton**

```python
#!/usr/bin/env python3
"""Fetch the daily briefing from the Perplexity API.

Orchestrates four parallel calls (p1..p4) with structured-output JSON schemas
and writes validated responses to briefings/YYYY-MM/YYYY-MM-DD/raw/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
BRIEFINGS = ROOT / "briefings"
PROMPTS = ROOT / "prompts"
SCHEMAS = ROOT / "schemas"

PPLX_URL = "https://api.perplexity.ai/chat/completions"
MODEL = "sonar-pro"
TEMPERATURE = 0.2
MAX_TOKENS = 4000
MAX_RETRIES = 3
BACKOFF_SECONDS = (2, 6, 18)

SECTION_IDS = ("p1", "p2", "p3", "p4")


def today_ph() -> date:
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def day_dir(briefings_root: Path, d: date) -> Path:
    return briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat()


def raw_is_complete(day: Path) -> bool:
    raw = day / "raw"
    return all((raw / f"{n}.json").exists() for n in SECTION_IDS)


def _read(path: Path) -> str:
    return path.read_text().strip()


def main() -> int:  # pragma: no cover - wired in later tasks
    raise SystemExit("fetch-briefings.py main() not implemented yet")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
```

- [ ] **Step 4: Run — should pass**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 3 passing.

- [ ] **Step 5: Commit**

```bash
git add fetch-briefings.py tests/test_fetch_briefings.py
git commit -m "feat(fetch): add path-resolution skeleton for fetch-briefings.py"
```

---

## Task 5: `fetch-briefings.py` — request builders

Build the per-section request payloads as pure functions (testable without network).

**Files:**
- Modify: `fetch-briefings.py`
- Modify: `tests/test_fetch_briefings.py`

- [ ] **Step 1: Add failing tests**

Append to `tests/test_fetch_briefings.py`:

```python
def test_build_request_p1_has_week_recency_and_news_schema():
    fb = _load()
    req = fb.build_request("p1", today=date(2026, 4, 15))
    assert req["model"] == "sonar-pro"
    assert req["search_recency_filter"] == "week"
    assert req["response_format"]["type"] == "json_schema"
    schema = req["response_format"]["json_schema"]["schema"]
    assert "news_items" in schema["properties"]
    assert req["messages"][0]["role"] == "system"
    assert "analyst" in req["messages"][0]["content"].lower()
    assert req["messages"][1]["role"] == "user"
    assert "Global Macro" in req["messages"][1]["content"]
    assert "web_search_options" not in req


def test_build_request_p2_includes_ph_user_location():
    fb = _load()
    req = fb.build_request("p2", today=date(2026, 4, 15))
    assert req["web_search_options"]["user_location"]["country"] == "PH"
    assert req["search_recency_filter"] == "week"


def test_build_request_p4_uses_date_range_filters_not_recency():
    fb = _load()
    req = fb.build_request("p4", today=date(2026, 4, 15))
    assert "search_recency_filter" not in req
    assert req["search_after_date_filter"] == "2025-10-17"   # today - 180d
    assert req["search_before_date_filter"] == "2027-04-15"  # today + 365d
    schema = req["response_format"]["json_schema"]["schema"]
    assert "events_and_opportunities" in schema["properties"]
    assert "events" in req["messages"][0]["content"].lower()
```

- [ ] **Step 2: Run — should fail**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 3 new failures (`build_request` not defined).

- [ ] **Step 3: Add `build_request` to `fetch-briefings.py`**

Add below the existing helpers:

```python
def _load_schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMAS / name).read_text())


def _prompt(name: str) -> str:
    return _read(PROMPTS / f"{name}.md")


def build_request(section: str, today: date) -> dict[str, Any]:
    """Construct the Perplexity request payload for a section."""
    base: dict[str, Any] = {
        "model": MODEL,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "return_related_questions": False,
        "return_images": False,
    }

    if section in ("p1", "p2", "p3"):
        system = _prompt("_system_analyst")
        schema = _load_schema("news_section.json")
        base["search_recency_filter"] = "week"
    elif section == "p4":
        system = _prompt("_system_events")
        schema = _load_schema("events_section.json")
        after = (today - timedelta(days=180)).isoformat()
        before = (today + timedelta(days=365)).isoformat()
        base["search_after_date_filter"] = after
        base["search_before_date_filter"] = before
    else:
        raise ValueError(f"unknown section: {section}")

    if section in ("p2", "p3"):
        base["web_search_options"] = {"user_location": {"country": "PH"}}

    base["response_format"] = {
        "type": "json_schema",
        "json_schema": {"schema": schema},
    }
    base["messages"] = [
        {"role": "system", "content": system},
        {"role": "user", "content": _prompt(section)},
    ]
    return base
```

- [ ] **Step 4: Run — should pass**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 6 passing (3 old + 3 new).

- [ ] **Step 5: Commit**

```bash
git add fetch-briefings.py tests/test_fetch_briefings.py
git commit -m "feat(fetch): build per-section Perplexity request payloads"
```

---

## Task 6: `fetch-briefings.py` — validation & soft sentence check

**Files:**
- Modify: `fetch-briefings.py`
- Modify: `tests/test_fetch_briefings.py`

- [ ] **Step 1: Add failing tests**

Append:

```python
def test_validate_payload_news_ok():
    fb = _load()
    payload = {
        "digest_section": "X",
        "news_items": [
            {"rank": i, "published_date": "2026-04-14", "headline": "H",
             "category": "C", "summary": "A. B.",
             "sources": ["https://e.com"]} for i in range(1, 13)
        ],
    }
    # Should not raise.
    fb.validate_payload("p1", payload)


def test_validate_payload_news_rejects_few_items():
    fb = _load()
    from jsonschema import ValidationError
    import pytest
    payload = {"digest_section": "X", "news_items": []}
    with pytest.raises(ValidationError):
        fb.validate_payload("p1", payload)


def test_sentence_count_warnings_detects_wrong_counts():
    fb = _load()
    items = [
        {"summary": "One. Two."},        # ok
        {"summary": "Only one."},         # too few
        {"summary": "A. B. C."},          # too many
    ]
    warnings = fb.sentence_count_warnings(items, field="summary", prefix="p1")
    assert len(warnings) == 2
    assert "p1" in warnings[0]
    assert "item 2" in warnings[0]  # 1-indexed: the "Only one." item
    assert "item 3" in warnings[1]
```

- [ ] **Step 2: Run — should fail**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 3 new failures.

- [ ] **Step 3: Add to `fetch-briefings.py`**

Add imports at top (in the existing import block):

```python
from jsonschema import Draft202012Validator
```

Add below `build_request`:

```python
def validate_payload(section: str, payload: dict[str, Any]) -> None:
    """Raise jsonschema.ValidationError if payload doesn't match the section schema."""
    schema_name = "events_section.json" if section == "p4" else "news_section.json"
    schema = _load_schema(schema_name)
    Draft202012Validator(schema).validate(payload)


_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def sentence_count_warnings(items: list[dict[str, Any]], field: str, prefix: str) -> list[str]:
    """Return a list of warning strings for items whose field isn't exactly 2 sentences."""
    warnings: list[str] = []
    for idx, item in enumerate(items, start=1):
        text = item.get(field, "")
        count = len(_SENTENCE_END.findall(text))
        if count != 2:
            warnings.append(f"{prefix} item {idx}: {count} sentences in {field} (expected 2)")
    return warnings
```

- [ ] **Step 4: Run — should pass**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 9 passing.

- [ ] **Step 5: Commit**

```bash
git add fetch-briefings.py tests/test_fetch_briefings.py
git commit -m "feat(fetch): add schema validation and sentence-count soft check"
```

---

## Task 7: `fetch-briefings.py` — single API call with retry (mocked)

**Files:**
- Modify: `fetch-briefings.py`
- Modify: `tests/test_fetch_briefings.py`
- Create: `tests/fixtures/pplx-response-news.json`
- Create: `tests/fixtures/pplx-response-events.json`

- [ ] **Step 1: Create fixtures**

`tests/fixtures/pplx-response-news.json` — a minimal valid p1 payload wrapped in Perplexity response shape:

```json
{
  "id": "test",
  "model": "sonar-pro",
  "usage": {"prompt_tokens": 100, "completion_tokens": 500, "total_tokens": 600},
  "choices": [
    {
      "index": 0,
      "finish_reason": "stop",
      "message": {
        "role": "assistant",
        "content": "{\"digest_section\":\"Global Macro, Vietnam & Risk Watch\",\"news_items\":[{\"rank\":1,\"published_date\":\"2026-04-14\",\"headline\":\"H1\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/1\"]},{\"rank\":2,\"published_date\":\"2026-04-14\",\"headline\":\"H2\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/2\"]},{\"rank\":3,\"published_date\":\"2026-04-14\",\"headline\":\"H3\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/3\"]},{\"rank\":4,\"published_date\":\"2026-04-14\",\"headline\":\"H4\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/4\"]},{\"rank\":5,\"published_date\":\"2026-04-14\",\"headline\":\"H5\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/5\"]},{\"rank\":6,\"published_date\":\"2026-04-14\",\"headline\":\"H6\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/6\"]},{\"rank\":7,\"published_date\":\"2026-04-14\",\"headline\":\"H7\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/7\"]},{\"rank\":8,\"published_date\":\"2026-04-14\",\"headline\":\"H8\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/8\"]},{\"rank\":9,\"published_date\":\"2026-04-14\",\"headline\":\"H9\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/9\"]},{\"rank\":10,\"published_date\":\"2026-04-14\",\"headline\":\"H10\",\"category\":\"Macro\",\"summary\":\"A. B.\",\"sources\":[\"https://e.com/10\"]}]}"
      }
    }
  ]
}
```

`tests/fixtures/pplx-response-events.json` — minimal valid p4 payload:

```json
{
  "id": "test",
  "model": "sonar-pro",
  "usage": {"prompt_tokens": 100, "completion_tokens": 400, "total_tokens": 500},
  "choices": [
    {
      "index": 0,
      "finish_reason": "stop",
      "message": {
        "role": "assistant",
        "content": "{\"digest_section\":\"Strategic Expos, Trade Events & Export Opportunities\",\"events_and_opportunities\":[{\"rank\":1,\"name\":\"E1\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/1\"},{\"rank\":2,\"name\":\"E2\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/2\"},{\"rank\":3,\"name\":\"E3\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/3\"},{\"rank\":4,\"name\":\"E4\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/4\"},{\"rank\":5,\"name\":\"E5\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/5\"},{\"rank\":6,\"name\":\"E6\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/6\"},{\"rank\":7,\"name\":\"E7\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/7\"},{\"rank\":8,\"name\":\"E8\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/8\"},{\"rank\":9,\"name\":\"E9\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/9\"},{\"rank\":10,\"name\":\"E10\",\"type\":\"Expo/Event\",\"announcement_date\":\"2026-01-01\",\"event_date\":\"2026-08-10\",\"location\":\"Manila\",\"summary\":\"A. B.\",\"link\":\"https://e.com/10\"}]}"
      }
    }
  ]
}
```

- [ ] **Step 2: Add failing tests**

Append:

```python
import httpx
import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _news_response_body():
    return json.loads((FIXTURES / "pplx-response-news.json").read_text())


def _events_response_body():
    return json.loads((FIXTURES / "pplx-response-events.json").read_text())


@pytest.mark.asyncio
async def test_fetch_section_returns_validated_payload(monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))  # no-sleep for tests

    def handler(request):
        return httpx.Response(200, json=_news_response_body())

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await fb.fetch_section(client, "p1", api_key="k", today=date(2026, 4, 15))
    assert result.payload["news_items"][0]["headline"] == "H1"
    assert result.retries == 0
    assert result.tokens_out == 500


@pytest.mark.asyncio
async def test_fetch_section_retries_on_5xx_then_succeeds(monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, text="busy")
        return httpx.Response(200, json=_news_response_body())

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await fb.fetch_section(client, "p1", api_key="k", today=date(2026, 4, 15))
    assert calls["n"] == 3
    assert result.retries == 2


@pytest.mark.asyncio
async def test_fetch_section_gives_up_after_max_retries(monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))

    def handler(request):
        return httpx.Response(503, text="still busy")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(fb.FetchError):
            await fb.fetch_section(client, "p1", api_key="k", today=date(2026, 4, 15))
```

Note `pytest-asyncio` isn't in requirements. We need to add it.

- [ ] **Step 3: Add `pytest-asyncio` to requirements.txt**

```
pytest>=8.0.0
pytest-asyncio>=0.23
httpx>=0.27
python-dotenv>=1.0
jsonschema>=4.0
```

Then `pip install -r requirements.txt`.

- [ ] **Step 4: Add asyncio config**

Create `pytest.ini` at repo root:

```ini
[pytest]
asyncio_mode = auto
```

- [ ] **Step 5: Run — should fail**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: new failures (`fetch_section` not defined).

- [ ] **Step 6: Implement `fetch_section`**

Add to `fetch-briefings.py`:

```python
from dataclasses import dataclass

import httpx


class FetchError(RuntimeError):
    """Raised when a section ultimately fails after all retries."""


@dataclass
class FetchResult:
    section: str
    payload: dict[str, Any]
    latency_s: float
    tokens_in: int
    tokens_out: int
    retries: int


async def fetch_section(
    client: httpx.AsyncClient,
    section: str,
    api_key: str,
    today: date,
) -> FetchResult:
    """Call Perplexity for one section. Retry on transient errors / schema failures."""
    request_body = build_request(section, today=today)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):  # attempt 0..MAX_RETRIES
        start = time.monotonic()
        try:
            resp = await client.post(
                PPLX_URL, headers=headers, json=request_body, timeout=60.0
            )
        except (httpx.TransportError, httpx.TimeoutException) as e:
            last_exc = e
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        if resp.status_code == 429 or 500 <= resp.status_code < 600:
            last_exc = FetchError(f"{section} HTTP {resp.status_code}: {resp.text[:200]}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        if resp.status_code != 200:
            # Non-transient: don't retry.
            raise FetchError(f"{section} HTTP {resp.status_code}: {resp.text[:500]}")

        body = resp.json()
        content = body["choices"][0]["message"]["content"]
        try:
            payload = json.loads(content)
            validate_payload(section, payload)
        except Exception as e:
            last_exc = FetchError(f"{section} validation failed: {e}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        usage = body.get("usage", {})
        return FetchResult(
            section=section,
            payload=payload,
            latency_s=time.monotonic() - start,
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
            retries=attempt,
        )

    raise FetchError(f"{section} gave up after {MAX_RETRIES} retries: {last_exc}")
```

- [ ] **Step 7: Run — should pass**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 12 passing.

- [ ] **Step 8: Commit**

```bash
git add fetch-briefings.py tests/ requirements.txt pytest.ini
git commit -m "feat(fetch): add single-section API call with retry on 429/5xx/validation"
```

---

## Task 8: `fetch-briefings.py` — parallel fetch all 4, atomic write, skip-if-exists

**Files:**
- Modify: `fetch-briefings.py`
- Modify: `tests/test_fetch_briefings.py`

- [ ] **Step 1: Add failing tests**

Append:

```python
@pytest.mark.asyncio
async def test_fetch_all_writes_raw_files_atomically(tmp_path, monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))

    def handler(request):
        body = json.loads(request.content)
        is_p4 = "events_and_opportunities" in body["response_format"]["json_schema"]["schema"]["properties"]
        return httpx.Response(200, json=(_events_response_body() if is_p4 else _news_response_body()))

    transport = httpx.MockTransport(handler)
    day = tmp_path / "2026-04" / "2026-04-15"
    await fb.fetch_all(day=day, api_key="k", today=date(2026, 4, 15), transport=transport)

    for n in fb.SECTION_IDS:
        p = day / "raw" / f"{n}.json"
        assert p.exists()
        data = json.loads(p.read_text())
        assert "digest_section" in data


@pytest.mark.asyncio
async def test_cli_skip_if_raw_complete(tmp_path, monkeypatch, capsys):
    fb = _load()
    day = tmp_path / "2026-04" / "2026-04-15"
    (day / "raw").mkdir(parents=True)
    for n in fb.SECTION_IDS:
        (day / "raw" / f"{n}.json").write_text("{}")

    # Should return without hitting network
    rc = await fb.run(
        briefings_root=tmp_path, today=date(2026, 4, 15),
        api_key="k", force=False, transport=None,
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "skip" in out.lower()
```

- [ ] **Step 2: Run — should fail**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: `fetch_all` / `run` not defined.

- [ ] **Step 3: Implement `fetch_all` and `run`**

Add to `fetch-briefings.py`:

```python
def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


# Rough Perplexity sonar-pro pricing (USD per 1M tokens). Adjust if docs change.
PRICE_IN_PER_MTOK = 3.0
PRICE_OUT_PER_MTOK = 15.0
PRICE_PER_REQUEST = 0.005


def _estimate_cost(tokens_in: int, tokens_out: int) -> float:
    return (
        PRICE_PER_REQUEST
        + tokens_in * PRICE_IN_PER_MTOK / 1_000_000
        + tokens_out * PRICE_OUT_PER_MTOK / 1_000_000
    )


def _log_line(result: FetchResult) -> str:
    cost = _estimate_cost(result.tokens_in, result.tokens_out)
    ts = datetime.now(ZoneInfo("Asia/Manila")).isoformat(timespec="seconds")
    return (
        f"{ts}  {result.section}  {MODEL}  ok  "
        f"lat={result.latency_s:.1f}s  in={result.tokens_in} out={result.tokens_out} tok  "
        f"est=${cost:.3f}  retries={result.retries}\n"
    )


async def fetch_all(
    day: Path,
    api_key: str,
    today: date,
    transport: httpx.BaseTransport | None = None,
) -> list[FetchResult]:
    """Fetch all 4 sections in parallel and write to `day/raw/`."""
    log_path = day / "run.log"
    day.mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(transport=transport) as client:
        tasks = [
            fetch_section(client, s, api_key=api_key, today=today)
            for s in SECTION_IDS
        ]
        results = await asyncio.gather(*tasks)

    # Write raw files + log. Collect soft warnings.
    log_lines: list[str] = []
    for r in results:
        _atomic_write_json(day / "raw" / f"{r.section}.json", r.payload)
        log_lines.append(_log_line(r))
        if r.section == "p4":
            items = r.payload.get("events_and_opportunities", [])
            warnings = sentence_count_warnings(items, field="summary", prefix=r.section)
        else:
            items = r.payload.get("news_items", [])
            warnings = sentence_count_warnings(items, field="summary", prefix=r.section)
        for w in warnings:
            log_lines.append(f"  WARN: {w}\n")

    total_cost = sum(_estimate_cost(r.tokens_in, r.tokens_out) for r in results)
    wall = max(r.latency_s for r in results)
    log_lines.append(f"total: ~${total_cost:.3f}  wall: {wall:.1f}s\n")
    with log_path.open("a") as f:
        f.writelines(log_lines)

    return results


async def run(
    briefings_root: Path,
    today: date,
    api_key: str,
    force: bool,
    transport: httpx.BaseTransport | None = None,
) -> int:
    day = day_dir(briefings_root, today)
    if raw_is_complete(day) and not force:
        print(f"[fetch] skip: {day}/raw already complete (use --force-fetch to overwrite)")
        return 0
    try:
        await fetch_all(day=day, api_key=api_key, today=today, transport=transport)
    except FetchError as e:
        print(f"[fetch] ERROR: {e}", file=sys.stderr)
        return 2
    print(f"[fetch] wrote 4 files → {day}/raw")
    return 0
```

- [ ] **Step 4: Run — should pass**

Run: `pytest tests/test_fetch_briefings.py -v`
Expected: 14 passing.

- [ ] **Step 5: Commit**

```bash
git add fetch-briefings.py tests/test_fetch_briefings.py
git commit -m "feat(fetch): parallel 4-section fetch with atomic writes, skip-if-exists, run.log"
```

---

## Task 9: `fetch-briefings.py` — CLI entrypoint

**Files:**
- Modify: `fetch-briefings.py`

- [ ] **Step 1: Replace `main()` in `fetch-briefings.py`**

```python
def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fetch daily Perplexity briefing")
    p.add_argument("--force-fetch", action="store_true",
                   help="Overwrite today's raw/ even if it's already populated.")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD (defaults to today in Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=BRIEFINGS,
                   help="Override the briefings/ root (for testing).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv  # lazy so tests don't need it
    load_dotenv(ROOT / ".env")
    api_key = os.environ.get("PPLX_API_KEY")
    if not api_key:
        print("ERROR: PPLX_API_KEY not set. Copy .env.example to .env and fill it in.",
              file=sys.stderr)
        return 1

    args = _parse_args(argv if argv is not None else sys.argv[1:])
    today = date.fromisoformat(args.date) if args.date else today_ph()
    return asyncio.run(run(
        briefings_root=args.briefings_dir,
        today=today,
        api_key=api_key,
        force=args.force_fetch,
    ))


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Smoke-test the CLI help**

Run: `python3 fetch-briefings.py --help`
Expected: argparse help text prints without error.

- [ ] **Step 3: Smoke-test missing key path**

Run: `PPLX_API_KEY= python3 fetch-briefings.py`
Expected: exits 1 with the ERROR message about `.env`.

- [ ] **Step 4: Make executable and commit**

```bash
chmod +x fetch-briefings.py
git add fetch-briefings.py
git commit -m "feat(fetch): add CLI entrypoint with --force-fetch/--date/--briefings-dir"
```

---

## Task 10: Modify `parse-briefing.py` for date-folder layout

Preserve `run_pipeline()`'s signature (existing tests depend on it). Add a thin `main()` that resolves paths from a `--date` / `--briefings-dir` pair.

**Files:**
- Modify: `parse-briefing.py`
- Modify: `tests/test_parse_briefing.py`

- [ ] **Step 1: Add a failing integration test**

Append to `tests/test_parse_briefing.py`:

```python
def test_cli_reads_raw_writes_staged_under_date_folder(tmp_path, monkeypatch):
    import subprocess

    briefings = tmp_path / "briefings"
    raw = briefings / "2026-04" / "2026-04-14" / "raw"
    raw.mkdir(parents=True)
    # Copy fixtures into raw/
    for name in ("p1", "p2", "p3", "p4"):
        (raw / f"{name}.json").write_text(
            (FIXTURES / f"{name}-test.json").read_text()
        )

    result = subprocess.run(
        [
            "python3", str(ROOT / "parse-briefing.py"),
            "--date", "2026-04-14",
            "--briefings-dir", str(briefings),
        ],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr

    staged = briefings / "2026-04" / "2026-04-14" / "staged"
    for name in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / name).exists(), f"missing {name}"
```

- [ ] **Step 2: Run — should fail**

Run: `pytest tests/test_parse_briefing.py -v`
Expected: existing 7 pass, new one fails (unrecognized `--date`).

- [ ] **Step 3: Update `main()` in `parse-briefing.py`**

Replace the existing `main()` and add a helper. Keep `run_pipeline()` untouched:

```python
def _day_dir(briefings_root: Path, d: str) -> Path:
    # d is "YYYY-MM-DD"
    return briefings_root / d[:7] / d


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description="Stage raw briefing JSON for Typst")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD date folder to process. Defaults to today (Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=ROOT / "briefings",
                   help="Briefings root (default: ./briefings).")
    args = p.parse_args()

    if args.date:
        brief_date = args.date
    else:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        brief_date = datetime.now(ZoneInfo("Asia/Manila")).date().isoformat()

    day = _day_dir(args.briefings_dir, brief_date)
    raw = day / "raw"
    staged = day / "staged"

    inputs = {n: raw / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    for n, path in inputs.items():
        if not path.exists():
            print(f"ERROR: missing {path}", file=sys.stderr)
            return 2

    run_pipeline(inputs, staged, brief_date=brief_date)
    print(f"[parse-briefing] staged 4 files + meta → {staged}")
    return 0
```

Also update the existing import block to import `re`, `Path`, etc. (it already does; just confirm it compiles).

- [ ] **Step 4: Run — all parse-briefing tests should pass**

Run: `pytest tests/test_parse_briefing.py -v`
Expected: 8 passing.

- [ ] **Step 5: Commit**

```bash
git add parse-briefing.py tests/test_parse_briefing.py
git commit -m "feat(parse): route reads/writes through briefings/YYYY-MM/YYYY-MM-DD/"
```

---

## Task 11: Rewrite `build.sh`

**Files:**
- Modify: `build.sh`

- [ ] **Step 1: Replace `build.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

NO_FETCH=0
FORCE_FETCH=0
DATE_OVERRIDE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-fetch) NO_FETCH=1; shift ;;
    --force-fetch) FORCE_FETCH=1; shift ;;
    --date) DATE_OVERRIDE="$2"; shift 2 ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--no-fetch] [--force-fetch] [--date YYYY-MM-DD]

  (default)       Fetch today from Perplexity (if raw/ not complete) and render.
  --no-fetch      Skip the API call. Re-render today from cached raw/. Fails if raw/ missing.
  --force-fetch   Overwrite today's raw/ before rendering.
  --date DATE     Re-render a past day from its cached raw/. Implies --no-fetch.
EOF
      exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$DATE_OVERRIDE" ]]; then
  NO_FETCH=1
  TODAY="$DATE_OVERRIDE"
else
  TODAY=$(TZ=Asia/Manila date +%F)
fi

MONTH="${TODAY:0:7}"
DAY_DIR="briefings/${MONTH}/${TODAY}"

# Ensure fonts are downloaded (no-op if already present)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null | grep -v .gitkeep)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Fetch step
if [[ "$NO_FETCH" -eq 1 ]]; then
  if [[ ! -d "${DAY_DIR}/raw" ]] || [[ -z "$(ls -A "${DAY_DIR}/raw" 2>/dev/null)" ]]; then
    echo "ERROR: --no-fetch but ${DAY_DIR}/raw is empty. Run without --no-fetch first." >&2
    exit 3
  fi
  echo "[build] skipping fetch (--no-fetch)"
else
  FETCH_ARGS=(--date "$TODAY")
  if [[ "$FORCE_FETCH" -eq 1 ]]; then FETCH_ARGS+=(--force-fetch); fi
  python3 fetch-briefings.py "${FETCH_ARGS[@]}"
fi

# Parse/stage
python3 parse-briefing.py --date "$TODAY"

# Typst reads `assets/` by convention; symlink it to today's staged dir.
rm -f assets
ln -s "${DAY_DIR}/staged" assets

# Render main PDF
typst compile typst-template.typ "${DAY_DIR}/briefing.pdf" --font-path fonts
PAGES=$(pdfinfo "${DAY_DIR}/briefing.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
echo "Done: ${DAY_DIR}/briefing.pdf (${PAGES:-?} pages)"

# Render spillover PDF (only if overflow)
if typst compile typst-spillover.typ "${DAY_DIR}/briefing-spillover.pdf" --font-path fonts 2>/dev/null; then
  SPILL_PAGES=$(pdfinfo "${DAY_DIR}/briefing-spillover.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
  echo "Done: ${DAY_DIR}/briefing-spillover.pdf (${SPILL_PAGES:-?} pages)"
else
  # No spillover today; remove any stale spillover PDF from a previous run
  rm -f "${DAY_DIR}/briefing-spillover.pdf"
  echo "No spillover today (all items fit)"
fi
```

- [ ] **Step 2: Verify script syntax**

Run: `bash -n build.sh`
Expected: no output (syntax OK).

- [ ] **Step 3: Verify `--help`**

Run: `./build.sh --help`
Expected: usage text prints.

- [ ] **Step 4: Commit**

```bash
git add build.sh
git commit -m "feat(build): add fetch/no-fetch/force-fetch/date flags and route through date folders"
```

---

## Task 12: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create `README.md`**

````markdown
# grs-daily — Daily Executive Briefing

Automated morning intelligence briefing for a holding-company CEO. Fetches
four curated news/events digests from Perplexity each morning and renders
them into a single PDF via Typst.

## One-time setup

```bash
# 1. Clone and enter
git clone <repo-url> && cd grs-daily

# 2. Python env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Typst (the PDF typesetter) and pdfinfo
#    macOS:   brew install typst poppler
#    Ubuntu:  sudo apt install typst poppler-utils
#    (or: see https://typst.app/docs for other platforms)

# 4. Perplexity API key
cp .env.example .env
# Edit .env and paste your pplx-... key.

# 5. Fonts (one-time download)
./scripts/fetch-fonts.sh
```

## Daily use

```bash
./build.sh
```

That's it. Outputs land in `briefings/YYYY-MM/YYYY-MM-DD/briefing.pdf`.

### Flags

| Flag | Effect |
| --- | --- |
| `./build.sh` | Default. Fetches from Perplexity if today's `raw/` isn't complete, then renders. Re-running is safe; skips the API call once `raw/` is populated. |
| `./build.sh --no-fetch` | Skip the API. Re-render today from cached JSON. Use while iterating on Typst. |
| `./build.sh --force-fetch` | Force a fresh fetch even if today's `raw/` exists. Use if a run looks weak. |
| `./build.sh --date YYYY-MM-DD` | Re-render a past day from its cached `raw/`. Implies `--no-fetch`. |

## Folder layout

```
briefings/
  2026-04/
    2026-04-15/
      raw/              # exact Perplexity API responses (gitignored)
        p1.json p2.json p3.json p4.json
      staged/           # sanitized, sorted, filtered for Typst (gitignored)
        p1.json p2.json p3.json p4.json brief-meta.json
      briefing.pdf            # ✅ committed
      briefing-spillover.pdf  # ✅ committed (when overflow)
      run.log                 # per-call timing, tokens, cost (gitignored)
```

## Editing the prompts

Topic lists and wording live in `prompts/`:

- `prompts/p1.md` — Global Macro, Vietnam, Risk Watch
- `prompts/p2.md` — Philippine Core Ops & Finance
- `prompts/p3.md` — Philippine Real Estate & Tourism
- `prompts/p4.md` — Expos, Events, Export
- `prompts/_system_analyst.md` — shared voice/style for p1–p3
- `prompts/_system_events.md` — voice/style for p4

Mechanical rules ("last 7 days", "output valid JSON", "ranked by impact") are
**not** in these files — they're enforced by Perplexity API parameters and
JSON schemas in `schemas/`.

## Cost

Each run makes 4 `sonar-pro` calls. Typical cost: **$0.05–$0.12 per day**
(~$2–$4/month). See `run.log` for per-run actuals.

## Troubleshooting

- **`ERROR: PPLX_API_KEY not set`** — you haven't copied `.env.example` to `.env` or the file is missing the key.
- **Fetch fails with HTTP 429** — rate-limited. The script retries 3× with backoff; if it still fails, wait a minute and rerun.
- **Fetch fails with `validation failed`** — model returned malformed JSON 3 times. Check `run.log` for details; rerun with `--force-fetch`.
- **PDF looks wrong / stale** — run `./build.sh --force-fetch`.
- **Want to regenerate a past day's PDF** — `./build.sh --date 2026-04-10` (needs that day's `raw/` to still exist).

## Tests

```bash
pytest -v
```
````

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with setup, daily usage, troubleshooting"
```

---

## Task 13: End-to-end smoke test (no network)

**Files:**
- Create: `tests/test_e2e_no_network.py`

- [ ] **Step 1: Write the test**

```python
"""End-to-end smoke test: run the whole pipeline with a mocked Perplexity server."""
import asyncio
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load():
    spec = importlib.util.spec_from_file_location(
        "fetch_briefings", ROOT / "fetch-briefings.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_briefings"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_fetch_then_parse_produces_staged_files(tmp_path, monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))

    news_body = json.loads((FIXTURES / "pplx-response-news.json").read_text())
    events_body = json.loads((FIXTURES / "pplx-response-events.json").read_text())

    def handler(request):
        body = json.loads(request.content)
        is_p4 = "events_and_opportunities" in body["response_format"]["json_schema"]["schema"]["properties"]
        return httpx.Response(200, json=(events_body if is_p4 else news_body))

    transport = httpx.MockTransport(handler)
    today = date(2026, 4, 15)
    rc = asyncio.run(fb.run(
        briefings_root=tmp_path, today=today,
        api_key="k", force=True, transport=transport,
    ))
    assert rc == 0

    day = tmp_path / "2026-04" / "2026-04-15"
    for n in ("p1", "p2", "p3", "p4"):
        assert (day / "raw" / f"{n}.json").exists()
    assert (day / "run.log").exists()

    # Now run parse-briefing.py via subprocess
    import subprocess
    result = subprocess.run(
        [
            "python3", str(ROOT / "parse-briefing.py"),
            "--date", "2026-04-15",
            "--briefings-dir", str(tmp_path),
        ],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    staged = day / "staged"
    for n in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / n).exists()
```

- [ ] **Step 2: Run — should pass**

Run: `pytest tests/test_e2e_no_network.py -v`
Expected: 1 passing.

- [ ] **Step 3: Run the full suite**

Run: `pytest -v`
Expected: everything green (8 parse + 14 fetch + 4 schema + 1 e2e = 27 passing).

- [ ] **Step 4: Commit**

```bash
git add tests/test_e2e_no_network.py
git commit -m "test: add end-to-end smoke test with mocked Perplexity server"
```

---

## Task 14: First real run + verification

This task validates the whole system against real Perplexity. It's manual — you watch and confirm.

- [ ] **Step 1: Confirm `.env` has your key**

```bash
grep PPLX_API_KEY .env
```

Expected: one line with a `pplx-...` value.

- [ ] **Step 2: Run the pipeline**

```bash
./build.sh
```

Expected: 4 API calls complete in ~15–30s; `briefings/2026-04/2026-04-15/briefing.pdf` exists; page count is printed.

- [ ] **Step 3: Inspect the run log**

```bash
cat briefings/2026-04/2026-04-15/run.log
```

Expected: 4 `ok` lines with reasonable token counts; total cost under $0.15; any WARN lines about sentence counts noted but not blocking.

- [ ] **Step 4: Open the PDF and eyeball**

Expected: content is current (this week's news), rankings feel business-relevant, sources are reputable.

- [ ] **Step 5: Test `--no-fetch`**

```bash
./build.sh --no-fetch
```

Expected: no API call; PDF re-renders from cached JSON.

- [ ] **Step 6: Commit today's PDFs**

```bash
git add briefings/2026-04/2026-04-15/briefing.pdf
[[ -f briefings/2026-04/2026-04-15/briefing-spillover.pdf ]] && git add briefings/2026-04/2026-04-15/briefing-spillover.pdf
git commit -m "brief: 2026-04-15 daily briefing"
```

---

## Self-Review notes

- Covered every spec section: API call shapes (Task 5), schemas (Task 2), prompts (Task 3), validation + sentence check (Task 6), retry/parallelism (Tasks 7–8), skip-if-exists/atomic write (Task 8), CLI (Task 9), parse-briefing date-folder routing (Task 10), build.sh flags (Task 11), README (Task 12), tests (Tasks 2, 4–8, 10, 13), real-world validation (Task 14).
- Types/names consistent throughout: `FetchResult`, `FetchError`, `SECTION_IDS`, `day_dir`, `raw_is_complete`, `build_request`, `validate_payload`, `sentence_count_warnings`, `fetch_section`, `fetch_all`, `run` — same spellings in tests and implementation.
- Typst files untouched per spec — `build.sh` maintains an `assets` symlink into today's `staged/` so the existing templates work unchanged.
- Deferred items (domain filters, cross-section dedup, cron) explicitly out of scope.
