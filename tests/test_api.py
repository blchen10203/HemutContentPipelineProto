"""The Vercel API (api/index.py). No network: pipeline, Blob and GitHub are faked per test."""
import pytest
from fastapi.testclient import TestClient

from api.index import app
from knowledge.loader import load_claims
from server.auth import COOKIE, gate_token

ENV = ("APP_PASSWORD", "VERCEL", "GITHUB_TOKEN", "BLOB_READ_WRITE_TOKEN", "SHOW_API_USE")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV:  # api/index.py's load_dotenv() may have loaded these from a local .env
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def client():
    return TestClient(app)


def test_health_loads_knowledge(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"claims": len(load_claims())}


# ---------------------------------------------------------------- phrase gate

def test_wrong_phrase_401(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "hemut1234")
    r = client.post("/api/login", json={"phrase": "nope"})
    assert r.status_code == 401 and COOKIE not in r.cookies


def test_right_phrase_sets_cookie_and_opens_api(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "hemut1234")
    r = client.post("/api/login", json={"phrase": "hemut1234"})
    assert r.status_code == 204 and r.cookies[COOKIE] == gate_token("hemut1234")
    client.cookies.set(COOKIE, r.cookies[COOKIE])
    assert client.get("/api/health").status_code == 200


def test_no_cookie_401(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "hemut1234")
    assert client.get("/api/health").status_code == 401


def test_old_cookie_rejected_after_phrase_change(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "other")
    client.cookies.set(COOKIE, gate_token("hemut1234"))
    assert client.get("/api/health").status_code == 401


def test_missing_phrase_on_vercel_locks_everything(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert client.get("/api/health").status_code == 503


def test_local_without_phrase_is_open(client):
    assert client.get("/api/health").status_code == 200
