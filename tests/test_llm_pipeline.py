"""Tests for LLM scorer."""

from hydraai.llm.scorer import EventScorer


def test_scorer_parses_json_response():
    mock_response = {
        "importance": 8,
        "novelty": 7,
        "controversy": 6,
        "monetization": 8,
        "timeliness": 9,
    }
    scorer = EventScorer.__new__(EventScorer)
    scores = scorer._parse_scores(mock_response)
    assert scores["importance"] == 8
    assert scores["total"] == 38
