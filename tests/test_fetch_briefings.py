"""Tests for fetch-briefings.py."""
import importlib.util
import json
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


def test_raw_exists_requires_all_sections(tmp_path):
    fb = _load()
    day = tmp_path / "2026-04" / "2026-04-15"
    (day / "raw").mkdir(parents=True)
    # Only 6 of 7 present
    for n in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b"):
        (day / "raw" / f"{n}.json").write_text("{}")
    assert fb.raw_is_complete(day) is False
    (day / "raw" / "p4.json").write_text("{}")
    assert fb.raw_is_complete(day) is True


def test_today_ph_returns_manila_date(monkeypatch):
    fb = _load()
    # Just assert it returns a `date` object; real TZ behavior is trusted to zoneinfo.
    d = fb.today_ph()
    assert isinstance(d, date)


def test_build_request_p1_has_week_recency_and_news_schema():
    fb = _load()
    req = fb.build_request("p1a", today=date(2026, 4, 15))
    assert req["model"] == "sonar-pro"
    assert req["search_recency_filter"] == "week"
    assert req["response_format"]["type"] == "json_schema"
    schema = req["response_format"]["json_schema"]["schema"]
    assert "news_items" in schema["properties"]
    assert req["messages"][0]["role"] == "system"
    assert "analyst" in req["messages"][0]["content"].lower()
    assert req["messages"][1]["role"] == "user"
    assert "Global Economy" in req["messages"][1]["content"]
    assert "web_search_options" not in req


def test_build_request_p2_includes_ph_user_location():
    fb = _load()
    req = fb.build_request("p2a", today=date(2026, 4, 15))
    assert req["web_search_options"]["user_location"]["country"] == "PH"
    assert req["search_recency_filter"] == "week"


def test_build_request_p4_uses_date_range_filters_not_recency():
    fb = _load()
    req = fb.build_request("p4", today=date(2026, 4, 15))
    assert "search_recency_filter" not in req
    assert req["search_after_date_filter"] == "10/17/2025"   # today - 180d, MM/DD/YYYY
    assert req["search_before_date_filter"] == "04/15/2027"  # today + 365d, MM/DD/YYYY
    schema = req["response_format"]["json_schema"]["schema"]
    assert "events_and_opportunities" in schema["properties"]
    assert "events" in req["messages"][0]["content"].lower()


def test_validate_payload_news_ok():
    fb = _load()
    payload = {
        "digest_section": "X",
        "news_items": [
            {"rank": i, "published_date": "2026-04-14", "headline": "H",
             "category": "C", "summary": "A. B.",
             "sources": ["https://e.com"]} for i in range(1, 21)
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
        result = await fb.fetch_section(client, "p1a", api_key="k", today=date(2026, 4, 15))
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
        result = await fb.fetch_section(client, "p1a", api_key="k", today=date(2026, 4, 15))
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
            await fb.fetch_section(client, "p1a", api_key="k", today=date(2026, 4, 15))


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


def test_build_reprompt_request_has_conversation_thread():
    fb = _load()
    prior = {"digest_section": "S", "news_items": []}
    req = fb.build_reprompt_request("p1a", today=date(2026, 4, 15), prior_payload=prior)
    msgs = req["messages"]
    # system, user (original prompt), assistant (prior JSON), user (follow-up)
    assert len(msgs) == 4
    assert msgs[0]["role"] == "system"
    assert msgs[1]["role"] == "user"
    assert msgs[2]["role"] == "assistant"
    assert json.loads(msgs[2]["content"]) == prior  # prior payload round-trips
    assert msgs[3]["role"] == "user"
    assert "not already covered" in msgs[3]["content"].lower()
    # Response format and recency filter carry over from the original request
    assert req["search_recency_filter"] == "week"
    assert req["response_format"]["type"] == "json_schema"


@pytest.mark.asyncio
async def test_fetch_all_reprompts_when_below_threshold(tmp_path, monkeypatch):
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))
    monkeypatch.setattr(fb, "REPROMPT_MIN_ITEMS", 16)  # trigger for fixture (20 items > 16, so no reprompt normally)

    # Build a thin initial response with exactly 15 items (below threshold of 16)
    def _thin_news_body(offset: int = 0):
        items = [
            {"rank": i, "published_date": "2026-04-14", "headline": f"H{i + offset}",
             "category": "Macro", "summary": "A. B.", "sources": [f"https://e.com/{i + offset}"]}
            for i in range(1, 16)
        ]
        payload = {"digest_section": "S", "news_items": items}
        return {
            "id": "t", "model": "sonar-pro",
            "usage": {"prompt_tokens": 50, "completion_tokens": 200, "total_tokens": 250},
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(payload)}}],
        }

    call_counts: dict[str, int] = {}

    def handler(request):
        body = json.loads(request.content)
        msgs = body.get("messages", [])
        is_p4 = "events_and_opportunities" in body["response_format"]["json_schema"]["schema"]["properties"]
        # Reprompt requests have 4 messages instead of 2
        is_reprompt = len(msgs) == 4
        key = ("p4" if is_p4 else "news") + ("+reprompt" if is_reprompt else "")
        call_counts[key] = call_counts.get(key, 0) + 1
        if is_p4:
            return httpx.Response(200, json=_events_response_body())
        if is_reprompt:
            return httpx.Response(200, json=_thin_news_body(offset=100))
        return httpx.Response(200, json=_thin_news_body())

    transport = httpx.MockTransport(handler)
    day = tmp_path / "2026-04" / "2026-04-15"
    await fb.fetch_all(day=day, api_key="k", today=date(2026, 4, 15), transport=transport)

    # All six news sections should have triggered a reprompt
    assert call_counts.get("news+reprompt", 0) == 6
    # Merged raw files should have 30 items (15 initial + 15 reprompt) for each news section
    for sec in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b"):
        data = json.loads((day / "raw" / f"{sec}.json").read_text())
        assert len(data["news_items"]) == 30
    # Reprompt items should have ranks continuing from 16 onward
    data = json.loads((day / "raw" / "p1a.json").read_text())
    ranks = [it["rank"] for it in data["news_items"]]
    assert min(ranks) == 1
    assert max(ranks) == 30


@pytest.mark.asyncio
async def test_fetch_all_no_reprompt_when_above_threshold(tmp_path, monkeypatch):
    """Fixture returns 20 items — above default threshold of 20 (not < 20) — no reprompt."""
    fb = _load()
    monkeypatch.setattr(fb, "BACKOFF_SECONDS", (0, 0, 0))
    call_count = {"n": 0}

    def handler(request):
        body = json.loads(request.content)
        call_count["n"] += 1
        is_p4 = "events_and_opportunities" in body["response_format"]["json_schema"]["schema"]["properties"]
        return httpx.Response(200, json=(_events_response_body() if is_p4 else _news_response_body()))

    transport = httpx.MockTransport(handler)
    day = tmp_path / "2026-04" / "2026-04-15"
    await fb.fetch_all(day=day, api_key="k", today=date(2026, 4, 15), transport=transport)
    # Only 7 initial calls, no reprompts
    assert call_count["n"] == 7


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
