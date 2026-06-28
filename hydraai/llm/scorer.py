"""L2 LLM-based event scoring using MiMo."""

from typing import Any, Dict

from hydraai.config import settings
from hydraai.llm.client import MiMoClient
from hydraai.llm.prompts import SCORE_EVENT_PROMPT
from hydraai.storage import get_cards_by_status, update_card


class EventScorer:
    """Scores event cards using MiMo five-dimension evaluation."""

    def __init__(self):
        self.llm = MiMoClient()

    def score_card(self, card: Dict[str, Any]) -> Dict[str, int]:
        """Score a single event card."""
        messages = [
            {
                "role": "user",
                "content": SCORE_EVENT_PROMPT.format(
                    title=card["title"],
                    summary=card.get("summary", ""),
                    source_name=card.get("source_name", ""),
                ),
            }
        ]
        raw = self.llm.chat_json(messages, temperature=0.3)
        return self._parse_scores(raw)

    def _parse_scores(self, raw: Dict[str, Any]) -> Dict[str, int]:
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
        """Score all pending event cards."""
        pending = get_cards_by_status("pending")
        scored_count = 0
        for card in pending:
            try:
                scores = self.score_card(card)
                updates = {
                    "score_importance": scores["importance"],
                    "score_novelty": scores["novelty"],
                    "score_controversy": scores["controversy"],
                    "score_monetization": scores["monetization"],
                    "score_timeliness": scores["timeliness"],
                    "total_score": scores["total"],
                }
                if scores["total"] >= settings.score_pass_threshold:
                    updates["status"] = "selected"
                elif scores["total"] >= settings.score_backup_threshold:
                    updates["status"] = "pending"
                else:
                    updates["status"] = "archived"

                update_card(card["id"], updates)
                scored_count += 1
            except Exception:
                continue

        return scored_count
