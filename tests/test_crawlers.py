"""Tests for crawlers."""

import pytest
from hydraai.crawlers.base import BaseCrawler


def test_base_crawler_is_abstract():
    with pytest.raises(TypeError):
        BaseCrawler()


def test_github_crawler_class():
    from hydraai.crawlers.github import GitHubCrawler
    assert issubclass(GitHubCrawler, BaseCrawler)
    assert GitHubCrawler.source_name == "github"


def test_producthunt_crawler_class():
    from hydraai.crawlers.producthunt import ProductHuntCrawler
    assert issubclass(ProductHuntCrawler, BaseCrawler)
    assert ProductHuntCrawler.source_name == "producthunt"
