#!/usr/bin/env python3
"""Fetch the daily briefing from the Perplexity API.

Orchestrates four parallel calls (p1..p4) with structured-output JSON schemas
and writes validated responses to briefings/YYYY-MM/YYYY-MM-DD/raw/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
BRIEFINGS = ROOT / "briefings"
PROMPTS = ROOT / "prompts"
SCHEMAS = ROOT / "schemas"

PPLX_URL = "https://api.perplexity.ai/chat/completions"
MODEL = "sonar-pro"
TEMPERATURE = 0.2
MAX_TOKENS = 10000
MAX_RETRIES = 3
BACKOFF_SECONDS = (2, 6, 18)
# If a news section returns fewer than this many raw items, issue one follow-up
# request for additional stories not already covered in the first batch.
REPROMPT_MIN_ITEMS = 20

SECTION_IDS = ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b", "p4")


def today_ph() -> date:
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def day_dir(briefings_root: Path, d: date) -> Path:
    return briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat()


def raw_is_complete(day: Path) -> bool:
    raw = day / "raw"
    return all((raw / f"{n}.json").exists() for n in SECTION_IDS)


def _read(path: Path) -> str:
    return path.read_text().strip()


def _load_schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMAS / name).read_text())


def _prompt(name: str) -> str:
    return _read(PROMPTS / f"{name}.md")


def build_request(section: str, today: date) -> dict[str, Any]:
    """Construct the Perplexity request payload for a section."""
    base: dict[str, Any] = {
        "model": MODEL,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "return_related_questions": False,
        "return_images": False,
    }

    if section in ("p1a", "p1b", "p2a", "p2b", "p3a", "p3b"):
        system = _prompt("_system_analyst")
        schema = _load_schema("news_section.json")
        base["search_recency_filter"] = "week"
    elif section == "p4":
        system = _prompt("_system_events")
        schema = _load_schema("events_section.json")
        # Perplexity requires MM/DD/YYYY for these filters (not ISO).
        after = (today - timedelta(days=180)).strftime("%m/%d/%Y")
        before = (today + timedelta(days=365)).strftime("%m/%d/%Y")
        base["search_after_date_filter"] = after
        base["search_before_date_filter"] = before
    else:
        raise ValueError(f"unknown section: {section}")

    if section in ("p2a", "p2b", "p3a", "p3b"):
        base["web_search_options"] = {"user_location": {"country": "PH"}}

    base["response_format"] = {
        "type": "json_schema",
        "json_schema": {"schema": schema},
    }
    base["messages"] = [
        {"role": "system", "content": system},
        {"role": "user", "content": _prompt(section)},
    ]
    return base


def validate_payload(section: str, payload: dict[str, Any]) -> None:
    """Raise jsonschema.ValidationError if payload doesn't match the section schema."""
    schema_name = "events_section.json" if section == "p4" else "news_section.json"
    schema = _load_schema(schema_name)
    Draft202012Validator(schema).validate(payload)


_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def sentence_count_warnings(items: list[dict[str, Any]], field: str, prefix: str) -> list[str]:
    """Return a list of warning strings for items whose field isn't exactly 2 sentences."""
    warnings: list[str] = []
    for idx, item in enumerate(items, start=1):
        text = item.get(field, "")
        count = len(_SENTENCE_END.findall(text))
        if count != 2:
            warnings.append(f"{prefix} item {idx}: {count} sentences in {field} (expected 2)")
    return warnings


class FetchError(RuntimeError):
    """Raised when a section ultimately fails after all retries."""


@dataclass
class FetchResult:
    section: str
    payload: dict[str, Any]
    latency_s: float
    tokens_in: int
    tokens_out: int
    retries: int


async def fetch_section(
    client: httpx.AsyncClient,
    section: str,
    api_key: str,
    today: date,
) -> FetchResult:
    """Call Perplexity for one section. Retry on transient errors / schema failures."""
    request_body = build_request(section, today=today)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):  # attempt 0..MAX_RETRIES
        start = time.monotonic()
        try:
            resp = await client.post(
                PPLX_URL, headers=headers, json=request_body, timeout=60.0
            )
        except (httpx.TransportError, httpx.TimeoutException) as e:
            last_exc = e
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        if resp.status_code == 429 or 500 <= resp.status_code < 600:
            last_exc = FetchError(f"{section} HTTP {resp.status_code}: {resp.text[:200]}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        if resp.status_code != 200:
            # Non-transient: don't retry.
            raise FetchError(f"{section} HTTP {resp.status_code}: {resp.text[:500]}")

        body = resp.json()
        content = body["choices"][0]["message"]["content"]
        try:
            payload = json.loads(content)
            validate_payload(section, payload)
        except Exception as e:
            last_exc = FetchError(f"{section} validation failed: {e}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_SECONDS[attempt])
                continue
            break

        usage = body.get("usage", {})
        return FetchResult(
            section=section,
            payload=payload,
            latency_s=time.monotonic() - start,
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
            retries=attempt,
        )

    raise FetchError(f"{section} gave up after {MAX_RETRIES} retries: {last_exc}")


def build_reprompt_request(section: str, today: date, prior_payload: dict[str, Any]) -> dict[str, Any]:
    """Build a conversation-continuation request for `section`.

    Injects the prior Perplexity response as the assistant turn, then asks for
    additional stories not already covered.  The response format is identical
    to the original request so the same schema validation applies.
    """
    base = build_request(section, today)
    prior_json = json.dumps(prior_payload, ensure_ascii=False)
    base["messages"].append({"role": "assistant", "content": prior_json})
    base["messages"].append({
        "role": "user",
        "content": (
            "Good. Now find 15 additional news items that are NOT already covered above. "
            "Focus on different events, different sources, and different angles from the "
            "stories you already returned. Return a complete JSON object in exactly the "
            "same format as before."
        ),
    })
    return base


async def _fetch_reprompt(
    client: httpx.AsyncClient,
    section: str,
    api_key: str,
    today: date,
    prior_payload: dict[str, Any],
) -> "FetchResult | None":
    """Single best-effort reprompt call.  Returns None on any failure."""
    request_body = build_reprompt_request(section, today, prior_payload)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    start = time.monotonic()
    try:
        resp = await client.post(PPLX_URL, headers=headers, json=request_body, timeout=60.0)
        if resp.status_code != 200:
            return None
        body = resp.json()
        content = body["choices"][0]["message"]["content"]
        payload = json.loads(content)
        validate_payload(section, payload)
        usage = body.get("usage", {})
        return FetchResult(
            section=section,
            payload=payload,
            latency_s=time.monotonic() - start,
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
            retries=0,
        )
    except Exception:
        return None


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


# Rough Perplexity sonar-pro pricing (USD per 1M tokens). Adjust if docs change.
PRICE_IN_PER_MTOK = 3.0
PRICE_OUT_PER_MTOK = 15.0
PRICE_PER_REQUEST = 0.005


def _estimate_cost(tokens_in: int, tokens_out: int) -> float:
    return (
        PRICE_PER_REQUEST
        + tokens_in * PRICE_IN_PER_MTOK / 1_000_000
        + tokens_out * PRICE_OUT_PER_MTOK / 1_000_000
    )


def _log_line(result: FetchResult) -> str:
    cost = _estimate_cost(result.tokens_in, result.tokens_out)
    ts = datetime.now(ZoneInfo("Asia/Manila")).isoformat(timespec="seconds")
    return (
        f"{ts}  {result.section}  {MODEL}  ok  "
        f"lat={result.latency_s:.1f}s  in={result.tokens_in} out={result.tokens_out} tok  "
        f"est=${cost:.3f}  retries={result.retries}\n"
    )


async def fetch_all(
    day: Path,
    api_key: str,
    today: date,
    transport: httpx.BaseTransport | None = None,
) -> list[FetchResult]:
    """Fetch all 4 sections in parallel and write to `day/raw/`."""
    log_path = day / "run.log"
    day.mkdir(parents=True, exist_ok=True)

    reprompt_log_lines: list[str] = []

    async with httpx.AsyncClient(transport=transport) as client:
        tasks = [
            fetch_section(client, s, api_key=api_key, today=today)
            for s in SECTION_IDS
        ]
        results = list(await asyncio.gather(*tasks))

        # Reprompt pass: if any news section came back thin, ask for more stories.
        for r in results:
            if r.section == "p4":
                continue
            items = r.payload.get("news_items") or []
            if len(items) < REPROMPT_MIN_ITEMS:
                rr = await _fetch_reprompt(client, r.section, api_key, today, r.payload)
                ts = datetime.now(ZoneInfo("Asia/Manila")).isoformat(timespec="seconds")
                if rr is not None:
                    new_items = rr.payload.get("news_items") or []
                    max_rank = max((it.get("rank", 0) for it in items), default=0)
                    for j, it in enumerate(new_items, start=1):
                        it["rank"] = max_rank + j
                    r.payload["news_items"] = items + new_items
                    r.tokens_in += rr.tokens_in
                    r.tokens_out += rr.tokens_out
                    reprompt_log_lines.append(
                        f"{ts}  {r.section}  reprompt  ok  "
                        f"+{len(new_items)} items  "
                        f"in={rr.tokens_in} out={rr.tokens_out} tok\n"
                    )
                else:
                    reprompt_log_lines.append(
                        f"{ts}  {r.section}  reprompt  WARN: failed; "
                        f"keeping original {len(items)} items\n"
                    )

    # Write raw files + log. Collect soft warnings.
    log_lines: list[str] = []
    for r in results:
        _atomic_write_json(day / "raw" / f"{r.section}.json", r.payload)
        log_lines.append(_log_line(r))
        if r.section == "p4":
            items = r.payload.get("events_and_opportunities", [])
        else:
            items = r.payload.get("news_items", [])
        warnings = sentence_count_warnings(items, field="summary", prefix=r.section)
        for w in warnings:
            log_lines.append(f"  WARN: {w}\n")

    total_cost = sum(_estimate_cost(r.tokens_in, r.tokens_out) for r in results)
    wall = max(r.latency_s for r in results)
    log_lines.append(f"total: ~${total_cost:.3f}  wall: {wall:.1f}s\n")
    log_lines.extend(reprompt_log_lines)
    with log_path.open("a") as f:
        f.writelines(log_lines)

    return results


async def run(
    briefings_root: Path,
    today: date,
    api_key: str,
    force: bool,
    transport: httpx.BaseTransport | None = None,
) -> int:
    day = day_dir(briefings_root, today)
    if raw_is_complete(day) and not force:
        print(f"[fetch] skip: {day}/raw already complete (use --force-fetch to overwrite)")
        return 0
    try:
        await fetch_all(day=day, api_key=api_key, today=today, transport=transport)
    except FetchError as e:
        print(f"[fetch] ERROR: {e}", file=sys.stderr)
        return 2
    print(f"[fetch] wrote 7 files → {day}/raw")
    return 0


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fetch daily Perplexity briefing")
    p.add_argument("--force-fetch", action="store_true",
                   help="Overwrite today's raw/ even if it's already populated.")
    p.add_argument("--date", type=str, default=None,
                   help="YYYY-MM-DD (defaults to today in Asia/Manila).")
    p.add_argument("--briefings-dir", type=Path, default=BRIEFINGS,
                   help="Override the briefings/ root (for testing).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv  # lazy so tests don't need it
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    load_dotenv(ROOT / ".env")
    api_key = os.environ.get("PPLX_API_KEY")
    if not api_key:
        print("ERROR: PPLX_API_KEY not set. Copy .env.example to .env and fill it in.",
              file=sys.stderr)
        return 1

    today = date.fromisoformat(args.date) if args.date else today_ph()
    return asyncio.run(run(
        briefings_root=args.briefings_dir,
        today=today,
        api_key=api_key,
        force=args.force_fetch,
    ))


if __name__ == "__main__":
    sys.exit(main())
