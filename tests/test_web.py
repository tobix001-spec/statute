"""Web layer: the page is served and bad input is rejected before the pipeline runs (no models needed)."""
from fastapi.testclient import TestClient

from statute.web import app

client = TestClient(app)          # not used as a context manager -> lifespan (model loading) does not run


def test_index_page_served():
    r = client.get("/")
    assert r.status_code == 200 and "General information only, not legal advice." in r.text


def test_rejects_empty_and_too_long_questions():
    assert client.post("/api/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 1001}).status_code == 422
    assert client.post("/api/ask", json={}).status_code == 422
