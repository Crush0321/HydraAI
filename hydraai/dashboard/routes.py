"""Review dashboard routes -- mobile-first approval UI."""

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
    """Approve all contents for a card -> trigger publishing."""
    card = db.query(EventCard).filter(EventCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    card.status = CardStatus.APPROVED
    contents = db.query(Content).filter(Content.event_card_id == card_id).all()
    for c in contents:
        c.status = CardStatus.APPROVED
    db.commit()

    # Trigger publishing for each platform
    for c in contents:
        if c.platform == ContentPlatform.WECHAT:
            from hydraai.tasks import publish_to_wechat
            publish_to_wechat.delay(c.id)
        # xiaohongshu and douyin publishing to be added in Phase 2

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
    regenerate_content.delay(content_id, "User requested modification")

    return {"status": "modifying", "content_id": content_id}


@router.get("/review/{card_id}/done", response_class=HTMLResponse)
def review_done(request: Request, card_id: int, action: str = "approved"):
    """Show success/rejection page after review action."""
    return templates.TemplateResponse("success.html", {
        "request": request,
        "action": action,
    })
