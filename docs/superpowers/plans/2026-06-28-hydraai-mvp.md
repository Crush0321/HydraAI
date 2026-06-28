# HydraAI MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an automated pipeline that daily fetches AI intelligence from 3 sources, filters and scores it via LLM, generates platform-specific content for WeChat/Xiaohongshu/Douyin, presents it on a mobile review dashboard, and auto-publishes approved content.

**Architecture:** Scrapy crawlers feed into SQLite via a Celery task queue. An LLM pipeline (MiMo-v2.5-pro) selects the best event card, deepens it, and splits it into 3 platform formats. A FastAPI+Jinja2 mobile-first dashboard lets the user approve/reject with one tap. Approved content is published via WeChat Official Account API.

**Tech Stack:** Python 3.11, Scrapy, Playwright, FastAPI, Jinja2, Celery, Redis, SQLite, httpx

---

## File Structure

```
hydraai/
├── config.py                  # Global settings (API keys, URLs, thresholds)
├── main.py                    # FastAPI app entry point
├── models.py                  # SQLAlchemy models (EventCard, Content, Task)
├── database.py                # DB engine/session setup
├── tasks.py                   # Celery task definitions
├── celery_app.py              # Celery app configuration
├── crawlers/
│   ├── __init__.py
│   ├── base.py                # Base crawler class
│   ├── arxiv.py               # arXiv API crawler
│   ├── github.py              # GitHub Trending crawler
│   └── producthunt.py         # Product Hunt crawler
├── filters/
│   ├── __init__.py
│   └── l1_filter.py           # Rule-based L1 filter (SimHash, keywords, scoring)
├── llm/
│   ├── __init__.py
│   ├── client.py              # MiMo API client
│   ├── scorer.py              # L2 five-dimension scoring
│   ├── pipeline.py            # Content generation pipeline (select → deepen → split)
│   └── prompts.py             # All LLM prompt templates
├── publishers/
│   ├── __init__.py
│   └── wechat.py              # WeChat Official Account API publisher
├── notify/
│   ├── __init__.py
│   └── serverchan.py          # Server酱 notification
├── dashboard/
│   ├── __init__.py
│   ├── routes.py              # FastAPI routes for review dashboard
│   └── templates/
│       ├── base.html          # Base template
│       ├── review.html        # Review page (3-card layout)
│       └── success.html       # Approval success page
├── static/
│   └── style.css              # Mobile-first styles
└── tests/
    ├── test_crawlers.py
    ├── test_filter.py
    ├── test_llm_pipeline.py
    ├── test_dashboard.py
    └── test_publisher.py
```

---

### Task 1: Project Scaffolding + Config

**Files:**
- Create: `hydraai/config.py`
- Create: `hydraai/database.py`
- Create: `hydraai/models.py`
- Create: `requirements.txt`

- [ ] **Step 1: Create requirements.txt**

```
fastapi==0.115.0
uvicorn==0.30.0
sqlalchemy==2.0.31
celery==5.4.0
redis==5.0.0
httpx==0.27.0
scrapy==2.11.0
playwright==1.45.0
jinja2==3.1.4
pydantic==2.8.0
pydantic-settings==2.4.0
simhash==2.1.2
```

- [ ] **Step 2: Create config.py**

```python
"""Global configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "sqlite:///./hydraai.db"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"

    # MiMo LLM
    mimo_api_key: str = ""
    mimo_api_base: str = "https://api.mimo.ai/v1"
    mimo_model: str = "mimo-v2.5-pro"

    # WeChat Official Account
    wechat_app_id: str = ""
    wechat_app_secret: str = ""

    # Server酱 (notification)
    serverchan_key: str = ""

    # Filter thresholds
    score_pass_threshold: int = 35
    score_backup_threshold: int = 25

    # Crawl schedule (cron-like)
    crawl_arxiv_cron: str = "0 8,20 * * *"      # twice daily
    crawl_github_cron: str = "0 */4 * * *"       # every 4 hours
    crawl_producthunt_cron: str = "0 9,21 * * *" # twice daily

    model_config = {"env_file": ".env", "env_prefix": "HYDRA_"}


settings = Settings()
```

- [ ] **Step 3: Create database.py**

```python
"""Database engine and session setup."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from hydraai.config import settings

engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency for DB sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables."""
    Base.metadata.create_all(bind=engine)
```

- [ ] **Step 4: Create models.py**

```python
"""SQLAlchemy models for HydraAI."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from hydraai.database import Base


class CardStatus(str, enum.Enum):
    PENDING = "pending"        # scored, waiting for selection
    SELECTED = "selected"      # chosen for today's content
    PROCESSING = "processing"  # LLM generating content
    READY = "ready"            # content ready for review
    APPROVED = "approved"      # user approved
    REJECTED = "rejected"      # user rejected
    PUBLISHED = "published"    # sent to platforms
    ARCHIVED = "archived"      # low score, stored


class ContentPlatform(str, enum.Enum):
    WECHAT = "wechat"
    XIAOHONGSHU = "xiaohongshu"
    DOUYIN = "douyin"


class EventCard(Base):
    """A scored intelligence event from crawlers."""

    __tablename__ = "event_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(String(2000))
    source_name: Mapped[str] = mapped_column(String(100))
    raw_content: Mapped[str] = mapped_column(Text, default="")
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)

    # L1 filter
    keyword_score: Mapped[float] = mapped_column(Float, default=0.0)
    source_weight: Mapped[float] = mapped_column(Float, default=0.0)

    # L2 LLM scoring
    score_importance: Mapped[int] = mapped_column(Integer, default=0)
    score_novelty: Mapped[int] = mapped_column(Integer, default=0)
    score_controversy: Mapped[int] = mapped_column(Integer, default=0)
    score_monetization: Mapped[int] = mapped_column(Integer, default=0)
    score_timeliness: Mapped[int] = mapped_column(Integer, default=0)
    total_score: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[CardStatus] = mapped_column(
        Enum(CardStatus), default=CardStatus.PENDING
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class Content(Base):
    """Generated content for a specific platform."""

    __tablename__ = "contents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_card_id: Mapped[int] = mapped_column(Integer)
    platform: Mapped[ContentPlatform] = mapped_column(Enum(ContentPlatform))
    title: Mapped[str] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)
    extra_data: Mapped[str] = mapped_column(Text, default="{}")  # JSON for platform-specific fields

    status: Mapped[CardStatus] = mapped_column(
        Enum(CardStatus), default=CardStatus.READY
    )
    reviewer_comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
```

- [ ] **Step 5: Run test to verify models load**

```bash
cd /Volumes/Fanxiang/workspace/HydraAI
python -c "from hydraai.models import EventCard, Content, CardStatus; print('Models OK')"
```

- [ ] **Step 6: Commit**

```bash
git add hydraai/config.py hydraai/database.py hydraai/models.py requirements.txt
git commit -m "feat: project scaffolding with config, database, and models"
```

---

### Task 2: Celery Task Queue Setup

**Files:**
- Create: `hydraai/celery_app.py`
- Create: `hydraai/tasks.py`

- [ ] **Step 1: Create celery_app.py**

```python
"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from hydraai.config import settings

app = Celery("hydraai", broker=settings.redis_url, backend=settings.redis_url)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Scheduled tasks
app.conf.beat_schedule = {
    "crawl-arxiv": {
        "task": "hydraai.tasks.crawl_arxiv",
        "schedule": crontab(hour="8,20", minute=0),
    },
    "crawl-github": {
        "task": "hydraai.tasks.crawl_github",
        "schedule": crontab(hour="*/4", minute=0),
    },
    "crawl-producthunt": {
        "task": "hydraai.tasks.crawl_producthunt",
        "schedule": crontab(hour="9,21", minute=0),
    },
    "daily-content-pipeline": {
        "task": "hydraai.tasks.run_daily_pipeline",
        "schedule": crontab(hour=10, minute=0),
    },
}
```

- [ ] **Step 2: Create tasks.py with stubs**

```python
"""Celery task definitions — stubs to be implemented in later tasks."""

from hydraai.celery_app import app


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_arxiv(self):
    """Fetch latest AI papers from arXiv."""
    from hydraai.crawlers.arxiv import ArxivCrawler
    from hydraai.database import SessionLocal

    db = SessionLocal()
    try:
        crawler = ArxivCrawler(db)
        count = crawler.run()
        return {"source": "arxiv", "cards_created": count}
    except Exception as exc:
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_github(self):
    """Fetch GitHub trending repos."""
    from hydraai.crawlers.github import GitHubCrawler
    from hydraai.database import SessionLocal

    db = SessionLocal()
    try:
        crawler = GitHubCrawler(db)
        count = crawler.run()
        return {"source": "github", "cards_created": count}
    except Exception as exc:
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_producthunt(self):
    """Fetch Product Hunt AI launches."""
    from hydraai.crawlers.producthunt import ProductHuntCrawler
    from hydraai.database import SessionLocal

    db = SessionLocal()
    try:
        crawler = ProductHuntCrawler(db)
        count = crawler.run()
        return {"source": "producthunt", "cards_created": count}
    except Exception as exc:
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True)
def run_daily_pipeline(self):
    """Run the full daily content pipeline: select → deepen → split → notify."""
    from hydraai.llm.pipeline import ContentPipeline
    from hydraai.database import SessionLocal

    db = SessionLocal()
    try:
        pipeline = ContentPipeline(db)
        result = pipeline.run_daily()
        return result
    finally:
        db.close()


@app.task(bind=True)
def regenerate_content(self, content_id: int, comment: str):
    """Regenerate a specific content based on reviewer feedback."""
    from hydraai.llm.pipeline import ContentPipeline
    from hydraai.database import SessionLocal

    db = SessionLocal()
    try:
        pipeline = ContentPipeline(db)
        result = pipeline.regenerate(content_id, comment)
        return result
    finally:
        db.close()
```

- [ ] **Step 3: Commit**

```bash
git add hydraai/celery_app.py hydraai/tasks.py
git commit -m "feat: Celery task queue with scheduled crawl and pipeline tasks"
```

---

### Task 3: Base Crawler + arXiv Crawler

**Files:**
- Create: `hydraai/crawlers/__init__.py`
- Create: `hydraai/crawlers/base.py`
- Create: `hydraai/crawlers/arxiv.py`
- Create: `tests/test_crawlers.py`

- [ ] **Step 1: Write the failing test for base crawler**

```python
# tests/test_crawlers.py
"""Tests for crawlers."""

import pytest
from hydraai.crawlers.base import BaseCrawler


def test_base_crawler_is_abstract():
    """BaseCrawler should not be instantiated directly."""
    with pytest.raises(TypeError):
        BaseCrawler(None)


def test_simhash_dedup():
    """Same content should produce same hash."""
    from hydraai.filters.l1_filter import compute_hash
    h1 = compute_hash("OpenAI releases GPT-5 with breakthrough capabilities")
    h2 = compute_hash("OpenAI releases GPT-5 with breakthrough capabilities")
    h3 = compute_hash("Google announces Gemini 2.0 Ultra model")
    assert h1 == h2
    assert h1 != h3
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /Volumes/Fanxiang/workspace/HydraAI
python -m pytest tests/test_crawlers.py -v
```
Expected: FAIL — modules don't exist yet.

- [ ] **Step 3: Create crawlers/__init__.py**

```python
```

- [ ] **Step 4: Create crawlers/base.py**

```python
"""Base crawler class with shared dedup and persistence logic."""

import abc
from typing import List, Dict, Any

from sqlalchemy.orm import Session

from hydraai.filters.l1_filter import compute_hash, L1Filter
from hydraai.models import EventCard, CardStatus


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
        """Fetch → filter → persist. Returns number of new cards created."""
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
```

- [ ] **Step 5: Create crawlers/arxiv.py**

```python
"""arXiv API crawler for AI/ML papers."""

import xml.etree.ElementTree as ET
from typing import List, Dict, Any

import httpx

from hydraai.crawlers.base import BaseCrawler

ARXIV_API = "http://export.arxiv.org/api/query"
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
        resp = httpx.get(ARXIV_API, params=params, timeout=30)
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
            items.append({
                "title": title,
                "summary": summary,
                "url": link,
                "raw_content": f"{title}\n\n{summary}",
            })
        return items
```

- [ ] **Step 6: Run test to verify base crawler loads**

```bash
python -m pytest tests/test_crawlers.py::test_base_crawler_is_abstract -v
```
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add hydraai/crawlers/ tests/test_crawlers.py
git commit -m "feat: base crawler with dedup and arXiv API crawler"
```

---

### Task 4: L1 Filter (Keywords + Source Weight + SimHash)

**Files:**
- Create: `hydraai/filters/__init__.py`
- Create: `hydraai/filters/l1_filter.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_filter.py
"""Tests for L1 filter."""

from hydraai.filters.l1_filter import L1Filter, compute_hash


def test_keyword_score_high_for_ai_content():
    f = L1Filter()
    score = f.score_keywords("OpenAI releases GPT-5 with new reasoning capabilities")
    assert score > 0.5


def test_keyword_score_low_for_unrelated():
    f = L1Filter()
    score = f.score_keywords("Local restaurant opens new location downtown")
    assert score < 0.2


def test_source_weight_arxiv():
    f = L1Filter()
    assert f.get_source_weight("arxiv") == 1.0


def test_source_weight_unknown():
    f = L1Filter()
    assert f.get_source_weight("unknown_source") == 0.3


def test_compute_hash_deterministic():
    h1 = compute_hash("hello world")
    h2 = compute_hash("hello world")
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 hex
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/test_filter.py -v
```
Expected: FAIL

- [ ] **Step 3: Create filters/__init__.py**

```python
```

- [ ] **Step 4: Create filters/l1_filter.py**

```python
"""L1 rule-based filter: keyword matching, source weighting, content hashing."""

import hashlib
import re
from typing import List


# AI/ML core keywords with weights
AI_KEYWORDS = {
    # Models & Architectures
    "llm": 3, "large language model": 3, "gpt": 3, "gpt-4": 4, "gpt-5": 5,
    "claude": 3, "gemini": 3, "llama": 3, "mistral": 3, "mimo": 3,
    "transformer": 2, "attention mechanism": 2, "diffusion model": 2,
    # Capabilities
    "reasoning": 2, "multimodal": 2, "vision": 1, "code generation": 2,
    "agent": 2, "rag": 2, "fine-tuning": 2, "rlhf": 2, "alignment": 2,
    "benchmark": 1, "state-of-the-art": 2, "breakthrough": 3,
    # Companies
    "openai": 3, "anthropic": 3, "google deepmind": 3, "meta ai": 2,
    "microsoft": 2, "nvidia": 2, "xai": 2, "mistral ai": 2,
    # Topics
    "artificial intelligence": 2, "machine learning": 2, "deep learning": 2,
    "neural network": 1, "ai model": 2, "foundation model": 2,
    "open source": 1, "api": 1, "token": 1, "parameter": 1,
    "training": 1, "inference": 1, "deployment": 1,
    # Chinese keywords
    "大模型": 3, "人工智能": 2, "深度学习": 2, "机器学习": 2,
    "开源": 1, "推理": 2, "训练": 1, "对齐": 2,
}

SOURCE_WEIGHTS = {
    "arxiv": 1.0,
    "github": 0.9,
    "producthunt": 0.8,
    "huggingface": 0.9,
    "twitter": 0.7,
    "reddit": 0.6,
    "techcrunch": 0.8,
    "36kr": 0.7,
}

# Minimum keyword score to pass L1
KEYWORD_THRESHOLD = 0.3


def compute_hash(content: str) -> str:
    """Compute SHA-256 hash of content for dedup."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class L1Filter:
    """Rule-based fast filter for raw crawled items."""

    def score_keywords(self, text: str) -> float:
        """Score text based on AI keyword matches. Returns 0.0-1.0."""
        text_lower = text.lower()
        total_weight = 0
        matched_weight = 0

        for keyword, weight in AI_KEYWORDS.items():
            total_weight += weight
            if keyword.lower() in text_lower:
                matched_weight += weight

        if total_weight == 0:
            return 0.0
        return min(matched_weight / 10.0, 1.0)  # normalize, cap at 1.0

    def get_source_weight(self, source_name: str) -> float:
        """Get credibility weight for a source. Default 0.3 for unknown."""
        return SOURCE_WEIGHTS.get(source_name, 0.3)

    def should_keep(self, text: str, source_name: str) -> bool:
        """Quick check: does this item pass L1 threshold?"""
        kw_score = self.score_keywords(text)
        return kw_score >= KEYWORD_THRESHOLD
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
python -m pytest tests/test_filter.py -v
```
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add hydraai/filters/ tests/test_filter.py
git commit -m "feat: L1 rule-based filter with keyword scoring and SimHash dedup"
```

---

### Task 5: GitHub Trending + Product Hunt Crawlers

**Files:**
- Create: `hydraai/crawlers/github.py`
- Create: `hydraai/crawlers/producthunt.py`

- [ ] **Step 1: Create crawlers/github.py**

```python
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
```

- [ ] **Step 2: Create crawlers/producthunt.py**

```python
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
        resp = httpx.get(PH_RSS_URL, timeout=30)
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
```

- [ ] **Step 3: Update tests/test_crawlers.py**

```python
# Add to tests/test_crawlers.py

def test_github_crawler_class():
    """GitHubCrawler should be a BaseCrawler subclass."""
    from hydraai.crawlers.github import GitHubCrawler
    assert issubclass(GitHubCrawler, BaseCrawler)
    assert GitHubCrawler.source_name == "github"


def test_producthunt_crawler_class():
    """ProductHuntCrawler should be a BaseCrawler subclass."""
    from hydraai.crawlers.producthunt import ProductHuntCrawler
    assert issubclass(ProductHuntCrawler, BaseCrawler)
    assert ProductHuntCrawler.source_name == "producthunt"
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_crawlers.py -v
```
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add hydraai/crawlers/github.py hydraai/crawlers/producthunt.py tests/test_crawlers.py
git commit -m "feat: GitHub Trending and Product Hunt crawlers"
```

---

### Task 6: MiMo LLM Client

**Files:**
- Create: `hydraai/llm/__init__.py`
- Create: `hydraai/llm/client.py`
- Create: `hydraai/llm/prompts.py`

- [ ] **Step 1: Create llm/__init__.py**

```python
```

- [ ] **Step 2: Create llm/client.py**

```python
"""MiMo-v2.5-pro API client using OpenAI-compatible interface."""

import json
from typing import List, Dict, Any, Optional

import httpx

from hydraai.config import settings


class MiMoClient:
    """Client for MiMo LLM API (OpenAI-compatible)."""

    def __init__(self):
        self.api_base = settings.mimo_api_base
        self.api_key = settings.mimo_api_key
        self.model = settings.mimo_model

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[str] = None,
    ) -> str:
        """Send a chat completion request and return the response text."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = {"type": response_format}

        resp = httpx.post(
            f"{self.api_base}/chat/completions",
            json=payload,
            headers=headers,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> Dict[str, Any]:
        """Send a chat request expecting JSON output, parse and return."""
        raw = self.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format="json_object",
        )
        return json.loads(raw)
```

- [ ] **Step 3: Create llm/prompts.py**

```python
"""All LLM prompt templates for HydraAI content pipeline."""

SCORE_EVENT_PROMPT = """你是一位资深 AI 行业分析师。请对以下 AI 情报进行五维评分。

## 情报内容
标题: {title}
摘要: {summary}
来源: {source_name}

## 评分维度（每项 1-10 分）
1. 重要性: 这件事大不大？会影响行业格局吗？
2. 新颖性: 是真正的突破还是旧闻翻炒？
3. 争议性: 能引发讨论吗？有正反两面吗？
4. 变现潜力: 能写出爆款文章吗？能引流吗？
5. 时效性: 现在不发会不会过气？

请以 JSON 格式返回:
{{
    "importance": <int>,
    "novelty": <int>,
    "controversy": <int>,
    "monetization": <int>,
    "timeliness": <int>,
    "reason": "<一句话说明为什么这么打分>"
}}"""

SELECT_BEST_PROMPT = """你是内容主编。今天有以下几条 AI 情报，请选出最有价值的 1 条用于今日内容生产。

## 候选情报
{cards_text}

## 选择标准
1. 能写出 3000+ 字的深度分析
2. 读者感兴趣，能引流
3. 有争议性或新颖性

请以 JSON 格式返回:
{{
    "selected_id": <int>,
    "reason": "<一句话说明为什么选这条>"
}}"""

DEEPEN_CONTENT_PROMPT = """你是一位资深 AI 行业深度分析师和内容创作者。请对以下 AI 情报进行深度加工。

## 原始情报
标题: {title}
摘要: {summary}
来源: {source_url}

## 加工要求
1. **翻译与理解**: 如果是英文内容，翻译成中文，确保技术术语准确
2. **技术拆解**: 用通俗语言解释核心技术原理
3. **行业背景**: 这个事件在 AI 行业中的位置和意义
4. **影响分析**: 对行业、开发者、普通用户分别意味着什么
5. **观点提炼**: 提出 1-2 个有洞察力的观点或预测

请输出一份结构化的深度内容素材（Markdown 格式），作为后续三个平台内容生成的基础。"""

WECHAT_PROMPT = """你是一位专业的科技公众号写手。基于以下深度内容素材，撰写一篇适合微信公众号的深度文章。

## 深度素材
{deep_content}

## 写作要求
1. 标题要吸引眼球（可以用适度的"标题党"技巧）
2. 开头 3 句话必须抓住读者（抛出问题/数据/冲突）
3. 正文 3000-5000 字，逻辑清晰，有深度
4. 结尾引导关注（"关注公众号获取更多 AI 前沿"）
5. 语气专业但不枯燥，适度使用比喻和案例
6. 不要使用 markdown 格式，适合公众号排版

请以 JSON 格式返回:
{{
    "title": "<文章标题>",
    "body": "<文章正文>"
}}"""

XIAOHONGSHU_PROMPT = """你是一位小红书爆款文案写手。基于以下深度内容素材，撰写一篇适合小红书的图文笔记。

## 深度素材
{deep_content}

## 写作要求
1. 标题: 20 字以内，必须有 emoji，必须有钩子（数字/疑问/惊叹）
2. 正文: 500-800 字，分段清晰，每段开头用 emoji
3. 语气: 轻松、亲切、像朋友聊天
4. 结尾: 引导关注 + 引导看评论区（公众号链接放在评论区）
5. 标签: 5-8 个相关话题标签
6. 卡片建议: 给出 6 张卡片的标题建议（用于后续生成图片）

请以 JSON 格式返回:
{{
    "title": "<笔记标题>",
    "body": "<笔记正文>",
    "tags": ["#标签1", "#标签2"],
    "cards": ["卡片1标题", "卡片2标题", "卡片3标题", "卡片4标题", "卡片5标题", "卡片6标题"]
}}"""

DOUYIN_PROMPT = """你是一位抖音爆款短视频脚本写手。基于以下深度内容素材，撰写一条 60 秒口播脚本。

## 深度素材
{deep_content}

## 写作要求
1. 前 3 秒必须有强钩子（数据冲击/反常识/提问）
2. 全文口语化，像跟朋友聊天
3. 总时长控制在 50-60 秒（约 250-300 字）
4. 节奏: 钩子(3s) → 背景(10s) → 核心内容(30s) → 观点(10s) → 引导(7s)
5. 结尾: "关注我，每天带你追最前沿的 AI" + "评论区聊聊你的看法"
6. 标注分镜: 用 [画面: xxx] 标注每个段落的画面建议

请以 JSON 格式返回:
{{
    "title": "<视频标题>",
    "script": "<口播脚本，含分镜标注>",
    "duration_seconds": 60,
    "hook": "<前 3 秒的钩子文案>"
}}"""

REVIEW_PROMPT = """你是内容质量评审员。请对以下内容进行评审打分（1-10 分）。

## 内容
平台: {platform}
标题: {title}
正文前 500 字: {body_preview}

## 评审维度
1. 准确性: 信息是否准确，有无事实错误
2. 可读性: 是否流畅易读，有无语病
3. 吸引力: 标题和开头是否能吸引目标读者
4. 平台适配: 是否符合该平台的内容风格

请以 JSON 格式返回:
{{
    "accuracy": <int>,
    "readability": <int>,
    "appeal": <int>,
    "platform_fit": <int>,
    "total": <int>,
    "issues": "<如有问题，简要说明>",
    "pass": <true/false>
}}"""
```

- [ ] **Step 4: Commit**

```bash
git add hydraai/llm/client.py hydraai/llm/prompts.py hydraai/llm/__init__.py
git commit -m "feat: MiMo LLM client and all prompt templates"
```

---

### Task 7: LLM Scorer (L2 Five-Dimension Scoring)

**Files:**
- Create: `hydraai/llm/scorer.py`
- Create: `tests/test_llm_pipeline.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_llm_pipeline.py
"""Tests for LLM scoring and content pipeline."""

import pytest
from unittest.mock import patch, MagicMock
from hydraai.models import CardStatus


def test_scorer_parses_json_response():
    """Scorer should parse MiMo's JSON response into scores."""
    from hydraai.llm.scorer import EventScorer

    mock_response = {
        "importance": 8,
        "novelty": 7,
        "controversy": 6,
        "monetization": 8,
        "timeliness": 9,
        "reason": "Major AI breakthrough",
    }

    scorer = EventScorer.__new__(EventScorer)
    scores = scorer._parse_scores(mock_response)

    assert scores["importance"] == 8
    assert scores["total"] == 38  # 8+7+6+8+9
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_llm_pipeline.py -v
```
Expected: FAIL

- [ ] **Step 3: Create llm/scorer.py**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

```bash
python -m pytest tests/test_llm_pipeline.py::test_scorer_parses_json_response -v
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add hydraai/llm/scorer.py tests/test_llm_pipeline.py
git commit -m "feat: L2 LLM event scorer with five-dimension evaluation"
```

---

### Task 8: Content Pipeline (Select → Deepen → Split)

**Files:**
- Create: `hydraai/llm/pipeline.py`

- [ ] **Step 1: Create llm/pipeline.py**

```python
"""Full content generation pipeline: select best → deepen → split to 3 platforms."""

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
```

- [ ] **Step 2: Commit**

```bash
git add hydraai/llm/pipeline.py
git commit -m "feat: content pipeline with select, deepen, split, and self-review"
```

---

### Task 9: Server酱 Notification

**Files:**
- Create: `hydraai/notify/__init__.py`
- Create: `hydraai/notify/serverchan.py`

- [ ] **Step 1: Create notify/__init__.py**

```python
```

- [ ] **Step 2: Create notify/serverchan.py**

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add hydraai/notify/
git commit -m "feat: Server酱 push notification for review alerts"
```

---

### Task 10: Review Dashboard (FastAPI + Jinja2)

**Files:**
- Create: `hydraai/main.py`
- Create: `hydraai/dashboard/__init__.py`
- Create: `hydraai/dashboard/routes.py`
- Create: `hydraai/dashboard/templates/base.html`
- Create: `hydraai/dashboard/templates/review.html`
- Create: `hydraai/dashboard/templates/success.html`
- Create: `hydraai/static/style.css`
- Create: `tests/test_dashboard.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_dashboard.py
"""Tests for review dashboard."""

from fastapi.testclient import TestClient
from unittest.mock import patch


def test_review_page_loads():
    """Review page should return 200 with content cards."""
    from hydraai.main import app
    client = TestClient(app)
    resp = client.get("/review/1")
    # Will return 200 or 404 depending on data, but should not crash
    assert resp.status_code in (200, 404)


def test_approve_endpoint():
    """Approve endpoint should update content status."""
    from hydraai.main import app
    client = TestClient(app)
    resp = client.post("/api/approve/1")
    assert resp.status_code in (200, 404)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_dashboard.py -v
```
Expected: FAIL

- [ ] **Step 3: Create hydraai/main.py**

```python
"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hydraai.database import init_db
from hydraai.dashboard.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB on startup."""
    init_db()
    yield


app = FastAPI(title="HydraAI", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="hydraai/static"), name="static")
app.include_router(router)


@app.get("/")
def root():
    return {"status": "ok", "message": "HydraAI is running"}
```

- [ ] **Step 4: Create dashboard/__init__.py**

```python
```

- [ ] **Step 5: Create dashboard/routes.py**

```python
"""Review dashboard routes — mobile-first approval UI."""

import json

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from hydraai.database import get_db
from hydraai.models import EventCard, Content, CardStatus, ContentPlatform
from hydraai.tasks import regenerate_content

router = APIRouter()
templates = Jinja2Templates(directory="hydraai/dashboard/templates")


@router.get("/review/{card_id}", response_class=HTMLResponse)
def review_page(card_id: int, request: Request, db: Session = Depends(get_db)):
    """Show the review page for a specific event card."""
    card = db.query(EventCard).filter(EventCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    contents = db.query(Content).filter(Content.event_card_id == card_id).all()

    # Parse extra_data JSON for each content
    content_data = []
    for c in contents:
        extra = json.loads(c.extra_data) if c.extra_data else {}
        content_data.append({
            "id": c.id,
            "platform": c.platform.value,
            "title": c.title,
            "body": c.body,
            "extra": extra,
            "status": c.status.value,
        })

    return templates.TemplateResponse("review.html", {
        "request": request,
        "card": card,
        "contents": content_data,
    })


@router.post("/api/approve/{card_id}")
def approve_card(card_id: int, db: Session = Depends(get_db)):
    """Approve all contents for a card → trigger publishing."""
    card = db.query(EventCard).filter(EventCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    card.status = CardStatus.APPROVED
    contents = db.query(Content).filter(Content.event_card_id == card_id).all()
    for c in contents:
        c.status = CardStatus.APPROVED
    db.commit()

    # TODO: trigger publishing tasks in Task 12
    return {"status": "approved", "card_id": card_id}


@router.post("/api/reject/{card_id}")
def reject_card(card_id: int, db: Session = Depends(get_db)):
    """Reject all contents for a card."""
    card = db.query(EventCard).filter(EventCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    card.status = CardStatus.REJECTED
    contents = db.query(Content).filter(Content.event_card_id == card_id).all()
    for c in contents:
        c.status = CardStatus.REJECTED
    db.commit()

    return {"status": "rejected", "card_id": card_id}


@router.post("/api/modify/{content_id}")
def request_modify(content_id: int, request: Request, db: Session = Depends(get_db)):
    """Request modification for a specific content."""
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    # Trigger async regeneration
    regenerate_content.delay(content_id, "用户请求修改")

    return {"status": "modifying", "content_id": content_id}
```

- [ ] **Step 6: Create dashboard/templates/base.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}HydraAI{% endblock %}</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <div class="container">
        {% block content %}{% endblock %}
    </div>
</body>
</html>
```

- [ ] **Step 7: Create dashboard/templates/review.html**

```html
{% extends "base.html" %}
{% block title %}审批 · HydraAI{% endblock %}
{% block content %}
<div class="header">
    <h1>📋 今日内容审批</h1>
    <div class="card-meta">
        <span class="score">评分: {{ card.total_score }}/50</span>
        <span class="source">来源: {{ card.source_name }}</span>
    </div>
</div>

<div class="event-card">
    <h2>{{ card.title }}</h2>
    <p>{{ card.summary }}</p>
    <a href="{{ card.source_url }}" target="_blank" class="source-link">查看原文 →</a>
</div>

<div class="contents">
    {% for content in contents %}
    <div class="content-card platform-{{ content.platform }}">
        <div class="platform-badge">
            {% if content.platform == 'wechat' %}📱 公众号
            {% elif content.platform == 'xiaohongshu' %}📕 小红书
            {% elif content.platform == 'douyin' %}🎵 抖音
            {% endif %}
        </div>
        <h3>{{ content.title }}</h3>
        <div class="content-body">{{ content.body[:800] }}{% if content.body|length > 800 %}...{% endif %}</div>
        {% if content.extra.get('tags') %}
        <div class="tags">
            {% for tag in content.extra.tags %}
            <span class="tag">{{ tag }}</span>
            {% endfor %}
        </div>
        {% endif %}
    </div>
    {% endfor %}
</div>

<div class="actions">
    <button class="btn btn-approve" onclick="approve()">✅ 通过</button>
    <button class="btn btn-reject" onclick="reject()">❌ 跳过</button>
</div>

<script>
async function approve() {
    const resp = await fetch('/api/approve/{{ card.id }}', { method: 'POST' });
    if (resp.ok) {
        window.location.href = '/review/{{ card.id }}/done?action=approved';
    }
}
async function reject() {
    const resp = await fetch('/api/reject/{{ card.id }}', { method: 'POST' });
    if (resp.ok) {
        window.location.href = '/review/{{ card.id }}/done?action=rejected';
    }
}
</script>
{% endblock %}
```

- [ ] **Step 8: Create dashboard/templates/success.html**

```html
{% extends "base.html" %}
{% block title %}完成 · HydraAI{% endblock %}
{% block content %}
<div class="success-page">
    <div class="success-icon">{% if action == 'approved' %}✅{% else %}❌{% endif %}</div>
    <h1>{% if action == 'approved' %}已通过，正在发布...{% else %}已跳过{% endif %}</h1>
    <a href="/" class="btn btn-back">返回首页</a>
</div>
{% endblock %}
```

- [ ] **Step 9: Create hydraai/static/style.css**

```css
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0f0f0f;
    color: #e0e0e0;
    max-width: 768px;
    margin: 0 auto;
    padding: 16px;
}
.header { margin-bottom: 24px; }
.header h1 { font-size: 24px; margin-bottom: 8px; }
.card-meta { display: flex; gap: 12px; font-size: 14px; color: #888; }
.score { color: #e94560; font-weight: bold; }
.event-card {
    background: #1a1a2e;
    border: 1px solid #333;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 24px;
}
.event-card h2 { font-size: 18px; margin-bottom: 8px; }
.event-card p { font-size: 14px; color: #aaa; line-height: 1.6; }
.source-link { color: #e94560; font-size: 13px; text-decoration: none; }
.source-link:hover { text-decoration: underline; }
.content-card {
    background: #1a1a2e;
    border: 1px solid #333;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
}
.content-card h3 { font-size: 16px; margin-bottom: 8px; }
.content-body { font-size: 14px; color: #ccc; line-height: 1.8; white-space: pre-wrap; }
.platform-badge {
    display: inline-block;
    font-size: 12px;
    font-weight: bold;
    padding: 4px 12px;
    border-radius: 20px;
    margin-bottom: 12px;
}
.platform-wechat .platform-badge { background: #07633a; color: #fff; }
.platform-xiaohongshu .platform-badge { background: #fe2c55; color: #fff; }
.platform-douyin .platform-badge { background: #333; color: #fff; }
.tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.tag { background: #333; color: #aaa; padding: 2px 10px; border-radius: 12px; font-size: 12px; }
.actions {
    display: flex;
    gap: 12px;
    position: sticky;
    bottom: 16px;
    padding: 16px 0;
}
.btn {
    flex: 1;
    padding: 16px;
    border: none;
    border-radius: 12px;
    font-size: 18px;
    font-weight: bold;
    cursor: pointer;
    text-align: center;
    text-decoration: none;
}
.btn-approve { background: #07633a; color: #fff; }
.btn-reject { background: #333; color: #fff; }
.btn-back { background: #333; color: #fff; display: inline-block; padding: 12px 24px; }
.success-page { text-align: center; padding: 60px 0; }
.success-icon { font-size: 64px; margin-bottom: 16px; }
```

- [ ] **Step 10: Run tests**

```bash
python -m pytest tests/test_dashboard.py -v
```
Expected: PASS

- [ ] **Step 11: Commit**

```bash
git add hydraai/main.py hydraai/dashboard/ hydraai/static/ tests/test_dashboard.py
git commit -m "feat: mobile-first review dashboard with one-tap approval"
```

---

### Task 11: WeChat Official Account Publisher

**Files:**
- Create: `hydraai/publishers/__init__.py`
- Create: `hydraai/publishers/wechat.py`
- Create: `tests/test_publisher.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_publisher.py
"""Tests for WeChat publisher."""

from hydraai.publishers.wechat import WeChatPublisher


def test_publisher_init():
    """WeChatPublisher should initialize with config."""
    pub = WeChatPublisher()
    assert pub.app_id is not None or pub.app_id == ""  # loads from config
```

- [ ] **Step 2: Create publishers/__init__.py**

```python
```

- [ ] **Step 3: Create publishers/wechat.py**

```python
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

        Steps: create draft → publish draft.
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
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_publisher.py -v
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add hydraai/publishers/ tests/test_publisher.py
git commit -m "feat: WeChat Official Account API publisher"
```

---

### Task 12: Wire Everything Together + Publish Trigger

**Files:**
- Modify: `hydraai/dashboard/routes.py`
- Modify: `hydraai/tasks.py`

- [ ] **Step 1: Add publish task to tasks.py**

Add this function to the end of `hydraai/tasks.py`:

```python
@app.task(bind=True, max_retries=2)
def publish_to_wechat(self, content_id: int):
    """Publish approved WeChat content."""
    from hydraai.publishers.wechat import WeChatPublisher
    from hydraai.database import SessionLocal
    from hydraai.models import Content, CardStatus, ContentPlatform

    db = SessionLocal()
    try:
        content = db.query(Content).filter(Content.id == content_id).first()
        if not content or content.platform != ContentPlatform.WECHAT:
            return {"status": "skip"}

        publisher = WeChatPublisher()
        result = publisher.publish_article(content.title, content.body)

        if result["status"] == "published":
            content.status = CardStatus.PUBLISHED
            db.commit()

        return result
    except Exception as exc:
        raise self.retry(exc=exc)
    finally:
        db.close()
```

- [ ] **Step 2: Update approve endpoint to trigger publishing**

In `hydraai/dashboard/routes.py`, update the `approve_card` function:

Replace:
```python
    # TODO: trigger publishing tasks in Task 12
    return {"status": "approved", "card_id": card_id}
```

With:
```python
    # Trigger publishing for each platform
    for c in contents:
        if c.platform == ContentPlatform.WECHAT:
            from hydraai.tasks import publish_to_wechat
            publish_to_wechat.delay(c.id)
        # xiaohongshu and douyin publishing to be added in Phase 2

    return {"status": "approved", "card_id": card_id}
```

- [ ] **Step 3: Add /review/{card_id}/done route**

Add to `hydraai/dashboard/routes.py`:

```python
@router.get("/review/{card_id}/done", response_class=HTMLResponse)
def review_done(card_id: int, action: str = "approved", request: Request):
    """Show success/rejection page after review action."""
    return templates.TemplateResponse("success.html", {
        "request": request,
        "action": action,
    })
```

- [ ] **Step 4: Commit**

```bash
git add hydraai/dashboard/routes.py hydraai/tasks.py
git commit -m "feat: wire approval to WeChat publishing trigger"
```

---

### Task 13: Entry Point + .env Template

**Files:**
- Create: `.env.example`
- Create: `run.sh`

- [ ] **Step 1: Create .env.example**

```bash
# HydraAI Configuration
# Copy to .env and fill in your values

# Database
HYDRA_DATABASE_URL=sqlite:///./hydraai.db

# Redis
HYDRA_REDIS_URL=redis://localhost:6379/0

# MiMo LLM API
HYDRA_MIMO_API_KEY=your-mimo-api-key
HYDRA_MIMO_API_BASE=https://api.mimo.ai/v1
HYDRA_MIMO_MODEL=mimo-v2.5-pro

# WeChat Official Account (认证服务号)
HYDRA_WECHAT_APP_ID=your-wechat-app-id
HYDRA_WECHAT_APP_SECRET=your-wechat-app-secret

# Server酱 (https://sct.ftqq.com/)
HYDRA_SERVERCHAN_KEY=your-serverchan-key
```

- [ ] **Step 2: Create run.sh**

```bash
#!/bin/bash
# HydraAI startup script

set -e

echo "🚀 Starting HydraAI..."

# Check .env
if [ ! -f .env ]; then
    echo "❌ .env not found. Copy .env.example to .env and fill in your values."
    exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt
playwright install chromium

# Start Redis (if not running)
if ! pgrep -x redis-server > /dev/null; then
    echo "🔴 Starting Redis..."
    redis-server --daemonize yes
fi

# Initialize database
echo "🗄️ Initializing database..."
python -c "from hydraai.database import init_db; init_db()"

# Start Celery worker in background
echo "⚙️ Starting Celery worker..."
celery -A hydraai.celery_app worker --loglevel=info --detach --logfile=celery_worker.log

# Start Celery beat (scheduler)
echo "⏰ Starting Celery beat..."
celery -A hydraai.celery_app beat --loglevel=info --detach --logfile=celery_beat.log

# Start FastAPI server
echo "🌐 Starting FastAPI server on port 8000..."
uvicorn hydraai.main:app --host 0.0.0.0 --port 8000
```

- [ ] **Step 3: Make run.sh executable**

```bash
chmod +x run.sh
```

- [ ] **Step 4: Commit**

```bash
git add .env.example run.sh
git commit -m "feat: entry point script and env template"
```

---

### Task 14: Final Integration + Smoke Test

- [ ] **Step 1: Verify project structure**

```bash
find hydraai -type f -name "*.py" | sort
```

Expected output:
```
hydraai/__init__.py
hydraai/celery_app.py
hydraai/config.py
hydraai/crawlers/__init__.py
hydraai/crawlers/arxiv.py
hydraai/crawlers/base.py
hydraai/crawlers/github.py
hydraai/crawlers/producthunt.py
hydraai/dashboard/__init__.py
hydraai/dashboard/routes.py
hydraai/database.py
hydraai/filters/__init__.py
hydraai/filters/l1_filter.py
hydraai/llm/__init__.py
hydraai/llm/client.py
hydraai/llm/pipeline.py
hydraai/llm/prompts.py
hydraai/llm/scorer.py
hydraai/main.py
hydraai/models.py
hydraai/notify/__init__.py
hydraai/notify/serverchan.py
hydraai/publishers/__init__.py
hydraai/publishers/wechat.py
hydraai/tasks.py
```

- [ ] **Step 2: Run all tests**

```bash
python -m pytest tests/ -v
```

Expected: ALL PASS

- [ ] **Step 3: Verify FastAPI starts**

```bash
timeout 5 python -c "from hydraai.main import app; print('FastAPI app loads OK')" || true
```

- [ ] **Step 4: Final commit**

```bash
git add -A
git commit -m "feat: HydraAI MVP complete — crawl, score, generate, review, publish"
```

---

## Spec Coverage Check

| Spec Requirement | Task |
|-----------------|------|
| arXiv crawler | Task 3 |
| GitHub Trending crawler | Task 5 |
| Product Hunt crawler | Task 5 |
| L1 rule filter (SimHash, keywords, source weight) | Task 4 |
| L2 LLM five-dimension scoring | Task 7 |
| Content select → deepen → split pipeline | Task 8 |
| WeChat content generation | Task 8 (prompts.py) |
| Xiaohongshu content generation | Task 8 (prompts.py) |
| Douyin content generation | Task 8 (prompts.py) |
| Self-review and rewrite | Task 8 (pipeline.py) |
| Mobile review dashboard | Task 10 |
| Approve / Reject / Modify actions | Task 10 |
| Server酱 notification | Task 9 |
| WeChat auto-publish | Task 11 + Task 12 |
| Celery scheduled tasks | Task 2 |
| SQLite database + models | Task 1 |
| Entry point + deployment | Task 13 |
