"""Simple JSON file storage — no database needed."""

import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from hydraai.config import settings


def _ensure_dir():
    os.makedirs(settings.data_dir, exist_ok=True)


def _filepath(name: str) -> str:
    return os.path.join(settings.data_dir, name)


def _load(name: str) -> List[Dict[str, Any]]:
    path = _filepath(name)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(name: str, data: List[Dict[str, Any]]):
    _ensure_dir()
    with open(_filepath(name, ), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# --- Event Cards ---

def load_cards() -> List[Dict[str, Any]]:
    return _load("event_cards.json")


def save_cards(cards: List[Dict[str, Any]]):
    _save("event_cards.json", cards)


def add_card(card: Dict[str, Any]) -> Dict[str, Any]:
    cards = load_cards()
    card.setdefault("id", str(uuid.uuid4())[:8])
    card.setdefault("created_at", datetime.now().isoformat())
    card.setdefault("status", "pending")
    cards.append(card)
    save_cards(cards)
    return card


def update_card(card_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    cards = load_cards()
    for card in cards:
        if card.get("id") == card_id:
            card.update(updates)
            save_cards(cards)
            return card
    return None


def get_card(card_id: str) -> Optional[Dict[str, Any]]:
    cards = load_cards()
    for card in cards:
        if card.get("id") == card_id:
            return card
    return None


def get_cards_by_status(status: str) -> List[Dict[str, Any]]:
    return [c for c in load_cards() if c.get("status") == status]


def card_exists(content_hash: str) -> bool:
    return any(c.get("content_hash") == content_hash for c in load_cards())


# --- Daily Content ---

def load_contents() -> List[Dict[str, Any]]:
    return _load("daily_content.json")


def save_contents(contents: List[Dict[str, Any]]):
    _save("daily_content.json", contents)


def add_content(content: Dict[str, Any]) -> Dict[str, Any]:
    contents = load_contents()
    content.setdefault("id", str(uuid.uuid4())[:8])
    content.setdefault("created_at", datetime.now().isoformat())
    content.setdefault("status", "ready")
    contents.append(content)
    save_contents(contents)
    return content


def get_content(content_id: str) -> Optional[Dict[str, Any]]:
    for c in load_contents():
        if c.get("id") == content_id:
            return c
    return None


def get_contents_by_card(card_id: str) -> List[Dict[str, Any]]:
    return [c for c in load_contents() if c.get("card_id") == card_id]


def update_content(content_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    contents = load_contents()
    for c in contents:
        if c.get("id") == content_id:
            c.update(updates)
            save_contents(contents)
            return c
    return None
