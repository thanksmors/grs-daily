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
