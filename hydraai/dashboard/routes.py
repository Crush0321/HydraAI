"""Review dashboard routes — mobile-first approval UI."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from hydraai.storage import (
    get_card,
    get_contents_by_card,
    update_card,
    update_content,
    load_cards,
    add_card,
    add_content,
)

router = APIRouter()
templates = Jinja2Templates(directory="hydraai/dashboard/templates")


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    """Show all cards with today's content status."""
    cards = load_cards()
    # Sort by created_at descending, show latest first
    cards.sort(key=lambda c: c.get("created_at", ""), reverse=True)
    return templates.TemplateResponse("home.html", {"request": request, "cards": cards})


@router.get("/review/{card_id}", response_class=HTMLResponse)
def review_page(card_id: str, request: Request):
    """Show the review page for a specific event card."""
    card = get_card(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    contents = get_contents_by_card(card_id)
    return templates.TemplateResponse("review.html", {
        "request": request,
        "card": card,
        "contents": contents,
    })


@router.post("/api/approve/{card_id}")
def approve_card(card_id: str):
    """Approve all contents for a card."""
    card = get_card(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    update_card(card_id, {"status": "approved"})
    for c in get_contents_by_card(card_id):
        update_content(c["id"], {"status": "approved"})

    return {"status": "approved", "card_id": card_id}


@router.post("/api/reject/{card_id}")
def reject_card(card_id: str):
    """Reject all contents for a card."""
    card = get_card(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    update_card(card_id, {"status": "rejected"})
    for c in get_contents_by_card(card_id):
        update_content(c["id"], {"status": "rejected"})

    return {"status": "rejected", "card_id": card_id}


@router.get("/review/{card_id}/done", response_class=HTMLResponse)
def review_done(request: Request, card_id: str, action: str = "approved"):
    """Show success/rejection page after review action."""
    return templates.TemplateResponse("success.html", {
        "request": request,
        "action": action,
    })


@router.get("/run")
def run_pipeline():
    """Run the full pipeline: crawl -> score -> generate content."""
    import logging
    logger = logging.getLogger(__name__)

    # Step 1: Crawl
    from hydraai.crawlers.arxiv import ArxivCrawler
    from hydraai.crawlers.github import GitHubCrawler
    from hydraai.crawlers.producthunt import ProductHuntCrawler

    results = {}
    for name, CrawlerClass in [
        ("arxiv", ArxivCrawler),
        ("github", GitHubCrawler),
        ("producthunt", ProductHuntCrawler),
    ]:
        try:
            count = CrawlerClass().run()
            results[name] = count
            logger.info(f"{name}: {count} new cards")
        except Exception as e:
            results[name] = f"error: {e}"
            logger.error(f"{name} failed: {e}")

    # Step 2: Score
    from hydraai.llm.scorer import EventScorer
    try:
        scored = EventScorer().score_pending_cards()
        results["scored"] = scored
    except Exception as e:
        results["scored"] = f"error: {e}"

    # Step 3: Generate content
    from hydraai.llm.pipeline import ContentPipeline
    try:
        pipeline_result = ContentPipeline().run_daily()
        results["pipeline"] = pipeline_result
    except Exception as e:
        results["pipeline"] = f"error: {e}"

    return results
