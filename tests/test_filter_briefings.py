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
    for s in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b"):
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
    _write_raw(tmp_path, "p1a", _news_payload(items))
    for s in ("p1b", "p2a", "p2b", "p3a", "p3b"):
        _write_raw(tmp_path, s, _news_payload([]))
    _write_raw(tmp_path, "p4", _events_payload([]))

    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"items": []}))
    day = tmp_path / "2026-04" / "2026-04-15"
    asyncio.run(fb.run(
        briefings_root=tmp_path, today=date(2026, 4, 15),
        yt_api_key="k", transport=transport,
    ))

    # After merge, the merged p1.json contains the deduped items from p1a
    filtered = json.loads((day / "filtered" / "p1.json").read_text())
    assert len(filtered["news_items"]) == 1
    assert set(filtered["news_items"][0]["sources"]) == {
        "https://reuters.com/1", "https://bloomberg.com/1",
    }


def test_filter_merges_subsections_into_unified_sections(tmp_path):
    fb = _load()

    # Items must be sufficiently distinct to survive intra-day Jaccard dedup.
    # Using unique proper nouns and numeric tokens to ensure low Jaccard similarity.
    def _make_items(prefix, count):
        topics = [
            "BSP raises interest rates quarter point peso dollar",
            "Alibaba acquires logistics startup billion investment",
            "Typhoon Carina landfall Visayas evacuation warning",
            "Ayala Land BGC tower construction lease office",
            "GCash Maya fintech payments digital banking regulation",
            "Palawan resort tourism arrivals airport infrastructure",
            "SSS GSIS pension loan borrowers salary deduction",
        ]
        return [
            {"rank": i, "category": "Macro", "published_date": "2026-04-14",
             "headline": topics[(i - 1) % len(topics)],
             "summary": "Unique context. Different angle.",
             "sources": [f"https://e.com/{prefix}/{i}"]}
            for i in range(1, count + 1)
        ]

    # Use small counts (1 item each) to guarantee no intra-day dedup
    _write_raw(tmp_path, "p1a", _news_payload(_make_items("p1a", 1)))
    _write_raw(tmp_path, "p1b", _news_payload(_make_items("p1b", 1)))
    _write_raw(tmp_path, "p2a", _news_payload(_make_items("p2a", 1)))
    _write_raw(tmp_path, "p2b", _news_payload(_make_items("p2b", 1)))
    _write_raw(tmp_path, "p3a", _news_payload(_make_items("p3a", 1)))
    _write_raw(tmp_path, "p3b", _news_payload(_make_items("p3b", 1)))
    _write_raw(tmp_path, "p4", _events_payload([]))

    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"items": []}))
    day = tmp_path / "2026-04" / "2026-04-15"
    rc = asyncio.run(fb.run(
        briefings_root=tmp_path, today=date(2026, 4, 15),
        yt_api_key="k", transport=transport,
    ))
    assert rc == 0

    # p1: 1 + 1 = 2 items, correct title
    p1 = json.loads((day / "filtered" / "p1.json").read_text())
    assert len(p1["news_items"]) == 2
    assert p1["digest_section"] == "Global Macro, Vietnam & Risk Watch"

    # p2: 1 + 1 = 2 items, correct title
    p2 = json.loads((day / "filtered" / "p2.json").read_text())
    assert len(p2["news_items"]) == 2
    assert p2["digest_section"] == "Philippine Core Operations & Finance"

    # p3: 1 + 1 = 2 items, correct title
    p3 = json.loads((day / "filtered" / "p3.json").read_text())
    assert len(p3["news_items"]) == 2
    assert p3["digest_section"] == "Philippine Real Estate & Tourism Assets"
