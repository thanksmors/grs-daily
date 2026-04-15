"""Gemini rewrite: rewrite a briefing summary in parallel with live progress."""
from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

GEMINI_MODEL = "gemini-3-flash-preview"

REWRITE_SYSTEM_PROMPT = """You rewrite 2-sentence executive news summaries for a holding-company
CEO. Keep both sentences. Preserve every fact, number, and entity — do
not drop meaning or insight. Make it tighter and punchier: no filler
words, no hedging, active voice. Emphasize with **markdown bold** the
2–4 most significant items: key numbers/stats, decisive verbs or events,
and critical entities (company names, rates, dates). Do not bold more
than 4 phrases. Do not add new information. Return only the rewritten
summary — no preamble, no quotes, no commentary."""


@dataclass
class RewriteResult:
    ok: int = 0
    failed: int = 0
    warnings: list[str] = field(default_factory=list)


RewriteFunc = Callable[[str], Awaitable["str | None"]]


async def rewrite_all_summaries(
    items_by_section: dict[str, list[dict[str, Any]]],
    rewrite_one: RewriteFunc,
    show_progress: bool = False,
) -> tuple[dict[str, list[dict[str, Any]]], RewriteResult]:
    """Rewrite `summary` on every item across sections in parallel.

    `rewrite_one` is an async function taking the original summary and returning
    the rewritten one (or None/empty on failure). On failure, the original
    summary is preserved.
    """
    flat: list[tuple[str, int]] = []
    for section, items in items_by_section.items():
        for idx, _ in enumerate(items):
            flat.append((section, idx))

    total = len(flat)
    if total == 0:
        return items_by_section, RewriteResult()

    async def one(section: str, idx: int) -> tuple[str, int, str | None, str | None]:
        orig = items_by_section[section][idx].get("summary", "")
        try:
            new = await rewrite_one(orig)
            if not new or not new.strip():
                return section, idx, None, "empty-response"
            return section, idx, new, None
        except Exception as e:
            return section, idx, None, f"{type(e).__name__}: {e}"

    tasks = [asyncio.create_task(one(s, i)) for s, i in flat]

    result = RewriteResult()
    updated = {s: [dict(it) for it in items] for s, items in items_by_section.items()}

    done_count = 0
    for coro in asyncio.as_completed(tasks):
        section, idx, new_summary, err = await coro
        done_count += 1
        if new_summary is not None:
            updated[section][idx]["summary"] = new_summary
            result.ok += 1
        else:
            result.failed += 1
            result.warnings.append(f"{section}[{idx}]: {err}")
        if show_progress:
            sys.stderr.write(f"\r[rewrite] rewriting summaries: {done_count}/{total}")
            sys.stderr.flush()

    if show_progress:
        sys.stderr.write("\n")
        sys.stderr.flush()

    return updated, result


def make_gemini_rewriter(api_key: str) -> RewriteFunc:
    """Construct the async rewrite-one function backed by google-genai."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    async def rewrite_one(summary: str) -> str | None:
        response = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=summary,
            config=types.GenerateContentConfig(
                system_instruction=REWRITE_SYSTEM_PROMPT,
                temperature=0.3,
                response_mime_type="application/json",
                response_schema={
                    "type": "OBJECT",
                    "required": ["rewritten_summary"],
                    "properties": {
                        "rewritten_summary": {"type": "STRING"},
                    },
                },
            ),
        )
        try:
            data = json.loads(response.text)
        except Exception:
            return None
        val = data.get("rewritten_summary")
        return val if isinstance(val, str) and val.strip() else None

    return rewrite_one


# ── BATCHED SCORE + REWRITE (per section) ──────────────────────

SCORE_AND_REWRITE_SYSTEM_PROMPT = """You rewrite and score executive news items for a
holding-company CEO's daily briefing. For each input item, return:

  - score (int 0-100): how valuable this item is for today's briefing. Apply:
      • Recency (0.35): days since published_date. 0 days = full credit.
        Decay ~5 points per day older; floor 0.
      • Impact / materiality (0.35): how much the item moves outcomes for
        Philippine consumer, consumer finance, retail, real estate, tourism,
        Southeast-Asia macro, e-commerce, export.
      • Novelty (0.15): distinct vs other items in this same batch. A story
        restating an event already present scores lower on novelty.
      • Breadth contribution (0.15): does this cover a subtopic others don't?
        A lone Risk-Watch item scores higher on breadth when Tourism is
        already well-represented in the batch.

  - rewritten_summary: 1-2 sentences, tighter prose than the original,
    inline **bold** on 2-4 key entities/numbers. Preserve all facts; do
    not add claims, quotes, preamble, or commentary.

Return a JSON array in the same order as the input. Every input item must
get exactly one output entry with the same id."""


def score_and_rewrite_section(
    section_name: str,
    items: list[dict],
    api_key: str,
) -> list[dict]:
    """Blocking batched call: scores and rewrites all items in one section.

    Returns a new list of items (copies) with `score` (int) attached and
    `summary` replaced by the rewritten version. Items are returned in the
    same order as input.

    Raises on API failure; caller decides whether to fall back.
    """
    from google import genai
    from google.genai import types

    if not items:
        return []

    client = genai.Client(api_key=api_key)

    payload = [
        {
            "id": i,
            "category": it.get("category", ""),
            "headline": it.get("headline", ""),
            "summary": it.get("summary", ""),
            "published_date": it.get("published_date", ""),
        }
        for i, it in enumerate(items)
    ]

    contents = json.dumps({"section": section_name, "items": payload}, ensure_ascii=False)

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SCORE_AND_REWRITE_SYSTEM_PROMPT,
            temperature=0.3,
            response_mime_type="application/json",
            response_schema={
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "required": ["id", "score", "rewritten_summary"],
                    "properties": {
                        "id": {"type": "INTEGER"},
                        "score": {"type": "INTEGER"},
                        "rewritten_summary": {"type": "STRING"},
                    },
                },
            },
        ),
    )

    data = json.loads(response.text)
    by_id = {d["id"]: d for d in data if isinstance(d, dict) and "id" in d}

    out: list[dict] = []
    for i, it in enumerate(items):
        copy = dict(it)
        entry = by_id.get(i)
        if entry is None:
            # Model dropped this item; preserve original, assign neutral score.
            copy["score"] = 50
        else:
            try:
                copy["score"] = int(entry.get("score", 50))
            except (TypeError, ValueError):
                copy["score"] = 50
            rs = entry.get("rewritten_summary")
            if isinstance(rs, str) and rs.strip():
                copy["summary"] = rs
        out.append(copy)

    return out
