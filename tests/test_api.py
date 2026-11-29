"""The Vercel API (api/index.py). No network: pipeline, Blob and GitHub are faked per test."""
from fastapi.testclient import TestClient

from api.index import app
from knowledge.loader import load_claims


def test_health_loads_knowledge():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200 and r.json() == {"claims": len(load_claims())}
