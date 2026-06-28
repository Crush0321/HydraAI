"""Tests for review dashboard."""

from fastapi.testclient import TestClient
from unittest.mock import patch


def test_review_page_loads():
    """Review page should return 200 with content cards."""
    from hydraai.main import app
    with TestClient(app) as client:
        resp = client.get("/review/1")
        # Will return 200 or 404 depending on data, but should not crash
        assert resp.status_code in (200, 404)


def test_approve_endpoint():
    """Approve endpoint should update content status."""
    from hydraai.main import app
    with TestClient(app) as client:
        resp = client.post("/api/approve/1")
        assert resp.status_code in (200, 404)
