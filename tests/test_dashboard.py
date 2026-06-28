"""Tests for review dashboard."""

from fastapi.testclient import TestClient

from hydraai.config import settings


def test_home_page(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.main import app
    with TestClient(app) as client:
        resp = client.get("/")
        assert resp.status_code == 200


def test_review_page_404(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.main import app
    with TestClient(app) as client:
        resp = client.get("/review/nonexistent")
        assert resp.status_code == 404


def test_approve_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    from hydraai.main import app
    from hydraai.storage import add_card
    card = add_card({"title": "Test Card"})
    with TestClient(app) as client:
        resp = client.post(f"/api/approve/{card['id']}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "approved"
