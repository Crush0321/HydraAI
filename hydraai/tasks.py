"""Celery task definitions."""

import logging

from hydraai.celery_app import app

logger = logging.getLogger(__name__)


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_arxiv(self):
    """Fetch latest AI papers from arXiv."""
    from hydraai.crawlers.arxiv import ArxivCrawler
    from hydraai.database import SessionLocal

    logger.info("Starting arXiv crawl")
    db = SessionLocal()
    try:
        crawler = ArxivCrawler(db)
        count = crawler.run()
        logger.info("arXiv crawl completed: %d cards created", count)
        return {"source": "arxiv", "cards_created": count}
    except Exception as exc:
        logger.exception("arXiv crawl failed, retrying (%d/%d)", self.request.retries, self.max_retries)
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_github(self):
    """Fetch GitHub trending repos."""
    from hydraai.crawlers.github import GitHubCrawler
    from hydraai.database import SessionLocal

    logger.info("Starting GitHub crawl")
    db = SessionLocal()
    try:
        crawler = GitHubCrawler(db)
        count = crawler.run()
        logger.info("GitHub crawl completed: %d cards created", count)
        return {"source": "github", "cards_created": count}
    except Exception as exc:
        logger.exception("GitHub crawl failed, retrying (%d/%d)", self.request.retries, self.max_retries)
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def crawl_producthunt(self):
    """Fetch Product Hunt AI launches."""
    from hydraai.crawlers.producthunt import ProductHuntCrawler
    from hydraai.database import SessionLocal

    logger.info("Starting Product Hunt crawl")
    db = SessionLocal()
    try:
        crawler = ProductHuntCrawler(db)
        count = crawler.run()
        logger.info("Product Hunt crawl completed: %d cards created", count)
        return {"source": "producthunt", "cards_created": count}
    except Exception as exc:
        logger.exception("Product Hunt crawl failed, retrying (%d/%d)", self.request.retries, self.max_retries)
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=1, default_retry_delay=120)
def run_daily_pipeline(self):
    """Run the full daily content pipeline: select -> deepen -> split -> notify."""
    from hydraai.llm.pipeline import ContentPipeline
    from hydraai.database import SessionLocal

    logger.info("Starting daily content pipeline")
    db = SessionLocal()
    try:
        pipeline = ContentPipeline(db)
        result = pipeline.run_daily()
        logger.info("Daily pipeline completed: %s", result)
        return result
    except Exception as exc:
        logger.exception("Daily pipeline failed, retrying (%d/%d)", self.request.retries, self.max_retries)
        raise self.retry(exc=exc)
    finally:
        db.close()


@app.task(bind=True, max_retries=1, default_retry_delay=60)
def regenerate_content(self, content_id: int, comment: str):
    """Regenerate a specific content based on reviewer feedback."""
    from hydraai.llm.pipeline import ContentPipeline
    from hydraai.database import SessionLocal

    logger.info("Starting content regeneration for content_id=%d", content_id)
    db = SessionLocal()
    try:
        pipeline = ContentPipeline(db)
        result = pipeline.regenerate(content_id, comment)
        logger.info("Content regeneration completed for content_id=%d", content_id)
        return result
    except Exception as exc:
        logger.exception("Content regeneration failed for content_id=%d, retrying (%d/%d)", content_id, self.request.retries, self.max_retries)
        raise self.retry(exc=exc)
    finally:
        db.close()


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
