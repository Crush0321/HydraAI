"""L2 LLM-based event scoring using MiMo."""

from typing import Dict, Any

from sqlalchemy.orm import Session

from hydraai.config import settings
from hydraai.llm.client import MiMoClient
from hydraai.llm.prompts import SCORE_EVENT_PROMPT
from hydraai.models import EventCard, CardStatus


class EventScorer:
    """Scores event cards using MiMo five-dimension evaluation."""

    def __init__(self, db: Session):
        self.db = db
        self.llm = MiMoClient()

    def score_card(self, card: EventCard) -> Dict[str, int]:
        """Score a single event card. Returns dict with dimension scores."""
        messages = [
            {
                "role": "user",
                "content": SCORE_EVENT_PROMPT.format(
                    title=card.title,
                    summary=card.summary,
                    source_name=card.source_name,
                ),
            }
        ]
        raw = self.llm.chat_json(messages, temperature=0.3)
        return self._parse_scores(raw)

    def _parse_scores(self, raw: Dict[str, Any]) -> Dict[str, int]:
        """Parse and validate scores from LLM response."""
        scores = {
            "importance": max(1, min(10, int(raw.get("importance", 5)))),
            "novelty": max(1, min(10, int(raw.get("novelty", 5)))),
            "controversy": max(1, min(10, int(raw.get("controversy", 5)))),
            "monetization": max(1, min(10, int(raw.get("monetization", 5)))),
            "timeliness": max(1, min(10, int(raw.get("timeliness", 5)))),
        }
        scores["total"] = sum(scores.values())
        return scores

    def score_pending_cards(self) -> int:
        """Score all pending event cards. Returns count of scored cards."""
        pending = (
            self.db.query(EventCard)
            .filter(EventCard.status == CardStatus.PENDING)
            .all()
        )
        scored_count = 0
        for card in pending:
            try:
                scores = self.score_card(card)
                card.score_importance = scores["importance"]
                card.score_novelty = scores["novelty"]
                card.score_controversy = scores["controversy"]
                card.score_monetization = scores["monetization"]
                card.score_timeliness = scores["timeliness"]
                card.total_score = scores["total"]

                if scores["total"] >= settings.score_pass_threshold:
                    card.status = CardStatus.SELECTED
                elif scores["total"] >= settings.score_backup_threshold:
                    card.status = CardStatus.PENDING  # stay in backup pool
                else:
                    card.status = CardStatus.ARCHIVED

                scored_count += 1
            except Exception:
                continue  # skip cards that fail scoring

        self.db.commit()
        return scored_count
