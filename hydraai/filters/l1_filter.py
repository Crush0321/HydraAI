"""L1 filter stub — keyword scoring and source weighting.

This is a minimal placeholder so that crawlers can import and run.
Task 4 will replace this with the full implementation.
"""

import hashlib


def compute_hash(content: str) -> str:
    """Compute a deterministic SHA-256 hex digest for dedup."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class L1Filter:
    """Stub L1 filter that returns default scores."""

    SOURCE_WEIGHTS: dict[str, float] = {
        "arxiv": 1.0,
        "hackernews": 0.8,
        "twitter": 0.6,
    }

    def score_keywords(self, text: str) -> float:
        """Stub: always returns 0.0.  Task 4 will implement real scoring."""
        return 0.0

    def get_source_weight(self, source_name: str) -> float:
        """Return weight for a known source, default 0.5."""
        return self.SOURCE_WEIGHTS.get(source_name, 0.5)
