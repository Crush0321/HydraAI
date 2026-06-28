"""Content generation pipeline: select best -> deepen -> split to 3 platforms."""

from typing import Any, Dict, Optional

from hydraai.llm.client import MiMoClient
from hydraai.llm.prompts import (
    DEEPEN_CONTENT_PROMPT,
    DOUYIN_PROMPT,
    REVIEW_PROMPT,
    SELECT_BEST_PROMPT,
    WECHAT_PROMPT,
    XIAOHONGSHU_PROMPT,
)
from hydraai.storage import (
    add_content,
    get_cards_by_status,
    get_contents_by_card,
    update_card,
    update_content,
)


class ContentPipeline:
    """Orchestrates the daily content generation pipeline."""

    def __init__(self):
        self.llm = MiMoClient()

    def run_daily(self) -> Dict[str, Any]:
        """Run the complete daily pipeline."""
        # Step 1: Select the best card
        card = self._select_best()
        if not card:
            return {"status": "no_cards", "message": "No suitable cards for today"}

        update_card(card["id"], {"status": "selected"})

        # Step 2: Deepen the content
        deep_content = self._deepen(card)
        update_card(card["id"], {"status": "processing"})

        # Step 3: Split into 3 platform contents
        contents = self._split(card, deep_content)

        # Step 4: Self-review each content
        for content in contents:
            self._review_and_polish(content)

        update_card(card["id"], {"status": "ready"})

        return {
            "status": "ready",
            "card_id": card["id"],
            "contents": [c["id"] for c in contents],
        }

    def _select_best(self) -> Optional[Dict[str, Any]]:
        """Pick the highest-scored card."""
        candidates = get_cards_by_status("selected")
        if not candidates:
            candidates = get_cards_by_status("pending")

        if not candidates:
            return None

        # Sort by total_score descending
        candidates.sort(key=lambda c: c.get("total_score", 0), reverse=True)
        candidates = candidates[:5]

        if len(candidates) == 1:
            return candidates[0]

        cards_text = "\n".join(
            f"ID:{c['id']} | 分数:{c.get('total_score', 0)} | {c['title']}"
            for c in candidates
        )
        messages = [
            {"role": "user", "content": SELECT_BEST_PROMPT.format(cards_text=cards_text)}
        ]
        result = self.llm.chat_json(messages)
        selected_id = result.get("selected_id", candidates[0]["id"])

        for c in candidates:
            if c["id"] == selected_id:
                return c
        return candidates[0]

    def _deepen(self, card: Dict[str, Any]) -> str:
        """Generate deep content material from the event card."""
        messages = [
            {
                "role": "user",
                "content": DEEPEN_CONTENT_PROMPT.format(
                    title=card["title"],
                    summary=card.get("summary", ""),
                    source_url=card.get("source_url", ""),
                ),
            }
        ]
        return self.llm.chat(messages, temperature=0.7, max_tokens=8192)

    def _split(self, card: Dict[str, Any], deep_content: str) -> list:
        """Generate 3 platform contents from deep material."""
        contents = []
        platforms = [
            ("wechat", WECHAT_PROMPT, 0.7),
            ("xiaohongshu", XIAOHONGSHU_PROMPT, 0.8),
            ("douyin", DOUYIN_PROMPT, 0.8),
        ]

        for platform, prompt_template, temp in platforms:
            messages = [
                {"role": "user", "content": prompt_template.format(deep_content=deep_content)}
            ]
            result = self.llm.chat_json(messages, temperature=temp)

            content = add_content({
                "card_id": card["id"],
                "platform": platform,
                "title": result.get("title", ""),
                "body": result.get("body", result.get("script", "")),
                "tags": result.get("tags", []),
                "cards": result.get("cards", []),
                "hook": result.get("hook", ""),
            })
            contents.append(content)

        return contents

    def _review_and_polish(self, content: Dict[str, Any]) -> None:
        """Self-review content quality."""
        messages = [
            {
                "role": "user",
                "content": REVIEW_PROMPT.format(
                    platform=content["platform"],
                    title=content["title"],
                    body_preview=content["body"][:500],
                ),
            }
        ]
        review = self.llm.chat_json(messages, temperature=0.2)

        if not review.get("pass", True) and review.get("total", 10) < 7:
            self._rewrite(content, review.get("issues", ""))

    def _rewrite(self, content: Dict[str, Any], issues: str) -> None:
        """Rewrite content based on review feedback."""
        messages = [
            {
                "role": "user",
                "content": f"请修改以下内容，解决这些问题：{issues}\n\n原文：\n{content['body']}",
            }
        ]
        new_body = self.llm.chat(messages, temperature=0.6)
        update_content(content["id"], {"body": new_body})

    def regenerate(self, content_id: str, comment: str) -> Dict[str, Any]:
        """Regenerate a specific content based on user feedback."""
        content = get_contents_by_card("")  # load all
        from hydraai.storage import get_content
        content = get_content(content_id)
        if not content:
            return {"status": "error", "message": "Content not found"}

        messages = [
            {
                "role": "user",
                "content": f"用户修改意见：{comment}\n\n原标题：{content['title']}\n原内容：{content['body'][:2000]}",
            }
        ]
        result = self.llm.chat_json(messages, temperature=0.7)
        update_content(content_id, {
            "title": result.get("title", content["title"]),
            "body": result.get("body", result.get("script", content["body"])),
            "status": "ready",
        })
        return {"status": "regenerated", "content_id": content_id}
