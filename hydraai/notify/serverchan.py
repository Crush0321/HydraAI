"""Server酱 push notification for review alerts."""

import httpx

from hydraai.config import settings


def send_notification(card, contents) -> bool:
    """Send a push notification via Server酱 when content is ready for review.

    Args:
        card: EventCard instance
        contents: List of Content instances

    Returns:
        True if notification sent successfully.
    """
    if not settings.serverchan_key:
        return False

    platforms = ", ".join(c.platform.value for c in contents)
    title = f"🤖 HydraAI 今日内容已就绪"
    body = (
        f"**情报:** {card.title}\n"
        f"**评分:** {card.total_score}/50\n"
        f"**平台:** {platforms}\n\n"
        f"[点击审批](http://your-server-ip:8000/review/{card.id})"
    )

    url = f"https://sctapi.ftqq.com/{settings.serverchan_key}.send"
    resp = httpx.post(url, json={"title": title, "desp": body}, timeout=10)
    return resp.status_code == 200
