# v2: Filter, Dedup, Rewrite — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add template refresh + YouTube source filter + intra-day Jaccard dedup + cross-day Jaccard dedup + Gemini rewrite + item-count bump to the existing v1 pipeline.

**Architecture:** Insert a new `filter-briefings.py` stage between fetch and parse, producing `filtered/` output. Modify `parse-briefing.py` to read from `filtered/`, run Gemini rewrite on p1/p2/p3 summaries, and write to `staged/`. Helper libraries split across `lib/youtube.py`, `lib/jaccard.py`, `lib/gemini.py` so each unit has one responsibility and is independently testable.

**Tech Stack:** Python 3 + `httpx` (async HTTP for YT), `google-genai` (Gemini SDK), existing `pytest`, Typst.

**Spec:** `docs/superpowers/specs/2026-04-15-v2-filter-dedup-rewrite-design.md`

---

## File Structure

**New files:**
- `filter-briefings.py` — orchestrator: YT filter → intra-day Jaccard → cross-day Jaccard, per-section
- `lib/__init__.py` — empty (marker)
- `lib/youtube.py` — URL detection, channel resolution, sub-count lookup, filter pass
- `lib/jaccard.py` — tokenize, similarity, intra-day dedup, cross-day dedup, historical loader
- `lib/gemini.py` — async rewrite-one, parallel batch with \r progress
- `tests/test_youtube.py`
- `tests/test_jaccard.py`
- `tests/test_gemini.py`
- `tests/test_filter_briefings.py`
- `tests/fixtures/yt-response-channel-stats.json`
- `tests/fixtures/yt-response-video-snippet.json`

**Modified files:**
- `parse-briefing.py` — reads `filtered/`, calls Gemini rewrite (p1/p2/p3 only), writes `staged/`. Adds `--no-rewrite` flag.
- `fetch-briefings.py` — `MAX_TOKENS = 4000 → 10000`.
- `prompts/p1.md`, `p2.md`, `p3.md` — target ~30 items.
- `schemas/news_section.json` — `minItems: 10 → 15`, `maxItems: 15 → 35`.
- `build.sh` — add filter stage; add `--no-rewrite` flag.
- `requirements.txt` — add `google-genai>=1.0`.
- `.env.example` — add `YT_API_KEY`, `GEMINI_API_KEY`.
- `.gitignore` — add `briefings/**/filtered/`.
- `README.md` — full rewrite (v2 flow, all flags, new env vars, troubleshooting).
- `typst-common.typ`, `typst-template.typ`, `typst-spillover.typ` — wholesale copy from `.temp/` then delete `.temp/`.
- `tests/test_e2e_no_network.py` — extend to mock YT + Gemini.

**Untouched:** `fetch-briefings.py` (aside from one-line MAX_TOKENS bump), `scripts/fetch-fonts.sh`, font files, the existing `schemas/events_section.json`.

---

## Task 1: Template swap

Wholesale copy `.temp/` typst files over their live counterparts. Delete `.temp/`. Re-render yesterday's briefing to verify the new look.

**Files:**
- Modify (overwrite): `typst-common.typ`, `typst-template.typ`, `typst-spillover.typ`
- Delete: `.temp/` directory

- [ ] **Step 1: Copy templates over**

```bash
cp .temp/typst-common.typ typst-common.typ
cp .temp/typst-template.typ typst-template.typ
cp .temp/typst-spillover.typ typst-spillover.typ
```

- [ ] **Step 2: Delete `.temp/`**

```bash
rm -rf .temp
```

- [ ] **Step 3: Re-render yesterday's briefing to smoke-test**

Yesterday's `raw/` should exist from the v1 live run. `--no-fetch` re-renders without hitting Perplexity; `--no-rewrite` doesn't exist yet so we rely on original summaries. But the template change affects only rendering, not parse-briefing. Re-render:

```bash
./build.sh --date 2026-04-15
```

Expected: `briefings/2026-04/2026-04-15/briefing.pdf` regenerates (~ several pages), Typst prints warnings about fonts (pre-existing) but no errors.

Note: the new template expects `**bold**` inline markdown in summaries via `highlight-text()`. Since v1 summaries don't contain `**`, the function returns the string plain — no visual bolding yet. That's fine; bolding arrives with Gemini in a later task.

- [ ] **Step 4: Commit the templates (the regenerated PDF comes later)**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add typst-common.typ typst-template.typ typst-spillover.typ
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  rm -rf .temp 2>/dev/null || true
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(typst): swap to v2 templates — lighter type, minimalist headers, inline-bold summaries"
```

Note: `.temp/` isn't tracked in git (it wasn't added; only existed on disk). The `git rm -rf .temp` will fail silently; no-op. The `rm -rf .temp` from Step 2 already removed it from disk.

---

## Task 2: Item count bump

Update prompts to target ~30 items; widen schema bounds; bump `MAX_TOKENS`.

**Files:**
- Modify: `prompts/p1.md`, `prompts/p2.md`, `prompts/p3.md`
- Modify: `schemas/news_section.json`
- Modify: `fetch-briefings.py` (one line)
- Modify: `tests/test_schemas.py` (update fixture sizes)

- [ ] **Step 1: Update `prompts/p1.md`**

Replace the entire file with:

```
Produce approximately 30 news items (minimum 15, maximum 35) covering:

- World Macro & Tech: Iran conflict and its implications on global oil; AI advances and their immediate business applications/disruptions.
- Vietnam Expansion: Vietnam macroeconomic updates; emerging e-commerce trends in Vietnam; regulatory or business environment news relevant to foreign holding companies entering Vietnam.
- Global E-commerce: Major shifts in global e-commerce, supply chain, and digital consumer behavior.
- Risk Watch: Identify 2–3 emerging macroeconomic threats, technological shifts, or cross-industry opportunities that a holding company in the aforementioned sectors might be missing.

Set digest_section to "Global Macro, Vietnam & Risk Watch".
```

- [ ] **Step 2: Update `prompts/p2.md`**

```
Produce approximately 30 news items (minimum 15, maximum 35) covering:

- Philippine Macro: Philippine politics and economy; current interest rates, inflation data, and exchange rates.
- Philippine E-commerce & Retail: Major shifts in Philippine e-commerce, digital consumer behavior, supply chain updates, and local retail trends.
- Philippine Consumer Finance (High Priority): SSS and GSIS pension news/updates; new rules or regulations affecting consumer finance and pension loans; news regarding specific industry players (Asialink, Esquire, ASA Microfinance, etc.).
- Advertising: News regarding outdoor advertising regulations or innovations in the Philippines.

Set digest_section to "Philippine Core Operations & Finance".
```

- [ ] **Step 3: Update `prompts/p3.md`**

```
Produce approximately 30 news items (minimum 15, maximum 35) covering:

- Metro Manila Premium Real Estate: Updates on luxury condos and commercial office space specifically in BGC and Makati; data on current pricing, price changes, and occupancy/vacancy rates.
- Key Tourism Assets (Palawan, Siargao, Boracay, El Nido):
  * Infrastructure: New or planned developments for airports, roads, seaports, and hospitals in these specific areas.
  * Property Value Drivers: Any new massive real estate developments, government zoning changes, or beachfront festivals/trends that might alter the value of surrounding real estate.

Set digest_section to "Philippine Real Estate & Tourism Assets".
```

- [ ] **Step 4: Update `schemas/news_section.json`**

Change `minItems: 10` → `minItems: 15` and `maxItems: 15` → `maxItems: 35` under `news_items`. Exact replacement:

Find:
```json
    "news_items": {
      "type": "array",
      "minItems": 10,
      "maxItems": 15,
```

Replace with:
```json
    "news_items": {
      "type": "array",
      "minItems": 15,
      "maxItems": 35,
```

- [ ] **Step 5: Update `tests/test_schemas.py`**

The existing `test_news_schema_accepts_valid_payload` fixture generates 12 items (`range(1, 13)`). With the new min of 15, that test will fail. Fix: change the range to produce 20 items.

Find:
```python
            for i in range(1, 13)
```

There are two occurrences in the file (inside `test_news_schema_accepts_valid_payload` and `test_news_schema_rejects_missing_sources`). Update both to:

```python
            for i in range(1, 21)
```

(20 items — comfortably above the new min of 15, well below max of 35.)

- [ ] **Step 6: Update `fetch-briefings.py` MAX_TOKENS**

Find the line `MAX_TOKENS = 4000` and change to `MAX_TOKENS = 10000`.

- [ ] **Step 7: Run schema tests**

```bash
source venv/bin/activate && pytest tests/test_schemas.py -v
```

Expected: 4 passing (now with 20-item fixture).

- [ ] **Step 8: Run full suite — check nothing else broke**

```bash
source venv/bin/activate && pytest -v
```

Expected: 27 passing (unchanged count — we didn't add tests yet).

- [ ] **Step 9: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add prompts/ schemas/news_section.json fetch-briefings.py tests/test_schemas.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat: bump item target to ~30 for p1/p2/p3; schema min 15 max 35; max_tokens 10000"
```

---

## Task 3: `lib/` package + YouTube URL detection

Start the `lib/` package with an empty `__init__.py` and two pure functions in `lib/youtube.py`: `is_youtube_url(url)` and `extract_from_url(url)`.

**Files:**
- Create: `lib/__init__.py` (empty)
- Create: `lib/youtube.py`
- Create: `tests/test_youtube.py`

- [ ] **Step 1: Write failing tests `tests/test_youtube.py`**

```python
"""Tests for lib/youtube.py — URL detection, channel resolution, sub-count filter."""
import pytest

from lib.youtube import extract_from_url, is_youtube_url


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/watch?v=abc123", True),
    ("https://youtube.com/watch?v=abc123", True),
    ("https://m.youtube.com/watch?v=abc123", True),
    ("https://youtu.be/abc123", True),
    ("https://www.youtube.com/channel/UCxxxx", True),
    ("https://www.youtube.com/@SomeHandle", True),
    ("https://reuters.com/article/123", False),
    ("https://bloomberg.com/news/articles/xyz", False),
    ("https://twitter.com/someuser/status/1", False),
    ("https://x.com/someuser/status/1", False),
    ("not a url", False),
])
def test_is_youtube_url(url, expected):
    assert is_youtube_url(url) is expected


@pytest.mark.parametrize("url,kind,value", [
    ("https://www.youtube.com/watch?v=abc123", "video", "abc123"),
    ("https://youtu.be/abc123", "video", "abc123"),
    ("https://youtube.com/watch?v=xyz&t=45s", "video", "xyz"),
    ("https://www.youtube.com/channel/UCfoo", "channel", "UCfoo"),
    ("https://www.youtube.com/@SomeHandle", "handle", "SomeHandle"),
    ("https://www.youtube.com/@SomeHandle/videos", "handle", "SomeHandle"),
])
def test_extract_from_url(url, kind, value):
    assert extract_from_url(url) == (kind, value)


def test_extract_from_url_unknown_shape_returns_none():
    assert extract_from_url("https://www.youtube.com/playlist?list=PLabc") is None
    assert extract_from_url("https://reuters.com/x") is None
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_youtube.py -v
```

Expected: ModuleNotFoundError for `lib.youtube`.

- [ ] **Step 3: Create `lib/__init__.py`**

Empty file:

```bash
mkdir -p lib && touch lib/__init__.py
```

- [ ] **Step 4: Create `lib/youtube.py`**

```python
"""YouTube source filter: URL detection, channel resolution, sub-count lookup."""
from __future__ import annotations

import re
from typing import Optional
from urllib.parse import parse_qs, urlparse

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}


def is_youtube_url(url: str) -> bool:
    """True if the URL is a YouTube link."""
    try:
        host = urlparse(url).hostname or ""
    except Exception:
        return False
    return host.lower() in _YT_HOSTS


def extract_from_url(url: str) -> Optional[tuple[str, str]]:
    """Return (kind, value) for a recognized YouTube URL shape.

    kind is one of "video" (value = video id), "channel" (value = channel id
    starting with UC), or "handle" (value = handle without @). Returns None
    if the URL is not YouTube or is an unrecognized shape (e.g. playlist).
    """
    if not is_youtube_url(url):
        return None
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    # youtu.be/<videoId>
    if host == "youtu.be":
        vid = path.lstrip("/").split("/")[0]
        return ("video", vid) if vid else None

    # youtube.com/watch?v=<videoId>
    if path == "/watch":
        qs = parse_qs(parsed.query)
        vid = qs.get("v", [None])[0]
        return ("video", vid) if vid else None

    # youtube.com/channel/UCxxxx[/...]
    m = re.match(r"^/channel/(UC[\w\-]+)", path)
    if m:
        return ("channel", m.group(1))

    # youtube.com/@handle[/...]
    m = re.match(r"^/@([\w\-.]+)", path)
    if m:
        return ("handle", m.group(1))

    return None
```

- [ ] **Step 5: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_youtube.py -v
```

Expected: 12 parametrized cases passing, plus 1 unknown-shape test = 13 passing.

- [ ] **Step 6: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/__init__.py lib/youtube.py tests/test_youtube.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(lib): add YouTube URL detection and extraction"
```

---

## Task 4: YouTube API client + sub-count lookup + filter pass

Add async functions that call the YouTube Data API v3 to resolve a URL to a channel ID and fetch its subscriber count. Include the per-item filter that removes bad sources.

**Files:**
- Modify: `lib/youtube.py`
- Modify: `tests/test_youtube.py`
- Create: `tests/fixtures/yt-response-channel-stats.json`
- Create: `tests/fixtures/yt-response-video-snippet.json`

- [ ] **Step 1: Create test fixtures**

`tests/fixtures/yt-response-channel-stats.json`:

```json
{
  "items": [
    {
      "id": "UCfoo",
      "statistics": {
        "subscriberCount": "123456",
        "viewCount": "99999",
        "videoCount": "42"
      }
    }
  ]
}
```

`tests/fixtures/yt-response-video-snippet.json`:

```json
{
  "items": [
    {
      "id": "abc123",
      "snippet": {
        "channelId": "UCfoo",
        "title": "Test video",
        "channelTitle": "Test Channel"
      }
    }
  ]
}
```

- [ ] **Step 2: Add failing tests**

Append to `tests/test_youtube.py`:

```python
import json
from pathlib import Path

import httpx
import pytest

from lib.youtube import (
    SubCache,
    filter_item_sources,
    lookup_channel_id,
    lookup_sub_count,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.asyncio
async def test_lookup_sub_count_happy_path():
    def handler(request):
        assert "channels" in request.url.path
        return httpx.Response(200, json=json.loads(
            (FIXTURES / "yt-response-channel-stats.json").read_text()
        ))

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count == 123456


@pytest.mark.asyncio
async def test_lookup_sub_count_hidden_returns_none():
    def handler(request):
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"viewCount": "1"}}]
        })

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count is None


@pytest.mark.asyncio
async def test_lookup_sub_count_404_returns_none():
    def handler(request):
        return httpx.Response(404, text="not found")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count is None


@pytest.mark.asyncio
async def test_lookup_channel_id_from_video():
    def handler(request):
        assert "videos" in request.url.path
        return httpx.Response(200, json=json.loads(
            (FIXTURES / "yt-response-video-snippet.json").read_text()
        ))

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        cid = await lookup_channel_id(client, "video", "abc123", api_key="k")
    assert cid == "UCfoo"


@pytest.mark.asyncio
async def test_filter_item_sources_removes_low_sub_yt():
    """Item has 2 sources: a Reuters URL and a sub-500K YouTube URL. YT removed."""
    def handler(request):
        # Any call resolves to the low-sub channel
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "12000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": [
            "https://reuters.com/article/1",
            "https://youtu.be/abc123",
        ],
        "headline": "H",
        "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is not None
    assert new_item["sources"] == ["https://reuters.com/article/1"]
    assert any("youtu.be/abc123" in line for line in logs)


@pytest.mark.asyncio
async def test_filter_item_sources_drops_item_when_all_sources_fail():
    def handler(request):
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "12000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": ["https://youtu.be/abc123", "https://youtu.be/def456"],
        "headline": "H",
        "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is None
    assert any("dropped" in line for line in logs)


@pytest.mark.asyncio
async def test_filter_item_sources_keeps_high_sub_yt():
    def handler(request):
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "2500000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": ["https://youtu.be/abc123"],
        "headline": "H", "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is not None
    assert new_item["sources"] == ["https://youtu.be/abc123"]
    assert logs == []  # no removals
```

- [ ] **Step 3: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_youtube.py -v
```

Expected: ImportError on `SubCache`, `filter_item_sources`, etc.

- [ ] **Step 4: Add to `lib/youtube.py`**

Add imports at top:

```python
from dataclasses import dataclass, field
from typing import Any

import httpx
```

Add the threshold constant, cache, and functions:

```python
_YT_API = "https://www.googleapis.com/youtube/v3"
SUB_COUNT_THRESHOLD = 500_000


@dataclass
class SubCache:
    """Per-run memoization of channel lookups and sub counts."""
    channel_by_url: dict[str, Optional[str]] = field(default_factory=dict)
    subs_by_channel: dict[str, Optional[int]] = field(default_factory=dict)


async def lookup_channel_id(
    client: httpx.AsyncClient,
    kind: str,
    value: str,
    api_key: str,
) -> Optional[str]:
    """Resolve (kind, value) to a channel ID (UCxxxx), or None."""
    if kind == "channel":
        return value
    if kind == "video":
        r = await client.get(
            f"{_YT_API}/videos",
            params={"part": "snippet", "id": value, "key": api_key},
            timeout=15.0,
        )
        if r.status_code != 200:
            return None
        items = r.json().get("items") or []
        if not items:
            return None
        return items[0].get("snippet", {}).get("channelId")
    if kind == "handle":
        r = await client.get(
            f"{_YT_API}/channels",
            params={"part": "id", "forHandle": value, "key": api_key},
            timeout=15.0,
        )
        if r.status_code != 200:
            return None
        items = r.json().get("items") or []
        if not items:
            return None
        return items[0].get("id")
    return None


async def lookup_sub_count(
    client: httpx.AsyncClient,
    channel_id: str,
    api_key: str,
) -> Optional[int]:
    """Return subscriberCount for a channel, or None if hidden/unavailable."""
    r = await client.get(
        f"{_YT_API}/channels",
        params={"part": "statistics", "id": channel_id, "key": api_key},
        timeout=15.0,
    )
    if r.status_code != 200:
        return None
    items = r.json().get("items") or []
    if not items:
        return None
    stats = items[0].get("statistics", {})
    raw = stats.get("subscriberCount")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


async def _evaluate_url(
    client: httpx.AsyncClient,
    url: str,
    api_key: str,
    cache: SubCache,
) -> tuple[bool, str]:
    """Return (keep, reason). keep=True means keep the URL in sources."""
    if not is_youtube_url(url):
        return True, "not-yt"

    if url in cache.channel_by_url:
        channel_id = cache.channel_by_url[url]
    else:
        extracted = extract_from_url(url)
        if extracted is None:
            cache.channel_by_url[url] = None
            return True, "yt-unknown-shape-kept"
        kind, value = extracted
        try:
            channel_id = await lookup_channel_id(client, kind, value, api_key)
        except (httpx.TransportError, httpx.TimeoutException):
            cache.channel_by_url[url] = None
            return True, "yt-lookup-error-kept"
        cache.channel_by_url[url] = channel_id

    if channel_id is None:
        return False, "yt-channel-not-resolved"

    if channel_id in cache.subs_by_channel:
        subs = cache.subs_by_channel[channel_id]
    else:
        try:
            subs = await lookup_sub_count(client, channel_id, api_key)
        except (httpx.TransportError, httpx.TimeoutException):
            cache.subs_by_channel[channel_id] = None
            return True, "yt-subs-error-kept"
        cache.subs_by_channel[channel_id] = subs

    if subs is None:
        return True, "yt-subs-hidden-kept"
    if subs < SUB_COUNT_THRESHOLD:
        return False, f"yt-low-subs-{subs}"
    return True, f"yt-ok-{subs}"


async def filter_item_sources(
    client: httpx.AsyncClient,
    item: dict[str, Any],
    api_key: str,
    cache: SubCache,
) -> tuple[Optional[dict[str, Any]], list[str]]:
    """Return (new_item, log_lines). new_item is None if item dropped."""
    sources = item.get("sources", []) or []
    kept: list[str] = []
    logs: list[str] = []

    for url in sources:
        keep, reason = await _evaluate_url(client, url, api_key, cache)
        if keep:
            kept.append(url)
        else:
            logs.append(f"source removed: {url} ({reason})")

    if not kept:
        logs.append(f"item dropped: all {len(sources)} sources failed YT filter")
        return None, logs

    new_item = dict(item)
    new_item["sources"] = kept
    return new_item, logs
```

- [ ] **Step 5: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_youtube.py -v
```

Expected: 13 from Task 3 + 7 new = 20 passing.

- [ ] **Step 6: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/youtube.py tests/test_youtube.py tests/fixtures/
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(youtube): add channel resolution, sub-count lookup, per-item source filter"
```

---

## Task 5: Jaccard tokenize + similarity

Pure functions. TDD.

**Files:**
- Create: `lib/jaccard.py`
- Create: `tests/test_jaccard.py`

- [ ] **Step 1: Write failing tests `tests/test_jaccard.py`**

```python
"""Tests for lib/jaccard.py — tokenize, similarity, dedup."""
from lib.jaccard import jaccard, tokenize


def test_tokenize_lowercases_and_splits():
    assert tokenize("BSP Holds Rates") == {"bsp", "holds", "rates"}


def test_tokenize_strips_markdown_bold():
    assert tokenize("**BSP** holds rates at **6.0%**") == {"bsp", "holds", "rates", "6.0"}


def test_tokenize_removes_stopwords():
    # "the" and "at" are stopwords
    assert tokenize("the BSP at 6.0") == {"bsp", "6.0"}


def test_tokenize_drops_length_one():
    assert tokenize("I have a rate cut") == {"rate", "cut", "have"}  # "i", "a" dropped


def test_tokenize_strips_punctuation():
    assert tokenize("BSP, rates: 6.0%!") == {"bsp", "rates", "6.0"}


def test_jaccard_identical_sets():
    a = {"a", "b", "c"}
    assert jaccard(a, a) == 1.0


def test_jaccard_disjoint_sets():
    assert jaccard({"a", "b"}, {"c", "d"}) == 0.0


def test_jaccard_partial_overlap():
    # |intersect| = 1, |union| = 3 → 1/3
    assert abs(jaccard({"a", "b"}, {"a", "c"}) - 1 / 3) < 1e-9


def test_jaccard_empty_returns_zero():
    assert jaccard(set(), set()) == 0.0
    assert jaccard({"a"}, set()) == 0.0
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: ModuleNotFoundError.

- [ ] **Step 3: Create `lib/jaccard.py`**

```python
"""Jaccard similarity + deduplication helpers for briefing items."""
from __future__ import annotations

import re
from typing import Any

_STOPWORDS = frozenset({
    "a", "an", "the", "of", "in", "to", "and", "for", "on", "at", "by",
    "with", "is", "are", "was", "were", "be", "been", "this", "that",
    "these", "those", "it", "its", "as", "from", "has", "have", "had",
    "will", "would", "could", "should", "or", "but",
})

# Words: letters, digits, hyphens, periods (to preserve "6.0", "500bn")
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9.\-]*")


def tokenize(text: str) -> set[str]:
    """Return the token set for Jaccard comparison.

    Lowercase → strip **bold** markers → extract words (alnum/./hyphen) →
    remove stopwords → drop length-1 tokens.
    """
    if not text:
        return set()
    s = text.lower().replace("**", "")
    tokens = _WORD_RE.findall(s)
    return {t for t in tokens if len(t) > 1 and t not in _STOPWORDS}


def jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard similarity: |A ∩ B| / |A ∪ B|. Returns 0 for empty union."""
    if not a and not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def item_tokens(item: dict[str, Any]) -> set[str]:
    """Tokenize the concatenation of headline + summary."""
    text = f"{item.get('headline', '')} {item.get('summary', '')}"
    return tokenize(text)
```

- [ ] **Step 4: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: 9 passing.

- [ ] **Step 5: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/jaccard.py tests/test_jaccard.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(jaccard): add tokenize + similarity + item_tokens helpers"
```

---

## Task 6: Intra-day Jaccard dedup

Per-category dedup: same-category items with Jaccard ≥ 0.2 merge. Newer `published_date` wins; source URLs union.

**Files:**
- Modify: `lib/jaccard.py`
- Modify: `tests/test_jaccard.py`

- [ ] **Step 1: Add failing tests**

Append to `tests/test_jaccard.py`:

```python
from lib.jaccard import dedup_intraday


def test_dedup_intraday_merges_near_duplicates_and_unions_sources():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates at 6.0%", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-13",
         "headline": "BSP rates pause at 6.0%", "summary": "",
         "sources": ["https://b.com/1", "https://c.com/1"]},
    ]
    kept, logs = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 1  # kept the newer (2026-04-14)
    # Sources union: a + b + c
    assert set(kept[0]["sources"]) == {"https://a.com/1", "https://b.com/1", "https://c.com/1"}
    assert any("merged" in line.lower() for line in logs)


def test_dedup_intraday_prefers_newer_pub_date_over_rank():
    """Item with rank 5 but newer pub_date beats item with rank 1."""
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-10",
         "headline": "BSP rate cut imminent", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 5, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP rate cut imminent today", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 5
    assert kept[0]["published_date"] == "2026-04-14"


def test_dedup_intraday_ties_broken_by_rank():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds 6.0%", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0 bps", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 1  # lower rank wins on pub_date tie


def test_dedup_intraday_does_not_merge_across_categories():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Finance", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0 reaction", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 2  # different categories, not merged


def test_dedup_intraday_empty_stays_empty():
    kept, logs = dedup_intraday([], threshold=0.2)
    assert kept == []
    assert logs == []


def test_dedup_intraday_no_matches_preserves_all():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "Iran oil supply shock", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-14",
         "headline": "Philippine peso devaluation", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 2
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: new tests fail (`dedup_intraday` not defined).

- [ ] **Step 3: Implement `dedup_intraday` in `lib/jaccard.py`**

Append:

```python
def _pick_winner(a: dict[str, Any], b: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (kept, discarded). Newer published_date wins; tiebreak by lower rank."""
    pa = a.get("published_date", "")
    pb = b.get("published_date", "")
    if pa > pb:
        return a, b
    if pa < pb:
        return b, a
    # Tie — lower rank wins
    ra = a.get("rank", 9999)
    rb = b.get("rank", 9999)
    return (a, b) if ra <= rb else (b, a)


def _union_sources(kept: dict[str, Any], discarded: dict[str, Any]) -> None:
    """Merge discarded's sources into kept's, dedup by URL, preserving order."""
    seen = set(kept.get("sources") or [])
    merged = list(kept.get("sources") or [])
    for url in discarded.get("sources") or []:
        if url not in seen:
            merged.append(url)
            seen.add(url)
    kept["sources"] = merged


def dedup_intraday(
    items: list[dict[str, Any]],
    threshold: float = 0.2,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Merge near-duplicates within each category group.

    Returns (kept_items, log_lines). The kept list preserves the original
    rank order of the survivors (it does not renumber).
    """
    if not items:
        return [], []

    # Group by category (missing category → its own bucket).
    buckets: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for it in items:
        cat = it.get("category", "") or "(uncategorized)"
        if cat not in buckets:
            order.append(cat)
            buckets[cat] = []
        buckets[cat].append(it)

    logs: list[str] = []
    survivors_by_id: dict[int, dict[str, Any]] = {}

    for cat in order:
        group = sorted(buckets[cat], key=lambda x: x.get("rank", 9999))
        kept: list[dict[str, Any]] = []
        for candidate in group:
            cand_tok = item_tokens(candidate)
            merged_into: dict[str, Any] | None = None
            for k in kept:
                if jaccard(cand_tok, item_tokens(k)) >= threshold:
                    winner, loser = _pick_winner(k, candidate)
                    _union_sources(winner, loser)
                    if winner is k:
                        merged_into = k
                    else:
                        # Candidate wins — replace k in kept with candidate (but keep
                        # unioned sources which are now on candidate).
                        idx = kept.index(k)
                        kept[idx] = candidate
                        merged_into = candidate
                    logs.append(
                        f"merged item rank={loser.get('rank')} "
                        f"'{loser.get('headline', '')[:60]}' "
                        f"({loser.get('published_date', '?')}) "
                        f"into rank={winner.get('rank')} "
                        f"'{winner.get('headline', '')[:60]}' "
                        f"({winner.get('published_date', '?')}) "
                        f"jaccard={jaccard(cand_tok, item_tokens(winner if winner is not candidate else loser)):.2f}"
                    )
                    break
            if merged_into is None:
                kept.append(candidate)
        for it in kept:
            survivors_by_id[id(it)] = it

    # Return survivors in their original rank order.
    result = [it for it in items if id(it) in survivors_by_id]
    # Also include any items that were swapped-in (candidate won over original kept).
    for k in survivors_by_id.values():
        if k not in result:
            result.append(k)
    result.sort(key=lambda x: x.get("rank", 9999))
    return result, logs
```

- [ ] **Step 4: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: 9 from Task 5 + 6 new = 15 passing.

- [ ] **Step 5: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/jaccard.py tests/test_jaccard.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(jaccard): add intra-day dedup (merge by category, newer wins, sources union)"
```

---

## Task 7: Cross-day Jaccard dedup + historical loader

Walk the last 6 days' `staged/` files, drop today's items already seen unless today's `published_date` is newer (update case).

**Files:**
- Modify: `lib/jaccard.py`
- Modify: `tests/test_jaccard.py`

- [ ] **Step 1: Add failing tests**

Append to `tests/test_jaccard.py`:

```python
from datetime import date
from pathlib import Path

from lib.jaccard import dedup_crossday, load_historical_items


def test_load_historical_items_walks_6_days(tmp_path):
    # Set up briefings/2026-04/{2026-04-10..2026-04-15}/staged/p1.json
    for d in ("2026-04-10", "2026-04-11", "2026-04-13"):  # 12, 14 missing
        day = tmp_path / "2026-04" / d / "staged"
        day.mkdir(parents=True)
        (day / "p1.json").write_text(
            '{"digest_section":"X","news_items":[' 
            f'{{"rank":1,"published_date":"{d}","headline":"H {d}",'
            '"category":"Macro","summary":"","sources":["https://a.com"]}]}'
        )

    today = date(2026, 4, 15)
    items = load_historical_items(tmp_path, today, section="p1", days_back=6)
    # Should pick up 3 items (10, 11, 13) — missing days silently skipped
    headlines = sorted(it["headline"] for it in items)
    assert headlines == ["H 2026-04-10", "H 2026-04-11", "H 2026-04-13"]


def test_load_historical_items_respects_window(tmp_path):
    # Write a file at a date outside the window (7+ days ago)
    for d in ("2026-04-08", "2026-04-09", "2026-04-13"):
        day = tmp_path / "2026-04" / d / "staged"
        day.mkdir(parents=True)
        (day / "p1.json").write_text(
            '{"digest_section":"X","news_items":[' 
            f'{{"rank":1,"published_date":"{d}","headline":"H {d}",'
            '"category":"Macro","summary":"","sources":["https://a.com"]}]}'
        )

    today = date(2026, 4, 15)
    items = load_historical_items(tmp_path, today, section="p1", days_back=6)
    # 2026-04-09 is 6 days ago (included); 2026-04-08 is 7 days ago (excluded)
    headlines = sorted(it["headline"] for it in items)
    assert headlines == ["H 2026-04-09", "H 2026-04-13"]


def test_dedup_crossday_drops_seen_same_pub_date():
    today_items = [{
        "rank": 1, "category": "Macro", "published_date": "2026-04-13",
        "headline": "BSP holds rates 6.0", "summary": "",
        "sources": ["https://new.com/1"],
    }]
    historical = [{
        "rank": 2, "category": "Macro", "published_date": "2026-04-13",
        "headline": "BSP holds rates 6.0 bps", "summary": "",
        "sources": ["https://old.com/1"],
    }]
    kept, logs = dedup_crossday(today_items, historical, threshold=0.2)
    assert kept == []
    assert any("dropped" in line for line in logs)


def test_dedup_crossday_keeps_update_with_newer_pub_date():
    today_items = [{
        "rank": 1, "category": "Macro", "published_date": "2026-04-16",
        "headline": "BSP signals cut next month", "summary": "",
        "sources": ["https://new.com/1"],
    }]
    historical = [{
        "rank": 2, "category": "Macro", "published_date": "2026-04-14",
        "headline": "BSP rate decision today", "summary": "",
        "sources": ["https://old.com/1"],
    }]
    kept, logs = dedup_crossday(today_items, historical, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 1
    # Source stays the same — no cross-day source merging
    assert kept[0]["sources"] == ["https://new.com/1"]
    assert any("update" in line.lower() for line in logs)


def test_dedup_crossday_no_match_keeps_all():
    today_items = [{
        "rank": 1, "category": "Macro", "published_date": "2026-04-16",
        "headline": "Iran oil shock", "summary": "",
        "sources": ["https://a.com/1"],
    }]
    historical = [{
        "rank": 2, "category": "Macro", "published_date": "2026-04-14",
        "headline": "Philippine peso devaluation", "summary": "",
        "sources": ["https://b.com/1"],
    }]
    kept, logs = dedup_crossday(today_items, historical, threshold=0.2)
    assert len(kept) == 1
    assert logs == []
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: new tests fail.

- [ ] **Step 3: Implement in `lib/jaccard.py`**

Add imports at top of the file (merge with existing imports):

```python
import json
from datetime import date, timedelta
from pathlib import Path
```

Append:

```python
def load_historical_items(
    briefings_root: Path,
    today: date,
    section: str,
    days_back: int = 6,
) -> list[dict[str, Any]]:
    """Load items from <briefings>/YYYY-MM/YYYY-MM-DD/staged/<section>.json for
    the `days_back` days preceding `today`. Missing days silently skipped.
    Returns a flat list of items from all found files.
    """
    collected: list[dict[str, Any]] = []
    for delta in range(1, days_back + 1):
        d = today - timedelta(days=delta)
        path = briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat() / "staged" / f"{section}.json"
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text())
        except Exception:
            continue
        collected.extend(data.get("news_items") or [])
    return collected


def dedup_crossday(
    today_items: list[dict[str, Any]],
    historical_items: list[dict[str, Any]],
    threshold: float = 0.2,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Drop today's items already present in historical runs.

    Match rule: Jaccard ≥ threshold on headline+summary tokens.
    If today's published_date > historical's → keep as update.
    Else → drop.
    """
    logs: list[str] = []
    survivors: list[dict[str, Any]] = []

    for it in today_items:
        it_tok = item_tokens(it)
        it_date = it.get("published_date", "")
        dropped = False
        for hist in historical_items:
            sim = jaccard(it_tok, item_tokens(hist))
            if sim >= threshold:
                h_date = hist.get("published_date", "")
                if it_date > h_date:
                    logs.append(
                        f"cross-day kept as update: rank={it.get('rank')} "
                        f"'{it.get('headline', '')[:60]}' ({it_date}) "
                        f"matches historical '{hist.get('headline', '')[:60]}' ({h_date}) "
                        f"jaccard={sim:.2f}"
                    )
                    # Continue scanning — even if another historical item matches,
                    # it doesn't overrule the "newer wins" verdict for this one.
                    break
                else:
                    logs.append(
                        f"cross-day dropped: rank={it.get('rank')} "
                        f"'{it.get('headline', '')[:60]}' ({it_date}) "
                        f"matches historical '{hist.get('headline', '')[:60]}' ({h_date}) "
                        f"jaccard={sim:.2f}"
                    )
                    dropped = True
                    break
        if not dropped:
            survivors.append(it)

    return survivors, logs
```

- [ ] **Step 4: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_jaccard.py -v
```

Expected: 15 prior + 5 new = 20 passing.

- [ ] **Step 5: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/jaccard.py tests/test_jaccard.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(jaccard): add cross-day dedup with 6-day window and update-awareness"
```

---

## Task 8: `filter-briefings.py` orchestrator

Reads `raw/`, runs YT + intra-day + cross-day (p1-p3; p4 passthrough), writes `filtered/` + appends to `run.log`. Async YT calls; rest is sync.

**Files:**
- Create: `filter-briefings.py`
- Create: `tests/test_filter_briefings.py`

- [ ] **Step 1: Write failing test**

```python
"""Tests for filter-briefings.py orchestrator (mocked YT)."""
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
        "filter_briefings", ROOT / "filter-briefings.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["filter_briefings"] = mod
    spec.loader.exec_module(mod)
    return mod


def _write_raw(tmp_path, section, payload):
    day = tmp_path / "2026-04" / "2026-04-15"
    raw = day / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (raw / f"{section}.json").write_text(json.dumps(payload))
    return day


def _news_payload(items):
    return {"digest_section": "X", "news_items": items}


def _events_payload(events):
    return {"digest_section": "X", "events_and_opportunities": events}


def test_filter_p4_is_passthrough(tmp_path):
    fb = _load()
    events = [
        {"rank": i, "name": f"E{i}", "type": "Expo/Event",
         "announcement_date": "2026-01-01", "event_date": "2026-08-10",
         "location": "Manila", "summary": "A. B.", "link": f"https://e.com/{i}"}
        for i in range(1, 11)
    ]
    day = _write_raw(tmp_path, "p4", _events_payload(events))
    # Also create valid p1-p3 to satisfy orchestrator
    for s in ("p1", "p2", "p3"):
        _write_raw(tmp_path, s, _news_payload([]))

    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"items": []}))
    rc = asyncio.run(fb.run(
        briefings_root=tmp_path, today=date(2026, 4, 15),
        yt_api_key="k", transport=transport,
    ))
    assert rc == 0

    filtered = day / "filtered" / "p4.json"
    assert filtered.exists()
    data = json.loads(filtered.read_text())
    assert len(data["events_and_opportunities"]) == 10  # unchanged


def test_filter_applies_intraday_dedup_to_news(tmp_path):
    fb = _load()
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0", "summary": "statement A.",
         "sources": ["https://reuters.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-13",
         "headline": "BSP rates pause 6.0 bps", "summary": "statement B.",
         "sources": ["https://bloomberg.com/1"]},
    ]
    _write_raw(tmp_path, "p1", _news_payload(items))
    for s in ("p2", "p3"):
        _write_raw(tmp_path, s, _news_payload([]))
    _write_raw(tmp_path, "p4", _events_payload([]))

    # No YT URLs, so the transport won't be hit (but provide a no-op)
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"items": []}))
    day = tmp_path / "2026-04" / "2026-04-15"
    asyncio.run(fb.run(
        briefings_root=tmp_path, today=date(2026, 4, 15),
        yt_api_key="k", transport=transport,
    ))

    filtered = json.loads((day / "filtered" / "p1.json").read_text())
    assert len(filtered["news_items"]) == 1
    assert set(filtered["news_items"][0]["sources"]) == {
        "https://reuters.com/1", "https://bloomberg.com/1",
    }
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_filter_briefings.py -v
```

Expected: FileNotFoundError on `filter-briefings.py`.

- [ ] **Step 3: Create `filter-briefings.py`**

```python
#!/usr/bin/env python3
"""Filter raw briefing JSON: YouTube sub filter + intra-day + cross-day Jaccard dedup.

Reads briefings/YYYY-MM/YYYY-MM-DD/raw/p{1..4}.json, writes filtered/.
p4 is a passthrough (no YT/Jaccard — events aren't deduped).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

# Add repo root to sys.path so `lib` imports work when invoked directly.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.jaccard import dedup_crossday, dedup_intraday, load_historical_items
from lib.youtube import SubCache, filter_item_sources


BRIEFINGS = ROOT / "briefings"
NEWS_SECTIONS = ("p1", "p2", "p3")
ALL_SECTIONS = ("p1", "p2", "p3", "p4")


def today_ph() -> date:
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def day_dir(briefings_root: Path, d: date) -> Path:
    return briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat()


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


def _log(log_path: Path, line: str) -> None:
    """Append a timestamped [filter] line to run.log AND print to stderr."""
    ts = datetime.now(ZoneInfo("Asia/Manila")).isoformat(timespec="seconds")
    full = f"{ts}  [filter] {line}\n"
    with log_path.open("a") as f:
        f.write(full)
    sys.stderr.write(f"[filter] {line}\n")


async def _filter_news_section(
    client: httpx.AsyncClient,
    section: str,
    raw_items: list[dict[str, Any]],
    historical_items: list[dict[str, Any]],
    yt_api_key: str,
    cache: SubCache,
    log_path: Path,
) -> list[dict[str, Any]]:
    original_count = len(raw_items)

    # YouTube filter
    yt_survivors: list[dict[str, Any]] = []
    yt_removed = 0
    yt_dropped = 0
    for item in raw_items:
        new_item, logs = await filter_item_sources(client, item, yt_api_key, cache)
        for line in logs:
            if line.startswith("source removed"):
                yt_removed += 1
            elif line.startswith("item dropped"):
                yt_dropped += 1
        if new_item is not None:
            yt_survivors.append(new_item)

    # Intra-day dedup
    intraday_kept, intraday_logs = dedup_intraday(yt_survivors, threshold=0.2)
    for line in intraday_logs:
        _log(log_path, f"{section} intra-day {line}")

    # Cross-day dedup
    crossday_kept, crossday_logs = dedup_crossday(
        intraday_kept, historical_items, threshold=0.2
    )
    for line in crossday_logs:
        _log(log_path, f"{section} {line}")

    _log(
        log_path,
        f"{section}: {original_count} → {len(crossday_kept)} items "
        f"(yt: {yt_removed} removed, {yt_dropped} dropped; "
        f"intra-day: {len(intraday_logs)} merged; "
        f"cross-day: {len(intraday_kept) - len(crossday_kept)} dropped)",
    )
    return crossday_kept


async def run(
    briefings_root: Path,
    today: date,
    yt_api_key: str,
    transport: httpx.BaseTransport | None = None,
) -> int:
    day = day_dir(briefings_root, today)
    raw_dir = day / "raw"
    filtered_dir = day / "filtered"
    log_path = day / "run.log"

    if not raw_dir.exists():
        print(f"ERROR: {raw_dir} does not exist. Run fetch-briefings.py first.",
              file=sys.stderr)
        return 2

    filtered_dir.mkdir(parents=True, exist_ok=True)
    cache = SubCache()

    async with httpx.AsyncClient(transport=transport) as client:
        for section in NEWS_SECTIONS:
            raw_path = raw_dir / f"{section}.json"
            if not raw_path.exists():
                print(f"ERROR: {raw_path} missing", file=sys.stderr)
                return 2
            data = json.loads(raw_path.read_text())
            raw_items = data.get("news_items") or []
            historical = load_historical_items(
                briefings_root, today, section, days_back=6
            )
            kept = await _filter_news_section(
                client=client,
                section=section,
                raw_items=raw_items,
                historical_items=historical,
                yt_api_key=yt_api_key,
                cache=cache,
                log_path=log_path,
            )
            out = {"digest_section": data.get("digest_section", ""), "news_items": kept}
            _atomic_write_json(filtered_dir / f"{section}.json", out)

    # p4 passthrough
    p4_path = raw_dir / "p4.json"
    if p4_path.exists():
        p4_data = json.loads(p4_path.read_text())
        _atomic_write_json(filtered_dir / "p4.json", p4_data)
        _log(log_path, f"p4: {len(p4_data.get('events_and_opportunities') or [])} items (passthrough)")

    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Filter daily briefing JSON")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD (defaults to today in Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=BRIEFINGS,
                   help="Briefings root (default: ./briefings).")
    args = p.parse_args(argv if argv is not None else sys.argv[1:])

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    yt_api_key = os.environ.get("YT_API_KEY")
    if not yt_api_key:
        print("ERROR: YT_API_KEY not set in .env.", file=sys.stderr)
        return 1

    today = date.fromisoformat(args.date) if args.date else today_ph()
    return asyncio.run(run(
        briefings_root=args.briefings_dir,
        today=today,
        yt_api_key=yt_api_key,
    ))


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_filter_briefings.py -v
```

Expected: 2 passing.

- [ ] **Step 5: Make executable + full suite check**

```bash
chmod +x filter-briefings.py
source venv/bin/activate && pytest -v
```

Expected: all tests green (original 27 + 13 youtube + 15 jaccard + 2 filter + deltas = ~57).

- [ ] **Step 6: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add filter-briefings.py tests/test_filter_briefings.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat: add filter-briefings.py orchestrator (yt + intra-day + cross-day)"
```

---

## Task 9: Gemini rewrite library

Async rewrite of a single summary + parallel-batch with live progress counter.

**Files:**
- Create: `lib/gemini.py`
- Create: `tests/test_gemini.py`

- [ ] **Step 1: Write failing tests**

```python
"""Tests for lib/gemini.py — rewrite a summary, batch with progress."""
import asyncio

import pytest

from lib.gemini import RewriteResult, rewrite_all_summaries


class FakeClient:
    """Stand-in for google-genai client. Its rewrite_one coroutine we control."""
    def __init__(self, script):
        self.script = script
        self.calls = 0

    async def rewrite_one(self, summary: str) -> str | None:
        idx = self.calls
        self.calls += 1
        result = self.script[idx]
        if isinstance(result, Exception):
            raise result
        return result


@pytest.mark.asyncio
async def test_rewrite_all_happy_path():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original 1."}],
        "p2": [{"rank": 1, "summary": "Original 2."}, {"rank": 2, "summary": "Original 3."}],
    }
    fake = FakeClient(["Rewritten 1.", "Rewritten 2.", "Rewritten 3."])
    updated, result = await rewrite_all_summaries(items_by_section, fake.rewrite_one)
    assert result.ok == 3
    assert result.failed == 0
    assert updated["p1"][0]["summary"] == "Rewritten 1."
    assert updated["p2"][1]["summary"] == "Rewritten 3."


@pytest.mark.asyncio
async def test_rewrite_all_keeps_original_on_failure():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original A."}, {"rank": 2, "summary": "Original B."}],
    }
    fake = FakeClient(["Rewritten A.", RuntimeError("boom")])
    updated, result = await rewrite_all_summaries(items_by_section, fake.rewrite_one)
    assert result.ok == 1
    assert result.failed == 1
    assert updated["p1"][0]["summary"] == "Rewritten A."
    assert updated["p1"][1]["summary"] == "Original B."  # preserved


@pytest.mark.asyncio
async def test_rewrite_all_empty_result_treated_as_failure():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original."}],
    }
    fake = FakeClient([""])  # empty string → failure
    updated, result = await rewrite_all_summaries(items_by_section, fake.rewrite_one)
    assert result.failed == 1
    assert updated["p1"][0]["summary"] == "Original."


@pytest.mark.asyncio
async def test_rewrite_all_empty_sections_ok():
    updated, result = await rewrite_all_summaries({}, lambda s: None)
    assert updated == {}
    assert result.ok == 0
    assert result.failed == 0
```

- [ ] **Step 2: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_gemini.py -v
```

Expected: ModuleNotFoundError.

- [ ] **Step 3: Create `lib/gemini.py`**

```python
"""Gemini rewrite: rewrite a briefing summary in parallel with live progress."""
from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

GEMINI_MODEL = "gemini-3-flash-preview"

REWRITE_SYSTEM_PROMPT = """You rewrite 2-sentence executive news summaries for a holding-company
CEO. Keep both sentences. Preserve every fact, number, and entity — do
not drop meaning or insight. Make it tighter and punchier: no filler
words, no hedging, active voice. Emphasize with **markdown bold** the
2–4 most significant items: key numbers/stats, decisive verbs or events,
and critical entities (company names, rates, dates). Do not bold more
than 4 phrases. Do not add new information. Return only the rewritten
summary — no preamble, no quotes, no commentary."""


@dataclass
class RewriteResult:
    ok: int = 0
    failed: int = 0
    warnings: list[str] = None  # type: ignore

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


RewriteFunc = Callable[[str], Awaitable["str | None"]]


async def rewrite_all_summaries(
    items_by_section: dict[str, list[dict[str, Any]]],
    rewrite_one: RewriteFunc,
    show_progress: bool = False,
) -> tuple[dict[str, list[dict[str, Any]]], RewriteResult]:
    """Rewrite `summary` on every item across sections in parallel.

    `rewrite_one` is an async function taking the original summary and returning
    the rewritten one (or None/empty on failure). On failure, the original
    summary is preserved.

    Returns (updated_items_by_section, RewriteResult).
    """
    flat: list[tuple[str, int]] = []  # (section, item_index)
    for section, items in items_by_section.items():
        for idx, _ in enumerate(items):
            flat.append((section, idx))

    total = len(flat)
    if total == 0:
        return items_by_section, RewriteResult()

    # Build the coroutines.
    async def one(section: str, idx: int) -> tuple[str, int, str | None, str | None]:
        orig = items_by_section[section][idx].get("summary", "")
        try:
            new = await rewrite_one(orig)
            if not new or not new.strip():
                return section, idx, None, "empty-response"
            return section, idx, new, None
        except Exception as e:
            return section, idx, None, f"{type(e).__name__}: {e}"

    tasks = [asyncio.create_task(one(s, i)) for s, i in flat]

    result = RewriteResult()
    updated = {s: [dict(it) for it in items] for s, items in items_by_section.items()}

    done_count = 0
    for coro in asyncio.as_completed(tasks):
        section, idx, new_summary, err = await coro
        done_count += 1
        if new_summary is not None:
            updated[section][idx]["summary"] = new_summary
            result.ok += 1
        else:
            result.failed += 1
            result.warnings.append(f"{section}[{idx}]: {err}")
        if show_progress:
            sys.stderr.write(f"\r[rewrite] rewriting summaries: {done_count}/{total}")
            sys.stderr.flush()

    if show_progress:
        sys.stderr.write("\n")
        sys.stderr.flush()

    return updated, result


def make_gemini_rewriter(api_key: str) -> RewriteFunc:
    """Construct the async rewrite-one function backed by google-genai."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    async def rewrite_one(summary: str) -> str | None:
        # google-genai's async interface is client.aio.models.generate_content(...)
        response = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=summary,
            config=types.GenerateContentConfig(
                system_instruction=REWRITE_SYSTEM_PROMPT,
                temperature=0.3,
                response_mime_type="application/json",
                response_schema={
                    "type": "OBJECT",
                    "required": ["rewritten_summary"],
                    "properties": {
                        "rewritten_summary": {"type": "STRING"},
                    },
                },
            ),
        )
        try:
            data = json.loads(response.text)
        except Exception:
            return None
        val = data.get("rewritten_summary")
        return val if isinstance(val, str) and val.strip() else None

    return rewrite_one
```

- [ ] **Step 4: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_gemini.py -v
```

Expected: 4 passing.

- [ ] **Step 5: Install google-genai + test import**

```bash
source venv/bin/activate && pip install 'google-genai>=1.0' 2>&1 | tail -3
source venv/bin/activate && python3 -c "from lib.gemini import make_gemini_rewriter; print('import ok')"
```

Expected: "import ok" (import-time). Also add the package to requirements.txt:

Edit `requirements.txt` so it reads:

```
pytest>=8.0.0
pytest-asyncio>=0.23
httpx>=0.27
python-dotenv>=1.0
jsonschema>=4.0
google-genai>=1.0
```

- [ ] **Step 6: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add lib/gemini.py tests/test_gemini.py requirements.txt
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(gemini): add parallel rewrite with live progress and per-item failure isolation"
```

---

## Task 10: Modify `parse-briefing.py` to read `filtered/` and integrate Gemini rewrite

Add `--no-rewrite` flag. Change input path. Call `rewrite_all_summaries` on p1/p2/p3.

**Files:**
- Modify: `parse-briefing.py`
- Modify: `tests/test_parse_briefing.py`

- [ ] **Step 1: Inspect current `parse-briefing.py` main()**

Current main reads from `day / "raw"`. We need to change to `day / "filtered"` and add the Gemini step.

- [ ] **Step 2: Add failing test**

Append to `tests/test_parse_briefing.py`:

```python
def test_cli_reads_filtered_and_respects_no_rewrite(tmp_path):
    """New CLI reads from filtered/ not raw/; --no-rewrite skips Gemini."""
    import subprocess
    briefings = tmp_path / "briefings"
    filtered = briefings / "2026-04" / "2026-04-14" / "filtered"
    filtered.mkdir(parents=True)

    # Use existing fixtures, but place them in filtered/ not raw/
    for name in ("p1", "p2", "p3", "p4"):
        (filtered / f"{name}.json").write_text(
            (FIXTURES / f"{name}-test.json").read_text()
        )

    result = subprocess.run(
        ["python3", str(ROOT / "parse-briefing.py"),
         "--date", "2026-04-14",
         "--briefings-dir", str(briefings),
         "--no-rewrite"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    staged = briefings / "2026-04" / "2026-04-14" / "staged"
    for name in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / name).exists(), f"missing {name}"
```

The existing test `test_cli_reads_raw_writes_staged_under_date_folder` has stale expectations (it reads from raw). Delete that test or update it to use `filtered/` — update is less disruptive.

Find:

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

Replace with:

```python
def test_cli_reads_filtered_writes_staged_under_date_folder(tmp_path, monkeypatch):
    import subprocess

    briefings = tmp_path / "briefings"
    filtered = briefings / "2026-04" / "2026-04-14" / "filtered"
    filtered.mkdir(parents=True)
    # Copy fixtures into filtered/ (not raw/ — parse now reads from filtered)
    for name in ("p1", "p2", "p3", "p4"):
        (filtered / f"{name}.json").write_text(
            (FIXTURES / f"{name}-test.json").read_text()
        )

    result = subprocess.run(
        [
            "python3", str(ROOT / "parse-briefing.py"),
            "--date", "2026-04-14",
            "--briefings-dir", str(briefings),
            "--no-rewrite",
        ],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr

    staged = briefings / "2026-04" / "2026-04-14" / "staged"
    for name in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / name).exists(), f"missing {name}"
```

- [ ] **Step 3: Run — should fail**

```bash
source venv/bin/activate && pytest tests/test_parse_briefing.py -v
```

Expected: 1 or 2 failures (old test path / new flag unrecognized).

- [ ] **Step 4: Modify `parse-briefing.py` `main()`**

Find the current `main()`:

```python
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

Replace with:

```python
def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description="Stage filtered briefing JSON for Typst (incl. Gemini rewrite)")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD date folder to process. Defaults to today (Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=ROOT / "briefings",
                   help="Briefings root (default: ./briefings).")
    p.add_argument("--no-rewrite", action="store_true",
                   help="Skip Gemini rewrite; use original summaries as-is.")
    args = p.parse_args()

    if args.date:
        brief_date = args.date
    else:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        brief_date = datetime.now(ZoneInfo("Asia/Manila")).date().isoformat()

    day = _day_dir(args.briefings_dir, brief_date)
    filtered = day / "filtered"
    staged = day / "staged"

    inputs = {n: filtered / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    for n, path in inputs.items():
        if not path.exists():
            print(f"ERROR: missing {path}", file=sys.stderr)
            return 2

    # Apply Gemini rewrite on p1/p2/p3 unless --no-rewrite.
    if not args.no_rewrite:
        try:
            _apply_gemini_rewrite(inputs, day)
        except Exception as e:
            print(f"[parse-briefing] WARN: Gemini rewrite wholly failed: {e}", file=sys.stderr)
            _log_run(day, f"[rewrite] ERROR: {e}  — staged will use original summaries")

    run_pipeline(inputs, staged, brief_date=brief_date)
    print(f"[parse-briefing] staged 4 files + meta → {staged}")
    return 0
```

Add helpers at module scope (above `main`):

```python
def _apply_gemini_rewrite(inputs: dict, day: Path) -> None:
    """Read p1/p2/p3 from `inputs`, rewrite summaries in-place via Gemini,
    and write the rewritten JSON back to the SAME input paths so run_pipeline
    picks them up.
    """
    import asyncio
    import json as _json
    import os as _os
    import sys as _sys
    import time as _time

    # Ensure repo root is on sys.path so `lib` imports work.
    if str(ROOT) not in _sys.path:
        _sys.path.insert(0, str(ROOT))

    from dotenv import load_dotenv
    from lib.gemini import make_gemini_rewriter, rewrite_all_summaries

    load_dotenv(ROOT / ".env")
    api_key = _os.environ.get("GEMINI_API_KEY")
    if not api_key:
        _log_run(day, "[rewrite] skipped: GEMINI_API_KEY not set (use --no-rewrite to silence)")
        print("[parse-briefing] WARN: GEMINI_API_KEY not set; skipping rewrite", file=_sys.stderr)
        return

    items_by_section: dict[str, list[dict]] = {}
    raw_data: dict[str, dict] = {}
    for sec in ("p1", "p2", "p3"):
        data = _json.loads(Path(inputs[sec]).read_text())
        raw_data[sec] = data
        items_by_section[sec] = data.get("news_items") or []

    rewriter = make_gemini_rewriter(api_key)
    start = _time.monotonic()
    updated, result = asyncio.run(rewrite_all_summaries(
        items_by_section, rewriter, show_progress=True
    ))
    elapsed = _time.monotonic() - start

    total = result.ok + result.failed
    status = "ok" if result.failed == 0 else f"{result.ok}/{total} ok ({result.failed} WARN)"
    _log_run(day, f"[rewrite] done: {result.ok}/{total} {status} lat={elapsed:.1f}s")
    for w in result.warnings:
        _log_run(day, f"[rewrite] WARN {w}")

    # Write the rewritten items back to filtered/ (Typst input).
    for sec in ("p1", "p2", "p3"):
        raw_data[sec]["news_items"] = updated[sec]
        Path(inputs[sec]).write_text(_json.dumps(raw_data[sec], indent=2, ensure_ascii=False))


def _log_run(day: Path, line: str) -> None:
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo as _Zi
    ts = _dt.now(_Zi("Asia/Manila")).isoformat(timespec="seconds")
    with (day / "run.log").open("a") as f:
        f.write(f"{ts}  {line}\n")
```

- [ ] **Step 5: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_parse_briefing.py -v
```

Expected: 8 passing (7 old + 1 new; the renamed old test still counts).

- [ ] **Step 6: Full suite**

```bash
source venv/bin/activate && pytest -v
```

Expected: all green.

- [ ] **Step 7: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add parse-briefing.py tests/test_parse_briefing.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(parse): read from filtered/, add Gemini rewrite + --no-rewrite flag"
```

---

## Task 11: `build.sh` — add filter step + `--no-rewrite` flag

**Files:**
- Modify: `build.sh`

- [ ] **Step 1: Replace `build.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Use venv python if available (so httpx/dotenv/jsonschema/google-genai are importable).
if [[ -x "./venv/bin/python3" ]]; then
  PY="./venv/bin/python3"
else
  PY="python3"
fi

NO_FETCH=0
FORCE_FETCH=0
NO_REWRITE=0
DATE_OVERRIDE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-fetch) NO_FETCH=1; shift ;;
    --force-fetch) FORCE_FETCH=1; shift ;;
    --no-rewrite) NO_REWRITE=1; shift ;;
    --date) DATE_OVERRIDE="$2"; shift 2 ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--no-fetch] [--force-fetch] [--no-rewrite] [--date YYYY-MM-DD]

  (default)       Fetch today from Perplexity (if raw/ not complete), filter, rewrite, render.
  --no-fetch      Skip the API call. Re-render today from cached raw/.
  --force-fetch   Overwrite today's raw/ before filter/rewrite/render.
  --no-rewrite    Skip Gemini rewrite; staged/ uses original summaries.
  --date DATE     Re-run a past day from its cached raw/. Implies --no-fetch.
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
  "$PY" fetch-briefings.py "${FETCH_ARGS[@]}"
fi

# Filter step — always runs (idempotent; overwrites filtered/)
"$PY" filter-briefings.py --date "$TODAY"

# Parse + (optional) rewrite — always runs
PARSE_ARGS=(--date "$TODAY")
if [[ "$NO_REWRITE" -eq 1 ]]; then PARSE_ARGS+=(--no-rewrite); fi
"$PY" parse-briefing.py "${PARSE_ARGS[@]}"

# Typst reads `assets/` by convention; symlink to today's staged dir.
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
  rm -f "${DAY_DIR}/briefing-spillover.pdf"
  echo "No spillover today (all items fit)"
fi
```

- [ ] **Step 2: Syntax check + executable**

```bash
bash -n build.sh && chmod +x build.sh && ./build.sh --help
```

Expected: help text including `--no-rewrite`.

- [ ] **Step 3: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add build.sh
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "feat(build): add filter stage and --no-rewrite flag"
```

---

## Task 12: Config glue — `.env.example`, `.gitignore`

**Files:**
- Modify: `.env.example`
- Modify: `.gitignore`

- [ ] **Step 1: Update `.env.example`**

Overwrite with:

```
# Copy this file to `.env` and fill in your keys. `.env` is gitignored.

# Perplexity — https://www.perplexity.ai/settings/api
PPLX_API_KEY=pplx-your-key-here

# YouTube Data API v3 — https://console.cloud.google.com/ → create project → enable YouTube Data API v3 → API key
YT_API_KEY=AIza-your-youtube-data-api-key

# Google AI Studio (Gemini) — https://aistudio.google.com/app/apikey
GEMINI_API_KEY=AIza-your-gemini-key
```

- [ ] **Step 2: Update `.gitignore`**

Add `briefings/**/filtered/` to the per-run artifacts block. Find:

```
# Per-run intermediate artifacts (PDFs are kept in git)
briefings/**/raw/
briefings/**/staged/
briefings/**/run.log
```

Replace with:

```
# Per-run intermediate artifacts (PDFs are kept in git)
briefings/**/raw/
briefings/**/filtered/
briefings/**/staged/
briefings/**/run.log
```

- [ ] **Step 3: Update the live `.env` (not committed; for your own use)**

You'll already have `PPLX_API_KEY` in `.env` from v1. Append lines for the two new keys:

```bash
cat >> .env <<'EOF'
YT_API_KEY=AIzaSyAsZ4c5PDrPd23cCfbiLpjM6QaGCOd-bjM
GEMINI_API_KEY=AIzaSyBu4ROXyno6ag2ALfdPg9PNHty5C5jfZrM
EOF
```

(Note: these are the keys you shared in chat. Verify `.env` looks right with `cat .env`.)

- [ ] **Step 4: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add .env.example .gitignore
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "chore: add YT_API_KEY + GEMINI_API_KEY to .env.example; gitignore filtered/"
```

---

## Task 13: README v2

**Files:**
- Modify: `README.md` (full rewrite)

- [ ] **Step 1: Overwrite `README.md`**

````markdown
# grs-daily — Daily Executive Briefing

Automated morning intelligence briefing for a holding-company CEO. Fetches
four curated digests from Perplexity, filters out low-quality YouTube sources,
de-duplicates across the day and the past week, rewrites each summary with
Gemini for punch and emphasis, and renders a single PDF via Typst.

## Pipeline stages

```
fetch-briefings.py    →  raw/        Perplexity API, 4 parallel calls
filter-briefings.py   →  filtered/   YouTube sub-count filter + intra-day & cross-day Jaccard dedup
parse-briefing.py     →  staged/     Gemini rewrite (p1/p2/p3 summaries) + sanitize + sort
typst compile         →  briefing.pdf
```

Each dated folder under `briefings/YYYY-MM/YYYY-MM-DD/` holds the artifacts of that day's run.

## One-time setup

```bash
# 1. Clone and enter
git clone <repo-url> && cd grs-daily

# 2. Python env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Typst (PDF typesetter) and pdfinfo
#    macOS:   brew install typst poppler
#    Ubuntu:  sudo apt install typst poppler-utils   (or: sudo snap install typst)

# 4. API keys (.env)
cp .env.example .env
# Edit .env and fill in:
#   PPLX_API_KEY     https://www.perplexity.ai/settings/api
#   YT_API_KEY       Google Cloud console → enable YouTube Data API v3 → API key
#   GEMINI_API_KEY   https://aistudio.google.com/app/apikey

# 5. Fonts (one-time download)
./scripts/fetch-fonts.sh
```

## Daily use

```bash
./build.sh
```

Outputs: `briefings/YYYY-MM/YYYY-MM-DD/briefing.pdf` (+ `briefing-spillover.pdf` when items overflow).

### Flags

| Flag | Effect |
| --- | --- |
| `./build.sh` | Default. Fetch (if `raw/` incomplete), filter, rewrite, render. Re-running is safe. |
| `./build.sh --no-fetch` | Skip Perplexity. Re-filter + re-rewrite + re-render today from cached `raw/`. |
| `./build.sh --force-fetch` | Overwrite today's `raw/` with a fresh Perplexity call. |
| `./build.sh --no-rewrite` | Skip Gemini. `staged/` uses original summaries (no inline bolding). |
| `./build.sh --date YYYY-MM-DD` | Re-run a past day from its cached `raw/`. Implies `--no-fetch`. |

## Folder layout

```
briefings/
  2026-04/
    2026-04-15/
      raw/                    # exact Perplexity API responses (gitignored)
        p1.json p2.json p3.json p4.json
      filtered/               # post YT filter + Jaccard dedup (gitignored)
        p1.json p2.json p3.json p4.json
      staged/                 # post Gemini rewrite + sanitize + sort (gitignored)
        p1.json p2.json p3.json p4.json brief-meta.json
      briefing.pdf            # committed
      briefing-spillover.pdf  # committed (when overflow)
      run.log                 # per-stage timing, tokens, cost, warnings (gitignored)
```

## What each stage does

- **fetch**: Hits Perplexity `sonar-pro` 4× in parallel. Structured-output JSON schemas guarantee valid responses. Retries 3× on 429/5xx. Writes exact response bodies to `raw/`.
- **filter** (news sections only; p4 is passthrough):
  - **YouTube filter** — looks up subscriber count for every YT source via YouTube Data API. Drops sources whose channel has < 500K subs. If all of an item's sources fail, drops the item.
  - **Intra-day Jaccard dedup** — within each section's `category` groups, merges pairs with Jaccard ≥ 0.2. Newer `published_date` wins; source URLs are unioned.
  - **Cross-day Jaccard dedup** — compares today's items against the last 6 days of `staged/` files (same section). If today's `published_date` is newer than a match, keeps it as an *update*. Otherwise drops it.
- **parse**: Rewrites `summary` on each p1/p2/p3 item with `gemini-3-flash-preview` — tighter prose, inline `**bold**` on key phrases/numbers/entities. p4 untouched. Applies pre-existing sanitization ("blind spot" → "Risk Watch"), sorts by rank, filters past events (p4), writes `staged/`.
- **typst**: Reads `staged/` via an `assets` symlink, renders the main PDF + optional spillover.

## Editing the prompts

- `prompts/p1.md` — Global Macro, Vietnam, Risk Watch
- `prompts/p2.md` — Philippine Core Ops & Finance
- `prompts/p3.md` — Philippine Real Estate & Tourism
- `prompts/p4.md` — Expos, Events, Export
- `prompts/_system_analyst.md` — shared voice/style for p1–p3
- `prompts/_system_events.md` — voice/style for p4

Mechanical rules ("last 7 days", "valid JSON", "ranked by impact") are enforced by Perplexity API parameters and JSON schemas in `schemas/`, not prompt text. **Bolding is Gemini's job**, not Perplexity's — don't add bolding instructions to these prompts.

## Cost

Typical per-run breakdown:

| Stage | Cost |
| --- | --- |
| Perplexity (4 × sonar-pro, ~30 items/section) | ~$0.25 |
| YouTube Data API (free tier, ~30 units/run) | $0.00 |
| Gemini 3 Flash Preview (~90 rewrites × ~200 tok) | ~$0.05 |
| **Total per day** | **~$0.30** |
| **Monthly** | **~$9** |

See `run.log` in each dated folder for per-run actuals.

## Troubleshooting

- **`ERROR: PPLX_API_KEY not set`** — fill in `.env` from `.env.example`.
- **`ERROR: YT_API_KEY not set`** — same; also enable "YouTube Data API v3" in your Google Cloud project.
- **`ERROR: GEMINI_API_KEY not set`** — run with `--no-rewrite` to skip the step, or add the key.
- **HTTP 429 from Perplexity** — rate-limited. Retries 3× with backoff; wait and rerun if it still fails.
- **Gemini returns malformed response** — each item's failure is isolated; the pipeline produces a PDF with original summaries for any failed rewrites. Check `run.log` for WARN lines.
- **Gemini model ID error** — `gemini-3-flash-preview` is a preview model; if Google changes the ID, update `GEMINI_MODEL` in `lib/gemini.py`.
- **PDF looks wrong / stale** — `./build.sh --force-fetch`.
- **Want to regenerate a past day** — `./build.sh --date 2026-04-10` (needs that day's `raw/` on disk).
- **Iterating on Typst templates** — `./build.sh --no-fetch --no-rewrite` renders with zero API calls.

## Tests

```bash
source venv/bin/activate && pytest -v
```
````

- [ ] **Step 2: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add README.md
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "docs(readme): v2 rewrite — pipeline stages, new flags, cost breakdown, troubleshooting"
```

---

## Task 14: Extend end-to-end smoke test

Mock Perplexity + YouTube + Gemini and exercise the full pipeline.

**Files:**
- Modify: `tests/test_e2e_no_network.py`

- [ ] **Step 1: Replace the test body**

Overwrite the existing `test_fetch_then_parse_produces_staged_files` (and the whole file) with:

```python
"""End-to-end smoke test: full pipeline with Perplexity, YouTube, and Gemini mocked."""
import asyncio
import importlib.util
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_full_pipeline_with_mocks(tmp_path, monkeypatch):
    """fetch → filter → parse(Gemini via monkeypatched rewriter)."""
    fb = _load("fetch_briefings", "fetch-briefings.py")
    filt = _load("filter_briefings", "filter-briefings.py")

    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))

    # --- Mock Perplexity ---
    news_body = json.loads((FIXTURES / "pplx-response-news.json").read_text())
    events_body = json.loads((FIXTURES / "pplx-response-events.json").read_text())

    def pplx_handler(request):
        body = json.loads(request.content)
        is_p4 = "events_and_opportunities" in body["response_format"]["json_schema"]["schema"]["properties"]
        return httpx.Response(200, json=(events_body if is_p4 else news_body))

    pplx_transport = httpx.MockTransport(pplx_handler)

    # --- Mock YouTube: no YT sources in fixtures, but the client is created anyway ---
    def yt_handler(request):
        return httpx.Response(200, json={"items": []})

    yt_transport = httpx.MockTransport(yt_handler)

    today = date(2026, 4, 15)

    # Stage 1: fetch
    rc = asyncio.run(fb.run(
        briefings_root=tmp_path, today=today,
        api_key="pplx-key", force=True, transport=pplx_transport,
    ))
    assert rc == 0

    day = tmp_path / "2026-04" / "2026-04-15"
    for n in ("p1", "p2", "p3", "p4"):
        assert (day / "raw" / f"{n}.json").exists()

    # Stage 2: filter
    rc = asyncio.run(filt.run(
        briefings_root=tmp_path, today=today,
        yt_api_key="yt-key", transport=yt_transport,
    ))
    assert rc == 0
    for n in ("p1", "p2", "p3", "p4"):
        assert (day / "filtered" / f"{n}.json").exists()

    # Stage 3: parse with --no-rewrite (doesn't need a Gemini mock)
    result = subprocess.run(
        [sys.executable, str(ROOT / "parse-briefing.py"),
         "--date", "2026-04-15",
         "--briefings-dir", str(tmp_path),
         "--no-rewrite"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr

    staged = day / "staged"
    for n in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / n).exists()


@pytest.mark.asyncio
async def test_gemini_rewrite_end_to_end_keeps_original_on_failure():
    """rewrite_all_summaries doesn't blow up; failed items keep their summary."""
    from lib.gemini import rewrite_all_summaries

    items = {
        "p1": [
            {"rank": 1, "summary": "Original A."},
            {"rank": 2, "summary": "Original B."},
        ],
    }
    calls = {"n": 0}

    async def fake(summary):
        calls["n"] += 1
        if calls["n"] == 1:
            return "Rewritten A. With **bold**."
        raise RuntimeError("simulated gemini failure")

    updated, result = await rewrite_all_summaries(items, fake)
    assert result.ok == 1
    assert result.failed == 1
    assert "Rewritten A" in updated["p1"][0]["summary"]
    assert updated["p1"][1]["summary"] == "Original B."
```

- [ ] **Step 2: Run — should pass**

```bash
source venv/bin/activate && pytest tests/test_e2e_no_network.py -v
```

Expected: 2 passing.

- [ ] **Step 3: Full suite**

```bash
source venv/bin/activate && pytest -v
```

Expected: all green.

- [ ] **Step 4: Commit**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add tests/test_e2e_no_network.py
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "test: e2e covers fetch + filter + parse(no-rewrite) + isolated Gemini failure"
```

---

## Task 15: Live run + verify

Run the full pipeline against real Perplexity + YouTube + Gemini. Iterate on failures (Gemini model ID is the biggest risk).

- [ ] **Step 1: Sanity-check `.env` has all three keys**

```bash
grep -E '^(PPLX|YT|GEMINI)_API_KEY=' .env
```

Expected: 3 lines, each with a plausible value (none just `...-your-key-here`).

- [ ] **Step 2: Remove today's cached raw/ so we start fresh**

```bash
rm -rf briefings/2026-04/2026-04-15
```

(This wipes the v1 run so v2 can overwrite cleanly.)

- [ ] **Step 3: Run the pipeline**

```bash
./build.sh
```

Watch stderr. Expected sequence:
```
[fetch] p1 ok ...
[fetch] p2 ok ...
[fetch] p3 ok ...
[fetch] p4 ok ...
[filter] p1: 30 → 27 items (...)
[filter] p2: 28 → 24 items (...)
[filter] p3: 32 → 30 items (...)
[filter] p4: 10 items (passthrough)
[rewrite] rewriting summaries: 81/81
[rewrite] done: 81/81 ok (~4s, ~$0.05)
Done: briefings/2026-04/2026-04-15/briefing.pdf (N pages)
```

**If the Gemini call fails on the first run** with "model not found" or similar:
1. Check the real preview model ID at https://ai.google.dev/gemini-api/docs/models
2. Edit `lib/gemini.py` — change `GEMINI_MODEL = "gemini-3-flash-preview"` to the correct ID.
3. Rerun `./build.sh --no-fetch` (skip the fetch; filter + rewrite will re-run).
4. Commit the model-ID fix with `fix(gemini): use correct model id`.

- [ ] **Step 4: Inspect `run.log`**

```bash
cat briefings/2026-04/2026-04-15/run.log
```

Expected: `[fetch]`, `[filter]`, and `[rewrite]` lines with reasonable token / cost numbers. Any WARN lines about individual Gemini failures are noted but non-blocking.

- [ ] **Step 5: Open the PDF**

Look for:
- Lighter page chrome (single-line centered header, no page numbers).
- Summaries render with inline bolding (e.g., **bps**, **2026**, company names).
- No YouTube links from tiny channels in the sources.
- Fewer cross-day repeats than yesterday's PDF.

- [ ] **Step 6: Exercise `--no-rewrite`**

```bash
./build.sh --no-rewrite
```

Expected: filter runs, parse runs without Gemini, PDF regenerates with original summaries (no inline bolding).

- [ ] **Step 7: Commit today's PDF**

```bash
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add briefings/2026-04/2026-04-15/briefing.pdf
[[ -f briefings/2026-04/2026-04-15/briefing-spillover.pdf ]] && \
  git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  add briefings/2026-04/2026-04-15/briefing-spillover.pdf
git -c user.name='CEO Briefing Bot' -c user.email='ceo@oakdrive.local' \
  commit -m "brief: 2026-04-15 v2 rerun with filter + dedup + rewrite"
```

---

## Self-Review Notes

**Spec coverage:**
- Template swap → Task 1. ✅
- YouTube filter → Tasks 3–4 (lib) + Task 8 (orchestrator). ✅
- Intra-day Jaccard → Tasks 5–6 + Task 8. ✅
- Cross-day Jaccard → Task 7 + Task 8. ✅
- Gemini rewrite → Task 9 (lib) + Task 10 (integration in parse-briefing). ✅
- Item-count bump (prompts + schema + max_tokens) → Task 2. ✅
- `--no-rewrite` flag → Tasks 10 (parse) + 11 (build.sh). ✅
- Console progress output → implemented in Task 9 (Gemini) and Task 8 (filter); fetch already has per-section prints. ✅
- Folder layout raw/filtered/staged → Tasks 8 and 10. ✅
- `.env.example` + `.gitignore` + `requirements.txt` → Tasks 9 (requirements) and 12. ✅
- README → Task 13. ✅
- Tests for each new unit → Tasks 3, 4, 5, 6, 7, 8, 9. ✅
- E2E test → Task 14. ✅
- Live run validation → Task 15. ✅

**Placeholder scan:** no TBDs, TODOs, or "fill in later". Every code step includes the code. Every command shows the expected outcome.

**Type consistency:**
- `SubCache`, `filter_item_sources`, `is_youtube_url`, `extract_from_url`, `lookup_channel_id`, `lookup_sub_count` — same names in lib, tests, and orchestrator.
- `tokenize`, `jaccard`, `item_tokens`, `dedup_intraday`, `dedup_crossday`, `load_historical_items` — consistent across test and impl.
- `rewrite_all_summaries`, `make_gemini_rewriter`, `RewriteResult` — consistent.
- `fb.run(briefings_root=, today=, api_key=, force=, transport=)` matches existing v1 signature.
- `filt.run(briefings_root=, today=, yt_api_key=, transport=)` — new but consistent between impl and test.
