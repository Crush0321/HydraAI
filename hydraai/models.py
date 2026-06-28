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
