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
    """fetch → filter → parse(Gemini skipped via --no-rewrite)."""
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
    for n in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b", "p4"):
        assert (day / "raw" / f"{n}.json").exists()

    # Stage 2: filter
    rc = asyncio.run(filt.run(
        briefings_root=tmp_path, today=today,
        yt_api_key="yt-key", transport=yt_transport,
    ))
    assert rc == 0
    # Sub-sections are filtered individually, then merged into p1/p2/p3
    for n in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b", "p1", "p2", "p3", "p4"):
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

    async def fake(summary):
        if "A" in summary:
            return "Rewritten A. With **bold**."
        raise RuntimeError("simulated gemini failure")

    updated, result = await rewrite_all_summaries(items, fake)
    assert result.ok == 1
    assert result.failed == 1
    assert "Rewritten A" in updated["p1"][0]["summary"]
    assert updated["p1"][1]["summary"] == "Original B."
