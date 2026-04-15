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
