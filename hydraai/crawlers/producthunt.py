"""Product Hunt crawler for AI product launches."""

import re
from typing import List, Dict, Any

import httpx

from hydraai.crawlers.base import BaseCrawler

# Product Hunt's public RSS feed (no API key needed for MVP)
PH_RSS_URL = "https://www.producthunt.com/feed"


class ProductHuntCrawler(BaseCrawler):
    source_name = "producthunt"

    def fetch_raw(self) -> List[Dict[str, Any]]:
        """Fetch recent AI-related Product Hunt launches via RSS."""
        resp = httpx.get(PH_RSS_URL, timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return self._parse_rss(resp.text)

    def _parse_rss(self, xml_text: str) -> List[Dict[str, Any]]:
        """Parse RSS XML and filter for AI-related items."""
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)
        items = []
        ai_keywords = re.compile(
            r"ai|artificial intelligence|machine learning|llm|gpt|agent|"
            r"chatbot|copilot|automation|智能|大模型|人工智能",
            re.IGNORECASE,
        )

        for item in root.findall(".//item"):
            title = item.find("title").text or ""
            desc = item.find("description").text or ""
            link = item.find("link").text or ""

            # Filter: only AI-related products
            if not ai_keywords.search(title + desc):
                continue

            # Strip HTML tags from description
            clean_desc = re.sub(r"<[^>]+>", "", desc)[:500]

            items.append({
                "title": f"🚀 {title}",
                "summary": clean_desc,
                "url": link,
                "raw_content": f"{title}\n{clean_desc}",
            })
        return items
