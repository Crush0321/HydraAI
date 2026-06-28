"""Base crawler class with shared dedup and persistence logic."""

import abc
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from hydraai.filters.l1_filter import L1Filter, compute_hash
from hydraai.models import CardStatus, EventCard


class BaseCrawler(abc.ABC):
    """Abstract base for all crawlers."""

    source_name: str = "unknown"

    def __init__(self, db: Session):
        self.db = db
        self.l1_filter = L1Filter()

    @abc.abstractmethod
    def fetch_raw(self) -> List[Dict[str, Any]]:
        """Fetch raw items from the source. Returns list of dicts with
        at least: title, summary, url, raw_content."""
        ...

    def run(self) -> int:
        """Fetch -> filter -> persist. Returns number of new cards created."""
        raw_items = self.fetch_raw()
        new_count = 0
        for item in raw_items:
            content_hash = compute_hash(item.get("raw_content", item["title"]))
            # Dedup by hash
            existing = (
                self.db.query(EventCard)
                .filter(EventCard.content_hash == content_hash)
                .first()
            )
            if existing:
                continue

            # L1 filter scoring
            keyword_score = self.l1_filter.score_keywords(
                item["title"] + " " + item.get("summary", "")
            )
            source_weight = self.l1_filter.get_source_weight(self.source_name)

            card = EventCard(
                title=item["title"],
                summary=item.get("summary", ""),
                source_url=item["url"],
                source_name=self.source_name,
                raw_content=item.get("raw_content", ""),
                content_hash=content_hash,
                keyword_score=keyword_score,
                source_weight=source_weight,
                status=CardStatus.PENDING,
            )
            self.db.add(card)
            new_count += 1

        self.db.commit()
        return new_count
