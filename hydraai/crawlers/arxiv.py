"""arXiv API crawler for AI/ML papers."""

import xml.etree.ElementTree as ET
from typing import Any, Dict, List

import httpx

from hydraai.crawlers.base import BaseCrawler

ARXIV_API = "https://export.arxiv.org/api/query"
AI_CATEGORIES = ["cs.AI", "cs.CL", "cs.CV", "cs.LG", "cs.MA"]


class ArxivCrawler(BaseCrawler):
    source_name = "arxiv"

    def fetch_raw(self) -> List[Dict[str, Any]]:
        cat_query = " OR ".join(f"cat:{c}" for c in AI_CATEGORIES)
        params = {
            "search_query": cat_query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": 50,
        }
        resp = httpx.get(ARXIV_API, params=params, timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return self._parse_atom(resp.text)

    def _parse_atom(self, xml_text: str) -> List[Dict[str, Any]]:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(xml_text)
        items = []
        for entry in root.findall("atom:entry", ns):
            title = entry.find("atom:title", ns).text.strip().replace("\n", " ")
            summary = entry.find("atom:summary", ns).text.strip().replace("\n", " ")
            link = entry.find("atom:id", ns).text.strip()
            items.append(
                {
                    "title": title,
                    "summary": summary,
                    "url": link,
                    "raw_content": f"{title}\n\n{summary}",
                }
            )
        return items
