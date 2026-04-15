"""Tests for lib/jaccard.py — tokenize, similarity, dedup."""
from lib.jaccard import jaccard, tokenize


def test_tokenize_lowercases_and_splits():
    assert tokenize("BSP Holds Rates") == {"bsp", "holds", "rates"}


def test_tokenize_strips_markdown_bold():
    assert tokenize("**BSP** holds rates at **6.0%**") == {"bsp", "holds", "rates", "6.0"}


def test_tokenize_removes_stopwords():
    # "the" and "at" are stopwords
    assert tokenize("the BSP at 6.0") == {"bsp", "6.0"}


def test_tokenize_drops_length_one():
    assert tokenize("I have a rate cut") == {"rate", "cut", "have"}  # "i", "a" dropped


def test_tokenize_strips_punctuation():
    assert tokenize("BSP, rates: 6.0%!") == {"bsp", "rates", "6.0"}


def test_jaccard_identical_sets():
    a = {"a", "b", "c"}
    assert jaccard(a, a) == 1.0


def test_jaccard_disjoint_sets():
    assert jaccard({"a", "b"}, {"c", "d"}) == 0.0


def test_jaccard_partial_overlap():
    # |intersect| = 1, |union| = 3 → 1/3
    assert abs(jaccard({"a", "b"}, {"a", "c"}) - 1 / 3) < 1e-9


def test_jaccard_empty_returns_zero():
    assert jaccard(set(), set()) == 0.0
    assert jaccard({"a"}, set()) == 0.0


from lib.jaccard import dedup_intraday


def test_dedup_intraday_merges_near_duplicates_and_unions_sources():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates at 6.0%", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-13",
         "headline": "BSP rates pause at 6.0%", "summary": "",
         "sources": ["https://b.com/1", "https://c.com/1"]},
    ]
    kept, logs = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 1  # kept the newer (2026-04-14)
    # Sources union: a + b + c
    assert set(kept[0]["sources"]) == {"https://a.com/1", "https://b.com/1", "https://c.com/1"}
    assert any("merged" in line.lower() for line in logs)


def test_dedup_intraday_prefers_newer_pub_date_over_rank():
    """Item with rank 5 but newer pub_date beats item with rank 1."""
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-10",
         "headline": "BSP rate cut imminent", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 5, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP rate cut imminent today", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 5
    assert kept[0]["published_date"] == "2026-04-14"


def test_dedup_intraday_ties_broken_by_rank():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds 6.0%", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0 bps", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 1
    assert kept[0]["rank"] == 1  # lower rank wins on pub_date tie


def test_dedup_intraday_does_not_merge_across_categories():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Finance", "published_date": "2026-04-14",
         "headline": "BSP holds rates 6.0 reaction", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 2  # different categories, not merged


def test_dedup_intraday_empty_stays_empty():
    kept, logs = dedup_intraday([], threshold=0.2)
    assert kept == []
    assert logs == []


def test_dedup_intraday_no_matches_preserves_all():
    items = [
        {"rank": 1, "category": "Macro", "published_date": "2026-04-14",
         "headline": "Iran oil supply shock", "summary": "",
         "sources": ["https://a.com/1"]},
        {"rank": 2, "category": "Macro", "published_date": "2026-04-14",
         "headline": "Philippine peso devaluation", "summary": "",
         "sources": ["https://b.com/1"]},
    ]
    kept, _ = dedup_intraday(items, threshold=0.2)
    assert len(kept) == 2
