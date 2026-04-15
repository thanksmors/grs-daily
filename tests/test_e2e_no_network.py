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

    # Simulate filter step: copy raw/ → filtered/ (filter-briefings.py needs
    # a live YT API key; in the no-network smoke test we bypass it by copying).
    filtered = day / "filtered"
    filtered.mkdir(parents=True, exist_ok=True)
    for n in ("p1", "p2", "p3", "p4"):
        (filtered / f"{n}.json").write_text((day / "raw" / f"{n}.json").read_text())

    # Now run parse-briefing.py via subprocess (--no-rewrite skips Gemini call)
    import subprocess
    result = subprocess.run(
        [
            sys.executable, str(ROOT / "parse-briefing.py"),
            "--date", "2026-04-15",
            "--briefings-dir", str(tmp_path),
            "--no-rewrite",
        ],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    staged = day / "staged"
    for n in ("p1.json", "p2.json", "p3.json", "p4.json", "brief-meta.json"):
        assert (staged / n).exists()
