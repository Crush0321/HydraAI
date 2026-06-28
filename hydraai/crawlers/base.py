"""Base crawler class with shared dedup and persistence logic."""

import abc
from typing import Any, Dict, List

from hydraai.filters.l1_filter import L1Filter, compute_hash
from hydraai.storage import add_card, card_exists


class BaseCrawler(abc.ABC):
    """Abstract base for all crawlers."""

    source_name: str = "unknown"

    def __init__(self):
        self.l1_filter = L1Filter()

    @abc.abstractmethod
    def fetch_raw(self) -> List[Dict[str, Any]]:
        """Fetch raw items from the source."""
        ...

    def run(self) -> int:
        """Fetch -> filter -> persist. Returns number of new cards created."""
        raw_items = self.fetch_raw()
        new_count = 0
        for item in raw_items:
            content_hash = compute_hash(item.get("raw_content", item["title"]))
            if card_exists(content_hash):
                continue

            keyword_score = self.l1_filter.score_keywords(
                item["title"] + " " + item.get("summary", "")
            )
            source_weight = self.l1_filter.get_source_weight(self.source_name)

            add_card({
                "title": item["title"],
                "summary": item.get("summary", ""),
                "source_url": item["url"],
                "source_name": self.source_name,
                "raw_content": item.get("raw_content", ""),
                "content_hash": content_hash,
                "keyword_score": keyword_score,
                "source_weight": source_weight,
                "total_score": 0,
            })
            new_count += 1

        return new_count
