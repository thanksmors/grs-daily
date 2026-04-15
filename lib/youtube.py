"""YouTube source filter: URL detection, channel resolution, sub-count lookup."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import httpx

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}


def is_youtube_url(url: str) -> bool:
    """True if the URL is a YouTube link."""
    try:
        host = urlparse(url).hostname or ""
    except Exception:
        return False
    return host.lower() in _YT_HOSTS


def extract_from_url(url: str) -> Optional[tuple[str, str]]:
    """Return (kind, value) for a recognized YouTube URL shape.

    kind is one of "video" (value = video id), "channel" (value = channel id
    starting with UC), or "handle" (value = handle without @). Returns None
    if the URL is not YouTube or is an unrecognized shape (e.g. playlist).
    """
    if not is_youtube_url(url):
        return None
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    # youtu.be/<videoId>
    if host == "youtu.be":
        vid = path.lstrip("/").split("/")[0]
        return ("video", vid) if vid else None

    # youtube.com/watch?v=<videoId>
    if path == "/watch":
        qs = parse_qs(parsed.query)
        vid = qs.get("v", [None])[0]
        return ("video", vid) if vid else None

    # youtube.com/channel/UCxxxx[/...]
    m = re.match(r"^/channel/(UC[\w\-]+)", path)
    if m:
        return ("channel", m.group(1))

    # youtube.com/@handle[/...]
    m = re.match(r"^/@([\w\-.]+)", path)
    if m:
        return ("handle", m.group(1))

    return None


_YT_API = "https://www.googleapis.com/youtube/v3"
SUB_COUNT_THRESHOLD = 500_000


@dataclass
class SubCache:
    """Per-run memoization of channel lookups and sub counts."""
    channel_by_url: dict[str, Optional[str]] = field(default_factory=dict)
    subs_by_channel: dict[str, Optional[int]] = field(default_factory=dict)


async def lookup_channel_id(
    client: httpx.AsyncClient,
    kind: str,
    value: str,
    api_key: str,
) -> Optional[str]:
    """Resolve (kind, value) to a channel ID (UCxxxx), or None."""
    if kind == "channel":
        return value
    if kind == "video":
        r = await client.get(
            f"{_YT_API}/videos",
            params={"part": "snippet", "id": value, "key": api_key},
            timeout=15.0,
        )
        if r.status_code != 200:
            return None
        items = r.json().get("items") or []
        if not items:
            return None
        return items[0].get("snippet", {}).get("channelId")
    if kind == "handle":
        r = await client.get(
            f"{_YT_API}/channels",
            params={"part": "id", "forHandle": value, "key": api_key},
            timeout=15.0,
        )
        if r.status_code != 200:
            return None
        items = r.json().get("items") or []
        if not items:
            return None
        return items[0].get("id")
    return None


async def lookup_sub_count(
    client: httpx.AsyncClient,
    channel_id: str,
    api_key: str,
) -> Optional[int]:
    """Return subscriberCount for a channel, or None if hidden/unavailable."""
    r = await client.get(
        f"{_YT_API}/channels",
        params={"part": "statistics", "id": channel_id, "key": api_key},
        timeout=15.0,
    )
    if r.status_code != 200:
        return None
    items = r.json().get("items") or []
    if not items:
        return None
    stats = items[0].get("statistics", {})
    raw = stats.get("subscriberCount")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


async def _evaluate_url(
    client: httpx.AsyncClient,
    url: str,
    api_key: str,
    cache: SubCache,
) -> tuple[bool, str]:
    """Return (keep, reason). keep=True means keep the URL in sources."""
    if not is_youtube_url(url):
        return True, "not-yt"

    if url in cache.channel_by_url:
        channel_id = cache.channel_by_url[url]
    else:
        extracted = extract_from_url(url)
        if extracted is None:
            cache.channel_by_url[url] = None
            return True, "yt-unknown-shape-kept"
        kind, value = extracted
        try:
            channel_id = await lookup_channel_id(client, kind, value, api_key)
        except (httpx.TransportError, httpx.TimeoutException):
            cache.channel_by_url[url] = None
            return True, "yt-lookup-error-kept"
        cache.channel_by_url[url] = channel_id

    if channel_id is None:
        return False, "yt-channel-not-resolved"

    if channel_id in cache.subs_by_channel:
        subs = cache.subs_by_channel[channel_id]
    else:
        try:
            subs = await lookup_sub_count(client, channel_id, api_key)
        except (httpx.TransportError, httpx.TimeoutException):
            cache.subs_by_channel[channel_id] = None
            return True, "yt-subs-error-kept"
        cache.subs_by_channel[channel_id] = subs

    if subs is None:
        return True, "yt-subs-hidden-kept"
    if subs < SUB_COUNT_THRESHOLD:
        return False, f"yt-low-subs-{subs}"
    return True, f"yt-ok-{subs}"


async def filter_item_sources(
    client: httpx.AsyncClient,
    item: dict[str, Any],
    api_key: str,
    cache: SubCache,
) -> tuple[Optional[dict[str, Any]], list[str]]:
    """Return (new_item, log_lines). new_item is None if item dropped."""
    sources = item.get("sources", []) or []
    kept: list[str] = []
    logs: list[str] = []

    for url in sources:
        keep, reason = await _evaluate_url(client, url, api_key, cache)
        if keep:
            kept.append(url)
        else:
            logs.append(f"source removed: {url} ({reason})")

    if not kept:
        logs.append(f"item dropped: all {len(sources)} sources failed YT filter")
        return None, logs

    new_item = dict(item)
    new_item["sources"] = kept
    return new_item, logs
