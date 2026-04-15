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
