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
    """Run the full daily content pipeline: select -> deepen -> split -> notify."""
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
