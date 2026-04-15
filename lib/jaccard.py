"""Jaccard similarity + deduplication helpers for briefing items."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

_STOPWORDS = frozenset({
    "a", "an", "the", "of", "in", "to", "and", "for", "on", "at", "by",
    "with", "is", "are", "was", "were", "be", "been", "this", "that",
    "these", "those", "it", "its", "as", "from", "has", "had",
    "will", "would", "could", "should", "or", "but",
    "today", "next", "month",
})

# Words: letters, digits, hyphens, periods (to preserve "6.0", "500bn")
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9.\-]*")


def tokenize(text: str) -> set[str]:
    """Return the token set for Jaccard comparison.

    Lowercase → strip **bold** markers → extract words (alnum/./hyphen) →
    remove stopwords → drop length-1 tokens.
    """
    if not text:
        return set()
    s = text.lower().replace("**", "")
    tokens = _WORD_RE.findall(s)
    return {t for t in tokens if len(t) > 1 and t not in _STOPWORDS}


def jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard similarity: |A ∩ B| / |A ∪ B|. Returns 0 for empty union."""
    if not a and not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def item_tokens(item: dict[str, Any]) -> set[str]:
    """Tokenize the concatenation of headline + summary."""
    text = f"{item.get('headline', '')} {item.get('summary', '')}"
    return tokenize(text)


def _pick_winner(a: dict[str, Any], b: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (kept, discarded). Newer published_date wins; tiebreak by lower rank."""
    pa = a.get("published_date", "")
    pb = b.get("published_date", "")
    if pa > pb:
        return a, b
    if pa < pb:
        return b, a
    # Tie — lower rank wins
    ra = a.get("rank", 9999)
    rb = b.get("rank", 9999)
    return (a, b) if ra <= rb else (b, a)


def _union_sources(kept: dict[str, Any], discarded: dict[str, Any]) -> None:
    """Merge discarded's sources into kept's, dedup by URL, preserving order."""
    seen = set(kept.get("sources") or [])
    merged = list(kept.get("sources") or [])
    for url in discarded.get("sources") or []:
        if url not in seen:
            merged.append(url)
            seen.add(url)
    kept["sources"] = merged


def dedup_intraday(
    items: list[dict[str, Any]],
    threshold: float = 0.2,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Merge near-duplicates within each category group.

    Returns (kept_items, log_lines). The kept list preserves the original
    rank order of the survivors (it does not renumber).
    """
    if not items:
        return [], []

    # Group by category (missing category → its own bucket).
    buckets: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for it in items:
        cat = it.get("category", "") or "(uncategorized)"
        if cat not in buckets:
            order.append(cat)
            buckets[cat] = []
        buckets[cat].append(it)

    logs: list[str] = []
    survivors_by_id: dict[int, dict[str, Any]] = {}

    for cat in order:
        group = sorted(buckets[cat], key=lambda x: x.get("rank", 9999))
        kept: list[dict[str, Any]] = []
        for candidate in group:
            cand_tok = item_tokens(candidate)
            merged = False
            for i, k in enumerate(kept):
                k_tok = item_tokens(k)
                sim = jaccard(cand_tok, k_tok)
                if sim >= threshold:
                    winner, loser = _pick_winner(k, candidate)
                    _union_sources(winner, loser)
                    if winner is not k:
                        # Candidate won; replace k in kept with candidate
                        # (candidate already has unioned sources).
                        kept[i] = candidate
                    logs.append(
                        f"merged item rank={loser.get('rank')} "
                        f"'{loser.get('headline', '')[:60]}' "
                        f"({loser.get('published_date', '?')}) "
                        f"into rank={winner.get('rank')} "
                        f"'{winner.get('headline', '')[:60]}' "
                        f"({winner.get('published_date', '?')}) "
                        f"jaccard={sim:.2f}"
                    )
                    merged = True
                    break
            if not merged:
                kept.append(candidate)
        for it in kept:
            survivors_by_id[id(it)] = it

    # Return survivors in rank-ascending order.
    result = list(survivors_by_id.values())
    result.sort(key=lambda x: x.get("rank", 9999))
    return result, logs


def load_historical_items(
    briefings_root: Path,
    today: date,
    section: str,
    days_back: int = 6,
) -> list[dict[str, Any]]:
    """Load items from <briefings>/YYYY-MM/YYYY-MM-DD/staged/<section>.json for
    the `days_back` days preceding `today`. Missing days silently skipped.
    Returns a flat list of items from all found files.
    """
    collected: list[dict[str, Any]] = []
    for delta in range(1, days_back + 1):
        d = today - timedelta(days=delta)
        path = briefings_root / f"{d.year:04d}-{d.month:02d}" / d.isoformat() / "staged" / f"{section}.json"
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text())
        except Exception:
            continue
        collected.extend(data.get("news_items") or [])
    return collected


def dedup_crossday(
    today_items: list[dict[str, Any]],
    historical_items: list[dict[str, Any]],
    threshold: float = 0.2,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Drop today's items already present in historical runs.

    Match rule: Jaccard >= threshold on headline+summary tokens.
    If today's published_date > historical's → keep as update.
    Else → drop.
    """
    logs: list[str] = []
    survivors: list[dict[str, Any]] = []

    for it in today_items:
        it_tok = item_tokens(it)
        it_date = it.get("published_date", "")
        dropped = False
        for hist in historical_items:
            sim = jaccard(it_tok, item_tokens(hist))
            if sim >= threshold:
                h_date = hist.get("published_date", "")
                if it_date > h_date:
                    logs.append(
                        f"cross-day kept as update: rank={it.get('rank')} "
                        f"'{it.get('headline', '')[:60]}' ({it_date}) "
                        f"matches historical '{hist.get('headline', '')[:60]}' ({h_date}) "
                        f"jaccard={sim:.2f}"
                    )
                    break
                else:
                    logs.append(
                        f"cross-day dropped: rank={it.get('rank')} "
                        f"'{it.get('headline', '')[:60]}' ({it_date}) "
                        f"matches historical '{hist.get('headline', '')[:60]}' ({h_date}) "
                        f"jaccard={sim:.2f}"
                    )
                    dropped = True
                    break
        if not dropped:
            survivors.append(it)

    return survivors, logs
