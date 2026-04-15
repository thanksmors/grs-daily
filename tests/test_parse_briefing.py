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
    out = pb.sanitize_string("Global Macro, Vietnam Expansion & Blind Spots")
    assert "blind spot" not in out.lower()
    assert "Global Macro" in out
    assert "Vietnam" in out


def test_sanitize_replaces_blind_spot_category_with_risk_watch():
    pb = _load_parser()
    out = pb.sanitize_string("Blind Spot Analysis")
    assert "blind spot" not in out.lower()
    assert out == "Risk Watch"


def test_load_news_returns_all_items_sorted_by_rank():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json")
    assert data["digest_section"] == "Global Macro, Vietnam Expansion & Risk Watch"
    assert len(data["news_items"]) == 12
    ranks = [item["rank"] for item in data["news_items"]]
    assert ranks == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]


def test_load_news_sanitizes_categories():
    pb = _load_parser()
    data = pb.load_news_section(FIXTURES / "p1-test.json")
    for item in data["news_items"]:
        assert "blind spot" not in item["category"].lower()


def test_load_events_sorts_ascending_and_filters_past():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json", brief_date="2026-04-14")
    dates = [e["event_date"] for e in data["events_and_opportunities"]]
    # Ascending: May, November. Past dates (March 18, April 1 < April 14) and empty filtered out.
    assert dates == ["2026-05-22", "2026-11-18"]


def test_load_events_skips_empty_event_date():
    pb = _load_parser()
    data = pb.load_events_section(FIXTURES / "p4-test.json", brief_date="2026-04-14")
    for e in data["events_and_opportunities"]:
        assert e["event_date"] != ""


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


def test_cli_reads_filtered_writes_staged_with_no_rewrite(tmp_path, monkeypatch):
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


def test_sanitize_strips_single_citation_marker():
    pb = _load_parser()
    out = pb.sanitize_string("Lorem ipsum.[1]")
    assert out == "Lorem ipsum."


def test_sanitize_strips_multi_citation_marker():
    pb = _load_parser()
    out = pb.sanitize_string("Claim here.[1, 3]")
    assert out == "Claim here."


def test_sanitize_strips_midstring_citation_marker():
    pb = _load_parser()
    out = pb.sanitize_string("Foo[2] bar.")
    assert out == "Foo bar."


def test_sanitize_preserves_non_numeric_brackets():
    pb = _load_parser()
    out = pb.sanitize_string("Acme [Holdings] Inc.")
    assert out == "Acme [Holdings] Inc."


def test_sanitize_news_item_strips_high_priority_label(tmp_path):
    pb = _load_parser()
    fixture = {
        "digest_section": "S",
        "news_items": [
            {"rank": 1, "published_date": "2026-04-14", "headline": "H",
             "category": "Philippine Consumer Finance (High Priority)",
             "summary": "A. B.", "sources": ["https://e.com"]},
            {"rank": 2, "published_date": "2026-04-14", "headline": "H2",
             "category": "Consumer Finance (high priority)",
             "summary": "A. B.", "sources": ["https://e.com"]},
        ],
    }
    p = tmp_path / "p2.json"
    p.write_text(json.dumps(fixture))
    data = pb.load_news_section(p)
    cats = [it["category"] for it in data["news_items"]]
    assert cats[0] == "Philippine Consumer Finance"
    assert cats[1] == "Consumer Finance"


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
    pb = _load_parser()
    out = pb.load_events_section(p, brief_date="2026-01-01")
    assert out["events_and_opportunities"][0]["summary"] == "Key event drives exports."


def test_score_threshold_drops_below_50():
    pb = _load_parser()
    items = [
        {"category": "A", "summary": "x", "score": 49},
        {"category": "A", "summary": "y", "score": 50},
        {"category": "B", "summary": "z", "score": 80},
    ]
    out = pb._apply_score_threshold(items, threshold=50)
    assert len(out) == 2
    assert all(it["score"] >= 50 for it in out)


def test_per_category_cap_keeps_top_3():
    pb = _load_parser()
    items = [
        {"category": "A", "score": 90},
        {"category": "A", "score": 80},
        {"category": "A", "score": 70},
        {"category": "A", "score": 60},
        {"category": "A", "score": 55},
        {"category": "B", "score": 85},
    ]
    out = pb._apply_per_category_cap(items, cap=3)
    a_scores = sorted((it["score"] for it in out if it["category"] == "A"), reverse=True)
    assert a_scores == [90, 80, 70]
    assert any(it["category"] == "B" for it in out)


def test_breadth_first_round_robin_ordering():
    pb = _load_parser()
    items = [
        {"category": "A", "score": 90, "id": "a1"},
        {"category": "A", "score": 80, "id": "a2"},
        {"category": "B", "score": 85, "id": "b1"},
        {"category": "B", "score": 60, "id": "b2"},
        {"category": "C", "score": 70, "id": "c1"},
    ]
    out = pb._breadth_first_order(items)
    assert [o["id"] for o in out[:3]] == ["a1", "b1", "c1"]
    assert [o["id"] for o in out[3:]] == ["a2", "b2"]

def test_gemini_failure_falls_back_to_raw(tmp_path, monkeypatch):
    """If score_and_rewrite_section raises for a section, items pass through
    unscored and unfiltered."""
    pb = _load_parser()

    def boom(section_name, items, api_key):
        raise RuntimeError("network kaboom")

    monkeypatch.setattr("lib.gemini.score_and_rewrite_section", boom)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-test")

    day = tmp_path / "day"
    (day / "filtered").mkdir(parents=True)
    src = day / "filtered" / "p1.json"
    src.write_text(json.dumps({
        "digest_section": "x",
        "news_items": [
            {"category": "A", "summary": "s1", "headline": "h1", "published_date": "2026-04-15"},
        ],
    }))
    for name in ("p2", "p3"):
        (day / "filtered" / f"{name}.json").write_text(json.dumps({"digest_section": "x", "news_items": []}))
    (day / "filtered" / "p4.json").write_text(json.dumps({"digest_section": "x", "events_and_opportunities": []}))

    inputs = {n: day / "filtered" / f"{n}.json" for n in ("p1", "p2", "p3", "p4")}
    pb._apply_gemini_score_and_filter(inputs, day)

    roundtrip = json.loads(src.read_text())
    assert roundtrip["news_items"][0]["summary"] == "s1"


def test_events_truncated_to_seven(tmp_path):
    pb = _load_parser()
    fixture = {
        "digest_section": "Events",
        "events_and_opportunities": [
            {"rank": i, "name": f"E{i}", "event_date": f"2099-01-{i:02d}",
             "location": "x", "summary": "s", "link": "https://example.com"}
            for i in range(1, 13)
        ],
    }
    p = tmp_path / "p4.json"
    p.write_text(json.dumps(fixture))
    out = pb.load_events_section(p, brief_date="2026-01-01")
    assert len(out["events_and_opportunities"]) == 7
    assert [e["name"] for e in out["events_and_opportunities"]] == [f"E{i}" for i in range(1, 8)]


def test_strip_category_prefix_removes_prefix():
    pb = _load_parser()
    items = [
        {"category": "Philippine Economy", "summary": "a"},
        {"category": "Philippine Policy & Politics", "summary": "b"},
        {"category": "Advertising", "summary": "c"},
    ]
    result = pb._strip_category_prefix(items, "Philippine ")
    assert result[0]["category"] == "Economy"
    assert result[1]["category"] == "Policy & Politics"
    assert result[2]["category"] == "Advertising"  # unchanged — no prefix


def test_strip_category_prefix_does_not_mutate_input():
    pb = _load_parser()
    items = [{"category": "Philippine Economy", "summary": "a"}]
    pb._strip_category_prefix(items, "Philippine ")
    assert items[0]["category"] == "Philippine Economy"
