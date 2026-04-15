"""Tests for lib/gemini.py — rewrite a summary, batch with progress."""
import asyncio

import pytest

from lib.gemini import RewriteResult, rewrite_all_summaries


class FakeClient:
    """Stand-in for google-genai client. Its rewrite_one coroutine we control."""
    def __init__(self, script):
        self.script = script
        self.calls = 0

    async def rewrite_one(self, summary: str) -> str | None:
        idx = self.calls
        self.calls += 1
        result = self.script[idx]
        if isinstance(result, Exception):
            raise result
        return result


@pytest.mark.asyncio
async def test_rewrite_all_happy_path():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original 1."}],
        "p2": [{"rank": 1, "summary": "Original 2."}, {"rank": 2, "summary": "Original 3."}],
    }
    fake = FakeClient(["Rewritten 1.", "Rewritten 2.", "Rewritten 3."])
    updated, result = await rewrite_all_summaries(items_by_section, fake.rewrite_one)
    assert result.ok == 3
    assert result.failed == 0
    # Order of completion is nondeterministic; check all three got rewritten.
    summaries = [updated["p1"][0]["summary"], updated["p2"][0]["summary"], updated["p2"][1]["summary"]]
    assert all(s.startswith("Rewritten") for s in summaries)


@pytest.mark.asyncio
async def test_rewrite_all_keeps_original_on_failure():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original A."}, {"rank": 2, "summary": "Original B."}],
    }
    # First call succeeds, second raises. Order of async as_completed may vary,
    # so we use a dispatch keyed on summary content.
    async def fake(summary: str):
        if "A" in summary:
            return "Rewritten A."
        raise RuntimeError("boom")
    updated, result = await rewrite_all_summaries(items_by_section, fake)
    assert result.ok == 1
    assert result.failed == 1
    assert updated["p1"][0]["summary"] == "Rewritten A."
    assert updated["p1"][1]["summary"] == "Original B."  # preserved


@pytest.mark.asyncio
async def test_rewrite_all_empty_result_treated_as_failure():
    items_by_section = {
        "p1": [{"rank": 1, "summary": "Original."}],
    }
    async def fake(summary: str):
        return ""  # empty → failure
    updated, result = await rewrite_all_summaries(items_by_section, fake)
    assert result.failed == 1
    assert updated["p1"][0]["summary"] == "Original."


@pytest.mark.asyncio
async def test_rewrite_all_empty_sections_ok():
    async def dummy(s):
        return None
    updated, result = await rewrite_all_summaries({}, dummy)
    assert updated == {}
    assert result.ok == 0
    assert result.failed == 0
