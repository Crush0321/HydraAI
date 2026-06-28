"""WeChat Official Account API publisher."""

import json
from typing import Optional

import httpx

from hydraai.config import settings

WECHAT_TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"
WECHAT_PUBLISH_URL = "https://api.weixin.qq.com/cgi-bin/freepublish/submit"
WECHAT_DRAFT_URL = "https://api.weixin.qq.com/cgi-bin/draft/add"
WECHAT_MATERIAL_URL = "https://api.weixin.qq.com/cgi-bin/material/add_news"


class WeChatPublisher:
    """Publishes content to WeChat Official Account via API."""

    def __init__(self):
        self.app_id = settings.wechat_app_id
        self.app_secret = settings.wechat_app_secret
        self._access_token: Optional[str] = None

    def _get_access_token(self) -> str:
        """Get or refresh WeChat access token."""
        if self._access_token:
            return self._access_token

        resp = httpx.get(
            WECHAT_TOKEN_URL,
            params={
                "grant_type": "client_credential",
                "appid": self.app_id,
                "secret": self.app_secret,
            },
            timeout=10,
        )
        data = resp.json()
        self._access_token = data["access_token"]
        return self._access_token

    def publish_article(self, title: str, body: str, author: str = "HydraAI") -> dict:
        """Publish an article to WeChat Official Account.

        Steps: create draft -> publish draft.
        """
        token = self._get_access_token()

        # Step 1: Add to draft (草稿箱)
        draft_resp = httpx.post(
            f"{WECHAT_DRAFT_URL}?access_token={token}",
            json={
                "articles": [
                    {
                        "title": title,
                        "author": author,
                        "content": body,
                        "need_open_comment": 1,
                        "only_fans_can_comment": 0,
                    }
                ]
            },
            timeout=30,
        )
        draft_data = draft_resp.json()

        if "media_id" not in draft_data:
            return {"status": "error", "message": draft_data.get("errmsg", "Unknown error")}

        media_id = draft_data["media_id"]

        # Step 2: Publish from draft
        publish_resp = httpx.post(
            f"{WECHAT_PUBLISH_URL}?access_token={token}",
            json={"media_id": media_id},
            timeout=30,
        )
        publish_data = publish_resp.json()

        return {
            "status": "published" if publish_data.get("errcode", 0) == 0 else "error",
            "publish_id": publish_data.get("publish_id"),
            "media_id": media_id,
        }
