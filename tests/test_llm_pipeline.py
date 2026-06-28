"""Tests for LLM scoring and content pipeline."""

import pytest
from unittest.mock import patch, MagicMock
from hydraai.models import CardStatus


def test_scorer_parses_json_response():
    """Scorer should parse MiMo's JSON response into scores."""
    from hydraai.llm.scorer import EventScorer

    mock_response = {
        "importance": 8,
        "novelty": 7,
        "controversy": 6,
        "monetization": 8,
        "timeliness": 9,
        "reason": "Major AI breakthrough",
    }

    scorer = EventScorer.__new__(EventScorer)
    scores = scorer._parse_scores(mock_response)

    assert scores["importance"] == 8
    assert scores["total"] == 38  # 8+7+6+8+9
