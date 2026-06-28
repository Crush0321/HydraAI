"""Tests for JSON storage."""

import os
import tempfile

from hydraai.config import settings


def test_add_and_get_card(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.storage import add_card, get_card, load_cards

    card = add_card({"title": "Test", "summary": "Summary", "source_url": "http://x.com"})
    assert card["id"]
    assert card["status"] == "pending"

    loaded = get_card(card["id"])
    assert loaded["title"] == "Test"

    all_cards = load_cards()
    assert len(all_cards) == 1


def test_card_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.storage import add_card, card_exists

    add_card({"title": "Test", "content_hash": "abc123"})
    assert card_exists("abc123")
    assert not card_exists("xyz789")


def test_update_card(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.storage import add_card, update_card, get_card

    card = add_card({"title": "Old Title"})
    update_card(card["id"], {"title": "New Title", "status": "approved"})
    updated = get_card(card["id"])
    assert updated["title"] == "New Title"
    assert updated["status"] == "approved"
