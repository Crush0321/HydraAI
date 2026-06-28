"""Tests for L1 filter."""

from hydraai.filters.l1_filter import L1Filter, compute_hash


def test_keyword_score_high_for_ai_content():
    f = L1Filter()
    score = f.score_keywords("OpenAI releases GPT-5 with new reasoning capabilities")
    assert score > 0.5


def test_keyword_score_low_for_unrelated():
    f = L1Filter()
    score = f.score_keywords("Local restaurant opens new location downtown")
    assert score < 0.2


def test_source_weight_arxiv():
    f = L1Filter()
    assert f.get_source_weight("arxiv") == 1.0


def test_source_weight_unknown():
    f = L1Filter()
    assert f.get_source_weight("unknown_source") == 0.3


def test_compute_hash_deterministic():
    h1 = compute_hash("hello world")
    h2 = compute_hash("hello world")
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 hex
