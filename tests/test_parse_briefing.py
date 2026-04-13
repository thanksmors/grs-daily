"""Tests for parse-briefing.py — the JSON sanitize/stage script."""
import json
from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_parser():
    spec = importlib.util.spec_from_file_location(
        "parse_briefing", ROOT / "parse-briefing.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["parse_briefing"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_sanitize_strips_blind_spot_from_digest_section():
    pb = _load_parser()
    out = pb.sanitize_string("Global Macro, Vietnam & Blind Spots")
    assert "blind spot" not in out.lower()
    assert "Global Macro" in out
    assert "Vietnam" in out


def test_sanitize_replaces_blind_spot_category_with_risk_watch():
    pb = _load_parser()
    out = pb.sanitize_string("Blind Spot Analysis")
    assert "blind spot" not in out.lower()
    assert out == "Risk Watch"


def test_load_news_top_n_sorts_by_rank_and_truncates(tmp_path):
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json", top_n=9)
    assert data["digest_section"] == "Global Macro, Vietnam & Risk Watch"
    assert len(data["news_items"]) == 9
    ranks = [item["rank"] for item in data["news_items"]]
    assert ranks == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_load_news_sanitizes_categories():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json", top_n=9)
    for item in data["news_items"]:
        assert "blind spot" not in item["category"].lower()


def test_load_events_sorts_descending_by_event_date():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json")
    dates = [e["event_date"] for e in data["events_and_opportunities"]]
    assert dates == ["2026-11-18", "2026-05-22", "2026-03-18"]


def test_pipeline_writes_all_assets(tmp_path, monkeypatch):
    pb = _load_parser()
    out_dir = tmp_path / "assets"
    out_dir.mkdir()
    pb.run_pipeline(
        inputs={
            "p1": FIXTURES / "p1-test.json",
            "p2": FIXTURES / "p2-test.json",
            "p3": FIXTURES / "p3-test.json",
            "p4": FIXTURES / "p4-test.json",
        },
        out_dir=out_dir,
        brief_date="2026-04-14",
    )
    for name in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (out_dir / name).exists(), f"missing {name}"
    meta = json.loads((out_dir / "brief-meta.json").read_text())
    assert meta["date"] == "2026-04-14"
    assert isinstance(meta["topics"], list) and len(meta["topics"]) > 0