"""GitHub Trending crawler for AI/ML repositories."""

import re
from typing import List, Dict, Any

import httpx

from hydraai.crawlers.base import BaseCrawler

GITHUB_TRENDING_URL = "https://github.com/trending"
GITHUB_API = "https://api.github.com"


class GitHubCrawler(BaseCrawler):
    source_name = "github"

    def fetch_raw(self) -> List[Dict[str, Any]]:
        """Fetch trending repos via GitHub search API (stars in last 7 days)."""
        from datetime import datetime, timedelta

        since = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        params = {
            "q": f"topic:artificial-intelligence OR topic:machine-learning OR topic:llm created:>{since}",
            "sort": "stars",
            "order": "desc",
            "per_page": 30,
        }
        headers = {"Accept": "application/vnd.github.v3+json"}

        resp = httpx.get(
            f"{GITHUB_API}/search/repositories",
            params=params,
            headers=headers,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()

        items = []
        for repo in data.get("items", []):
            name = repo["full_name"]
            desc = repo.get("description", "") or ""
            stars = repo.get("stargazers_count", 0)
            items.append({
                "title": f"🔥 {name} — {desc[:100]}",
                "summary": f"⭐ {stars} stars | Language: {repo.get('language', 'N/A')} | {desc}",
                "url": repo["html_url"],
                "raw_content": f"{name}\n{desc}\nStars: {stars}\nTopics: {repo.get('topics', [])}",
            })
        return items
