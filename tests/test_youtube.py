"""Tests for lib/youtube.py — URL detection, channel resolution, sub-count filter."""
import pytest

from lib.youtube import extract_from_url, is_youtube_url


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
