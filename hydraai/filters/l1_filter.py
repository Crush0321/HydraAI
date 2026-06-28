"""L1 rule-based filter: keyword matching, source weighting, content hashing."""

import hashlib
import re
from typing import List


# AI/ML core keywords with weights
AI_KEYWORDS = {
    # Models & Architectures
    "llm": 3, "large language model": 3, "gpt": 3, "gpt-4": 4, "gpt-5": 5,
    "claude": 3, "gemini": 3, "llama": 3, "mistral": 3, "mimo": 3,
    "transformer": 2, "attention mechanism": 2, "diffusion model": 2,
    # Capabilities
    "reasoning": 2, "multimodal": 2, "vision": 1, "code generation": 2,
    "agent": 2, "rag": 2, "fine-tuning": 2, "rlhf": 2, "alignment": 2,
    "benchmark": 1, "state-of-the-art": 2, "breakthrough": 3,
    # Companies
    "openai": 3, "anthropic": 3, "google deepmind": 3, "meta ai": 2,
    "microsoft": 2, "nvidia": 2, "xai": 2, "mistral ai": 2,
    # Topics
    "artificial intelligence": 2, "machine learning": 2, "deep learning": 2,
    "neural network": 1, "ai model": 2, "foundation model": 2,
    "open source": 1, "api": 1, "token": 1, "parameter": 1,
    "training": 1, "inference": 1, "deployment": 1,
    # Chinese keywords
    "大模型": 3, "人工智能": 2, "深度学习": 2, "机器学习": 2,
    "开源": 1, "推理": 2, "训练": 1, "对齐": 2,
}

SOURCE_WEIGHTS = {
    "arxiv": 1.0,
    "github": 0.9,
    "producthunt": 0.8,
    "huggingface": 0.9,
    "twitter": 0.7,
    "reddit": 0.6,
    "techcrunch": 0.8,
    "36kr": 0.7,
}

# Minimum keyword score to pass L1
KEYWORD_THRESHOLD = 0.3


def compute_hash(content: str) -> str:
    """Compute SHA-256 hash of content for dedup."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class L1Filter:
    """Rule-based fast filter for raw crawled items."""

    def score_keywords(self, text: str) -> float:
        """Score text based on AI keyword matches. Returns 0.0-1.0."""
        text_lower = text.lower()
        total_weight = 0
        matched_weight = 0

        for keyword, weight in AI_KEYWORDS.items():
            total_weight += weight
            if keyword.lower() in text_lower:
                matched_weight += weight

        if total_weight == 0:
            return 0.0
        return min(matched_weight / 10.0, 1.0)  # normalize, cap at 1.0

    def get_source_weight(self, source_name: str) -> float:
        """Get credibility weight for a source. Default 0.3 for unknown."""
        return SOURCE_WEIGHTS.get(source_name, 0.3)

    def should_keep(self, text: str, source_name: str) -> bool:
        """Quick check: does this item pass L1 threshold?"""
        kw_score = self.score_keywords(text)
        return kw_score >= KEYWORD_THRESHOLD
