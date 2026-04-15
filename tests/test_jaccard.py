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
