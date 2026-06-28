"""Tests for crawlers."""

import pytest

from hydraai.crawlers.base import BaseCrawler


def test_base_crawler_is_abstract():
    """BaseCrawler should not be instantiated directly."""
    with pytest.raises(TypeError):
        BaseCrawler(None)


def test_simhash_dedup():
    """Same content should produce same hash."""
    from hydraai.filters.l1_filter import compute_hash

    h1 = compute_hash("OpenAI releases GPT-5 with breakthrough capabilities")
    h2 = compute_hash("OpenAI releases GPT-5 with breakthrough capabilities")
    h3 = compute_hash("Google announces Gemini 2.0 Ultra model")
    assert h1 == h2
    assert h1 != h3


def test_github_crawler_class():
    """GitHubCrawler should be a BaseCrawler subclass."""
    from hydraai.crawlers.github import GitHubCrawler
    assert issubclass(GitHubCrawler, BaseCrawler)
    assert GitHubCrawler.source_name == "github"


def test_producthunt_crawler_class():
    """ProductHuntCrawler should be a BaseCrawler subclass."""
    from hydraai.crawlers.producthunt import ProductHuntCrawler
    assert issubclass(ProductHuntCrawler, BaseCrawler)
    assert ProductHuntCrawler.source_name == "producthunt"
