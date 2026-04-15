"""Tests for lib/youtube.py — URL detection, channel resolution, sub-count filter."""
import json
from pathlib import Path

import httpx
import pytest

from lib.youtube import (
    SubCache,
    extract_from_url,
    filter_item_sources,
    is_youtube_url,
    lookup_channel_id,
    lookup_sub_count,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/watch?v=abc123", True),
    ("https://youtube.com/watch?v=abc123", True),
    ("https://m.youtube.com/watch?v=abc123", True),
    ("https://youtu.be/abc123", True),
    ("https://www.youtube.com/channel/UCxxxx", True),
    ("https://www.youtube.com/@SomeHandle", True),
    ("https://reuters.com/article/123", False),
    ("https://bloomberg.com/news/articles/xyz", False),
    ("https://twitter.com/someuser/status/1", False),
    ("https://x.com/someuser/status/1", False),
    ("not a url", False),
])
def test_is_youtube_url(url, expected):
    assert is_youtube_url(url) is expected


@pytest.mark.parametrize("url,kind,value", [
    ("https://www.youtube.com/watch?v=abc123", "video", "abc123"),
    ("https://youtu.be/abc123", "video", "abc123"),
    ("https://youtube.com/watch?v=xyz&t=45s", "video", "xyz"),
    ("https://www.youtube.com/channel/UCfoo", "channel", "UCfoo"),
    ("https://www.youtube.com/@SomeHandle", "handle", "SomeHandle"),
    ("https://www.youtube.com/@SomeHandle/videos", "handle", "SomeHandle"),
])
def test_extract_from_url(url, kind, value):
    assert extract_from_url(url) == (kind, value)


def test_extract_from_url_unknown_shape_returns_none():
    assert extract_from_url("https://www.youtube.com/playlist?list=PLabc") is None
    assert extract_from_url("https://reuters.com/x") is None


@pytest.mark.asyncio
async def test_lookup_sub_count_happy_path():
    def handler(request):
        assert "channels" in request.url.path
        return httpx.Response(200, json=json.loads(
            (FIXTURES / "yt-response-channel-stats.json").read_text()
        ))

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count == 123456


@pytest.mark.asyncio
async def test_lookup_sub_count_hidden_returns_none():
    def handler(request):
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"viewCount": "1"}}]
        })

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count is None


@pytest.mark.asyncio
async def test_lookup_sub_count_404_returns_none():
    def handler(request):
        return httpx.Response(404, text="not found")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        count = await lookup_sub_count(client, "UCfoo", api_key="k")
    assert count is None


@pytest.mark.asyncio
async def test_lookup_channel_id_from_video():
    def handler(request):
        assert "videos" in request.url.path
        return httpx.Response(200, json=json.loads(
            (FIXTURES / "yt-response-video-snippet.json").read_text()
        ))

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        cid = await lookup_channel_id(client, "video", "abc123", api_key="k")
    assert cid == "UCfoo"


@pytest.mark.asyncio
async def test_filter_item_sources_removes_low_sub_yt():
    """Item has 2 sources: a Reuters URL and a sub-500K YouTube URL. YT removed."""
    def handler(request):
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "12000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": [
            "https://reuters.com/article/1",
            "https://youtu.be/abc123",
        ],
        "headline": "H",
        "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is not None
    assert new_item["sources"] == ["https://reuters.com/article/1"]
    assert any("youtu.be/abc123" in line for line in logs)


@pytest.mark.asyncio
async def test_filter_item_sources_drops_item_when_all_sources_fail():
    def handler(request):
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "12000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": ["https://youtu.be/abc123", "https://youtu.be/def456"],
        "headline": "H",
        "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is None
    assert any("dropped" in line for line in logs)


@pytest.mark.asyncio
async def test_filter_item_sources_keeps_high_sub_yt():
    def handler(request):
        if "videos" in request.url.path:
            return httpx.Response(200, json=json.loads(
                (FIXTURES / "yt-response-video-snippet.json").read_text()
            ))
        return httpx.Response(200, json={
            "items": [{"id": "UCfoo", "statistics": {"subscriberCount": "2500000"}}]
        })

    transport = httpx.MockTransport(handler)
    item = {
        "rank": 1,
        "sources": ["https://youtu.be/abc123"],
        "headline": "H", "summary": "S.",
    }
    cache = SubCache()
    async with httpx.AsyncClient(transport=transport) as client:
        new_item, logs = await filter_item_sources(client, item, api_key="k", cache=cache)
    assert new_item is not None
    assert new_item["sources"] == ["https://youtu.be/abc123"]
    assert logs == []  # no removals
