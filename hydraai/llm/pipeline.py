"""Full content generation pipeline: select best -> deepen -> split to 3 platforms."""

import json
from typing import Dict, Any, Optional

from sqlalchemy.orm import Session

from hydraai.llm.client import MiMoClient
from hydraai.llm.prompts import (
    SELECT_BEST_PROMPT,
    DEEPEN_CONTENT_PROMPT,
    WECHAT_PROMPT,
    XIAOHONGSHU_PROMPT,
    DOUYIN_PROMPT,
    REVIEW_PROMPT,
)
from hydraai.models import EventCard, Content, CardStatus, ContentPlatform
from hydraai.notify.serverchan import send_notification


class ContentPipeline:
    """Orchestrates the full daily content generation pipeline."""

    def __init__(self, db: Session):
        self.db = db
        self.llm = MiMoClient()

    def run_daily(self) -> Dict[str, Any]:
        """Run the complete daily pipeline."""
        # Step 1: Select the best card
        card = self._select_best()
        if not card:
            return {"status": "no_cards", "message": "No suitable cards for today"}

        card.status = CardStatus.SELECTED
        self.db.commit()

        # Step 2: Deepen the content
        deep_content = self._deepen(card)
        card.status = CardStatus.PROCESSING
        self.db.commit()

        # Step 3: Split into 3 platform contents
        contents = self._split(card, deep_content)

        # Step 4: Self-review each content
        for content in contents:
            self._review_and_polish(content)

        card.status = CardStatus.READY
        self.db.commit()

        # Step 5: Notify user
        send_notification(card, contents)

        return {
            "status": "ready",
            "card_id": card.id,
            "contents": [c.id for c in contents],
        }

    def _select_best(self) -> Optional[EventCard]:
        """Use LLM to select the best event card for today."""
        candidates = (
            self.db.query(EventCard)
            .filter(EventCard.status == CardStatus.SELECTED)
            .order_by(EventCard.total_score.desc())
            .limit(5)
            .all()
        )

        if not candidates:
            # Fallback: pick highest scored pending card
            candidates = (
                self.db.query(EventCard)
                .filter(EventCard.status == CardStatus.PENDING)
                .order_by(EventCard.total_score.desc())
                .limit(5)
                .all()
            )

        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0]

        cards_text = "\n".join(
            f"ID:{c.id} | 分数:{c.total_score} | {c.title}" for c in candidates
        )
        messages = [
            {"role": "user", "content": SELECT_BEST_PROMPT.format(cards_text=cards_text)}
        ]
        result = self.llm.chat_json(messages)
        selected_id = result.get("selected_id", candidates[0].id)

        for c in candidates:
            if c.id == selected_id:
                return c
        return candidates[0]

    def _deepen(self, card: EventCard) -> str:
        """Generate deep content material from the event card."""
        messages = [
            {
                "role": "user",
                "content": DEEPEN_CONTENT_PROMPT.format(
                    title=card.title,
                    summary=card.summary,
                    source_url=card.source_url,
                ),
            }
        ]
        return self.llm.chat(messages, temperature=0.7, max_tokens=8192)

    def _split(self, card: EventCard, deep_content: str) -> list:
        """Generate 3 platform contents from deep material."""
        contents = []

        # Generate all 3 in sequence (could be parallelized with asyncio)
        platforms = [
            (ContentPlatform.WECHAT, WECHAT_PROMPT, 0.7),
            (ContentPlatform.XIAOHONGSHU, XIAOHONGSHU_PROMPT, 0.8),
            (ContentPlatform.DOUYIN, DOUYIN_PROMPT, 0.8),
        ]

        for platform, prompt_template, temp in platforms:
            messages = [
                {"role": "user", "content": prompt_template.format(deep_content=deep_content)}
            ]
            result = self.llm.chat_json(messages, temperature=temp)

            content = Content(
                event_card_id=card.id,
                platform=platform,
                title=result.get("title", ""),
                body=result.get("body", result.get("script", "")),
                extra_data=json.dumps(
                    {k: v for k, v in result.items() if k not in ("title", "body", "script")},
                    ensure_ascii=False,
                ),
                status=CardStatus.READY,
            )
            self.db.add(content)
            contents.append(content)

        self.db.commit()
        return contents

    def _review_and_polish(self, content: Content) -> None:
        """Self-review content quality. Rewrite if below threshold."""
        messages = [
            {
                "role": "user",
                "content": REVIEW_PROMPT.format(
                    platform=content.platform.value,
                    title=content.title,
                    body_preview=content.body[:500],
                ),
            }
        ]
        review = self.llm.chat_json(messages, temperature=0.2)

        if not review.get("pass", True) and review.get("total", 10) < 7:
            # Rewrite once (don't loop forever)
            self._rewrite(content, review.get("issues", ""))

    def _rewrite(self, content: Content, issues: str) -> None:
        """Rewrite content based on review feedback."""
        messages = [
            {
                "role": "user",
                "content": f"请修改以下内容，解决这些问题：{issues}\n\n原文：\n{content.body}",
            }
        ]
        new_body = self.llm.chat(messages, temperature=0.6)
        content.body = new_body

    def regenerate(self, content_id: int, comment: str) -> Dict[str, Any]:
        """Regenerate a specific content based on user feedback."""
        content = self.db.query(Content).filter(Content.id == content_id).first()
        if not content:
            return {"status": "error", "message": "Content not found"}

        content.reviewer_comment = comment

        # Get the original event card for context
        card = (
            self.db.query(EventCard)
            .filter(EventCard.id == content.event_card_id)
            .first()
        )

        messages = [
            {
                "role": "user",
                "content": f"用户对以下内容提出了修改意见，请重新生成。\n\n修改意见：{comment}\n\n原标题：{content.title}\n原内容：{content.body[:2000]}",
            }
        ]
        result = self.llm.chat_json(messages, temperature=0.7)
        content.title = result.get("title", content.title)
        content.body = result.get("body", result.get("script", content.body))
        content.status = CardStatus.READY
        self.db.commit()

        return {"status": "regenerated", "content_id": content_id}
