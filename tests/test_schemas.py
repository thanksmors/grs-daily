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
