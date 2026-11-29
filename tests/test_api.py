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


# ---------------------------------------------------------------- plan and draft

import datetime  # noqa: E402

import api.index  # noqa: E402
import server.storage  # noqa: E402
from planner import plan_week  # noqa: E402
from schemas import AdImage, Angle, CallUsage, DraftAttempt, RunResult, TrxckwrldPost, Violation  # noqa: E402

IFTA_WEEK = datetime.date(2026, 10, 12)  # fixed, never today: the week's plan leads with IFTA Q3 here
URL = "https://command.hemut.com/signup?utm_source=trxckwrld&utm_medium=short_ad&utm_campaign=x"
AD = f"CANNED DRAFT\n\nCommand starts at $99 a month.\n\nStart free {URL}"
PASSED = [DraftAttempt(attempt=0, rendered_text=AD, violations=[])]
FAILED = [DraftAttempt(attempt=n, violations=[Violation(code="BANNED_WORD", message="banned: 'guaranteed'")]) for n in range(3)]
USAGE = [CallUsage(step="draft", model="claude-opus-5-5", input_tokens=1000, output_tokens=5000, thinking_tokens=4000,
                   cache_read_input_tokens=6700, duration_s=20.0)]


def canned(brief, **update) -> RunResult:
    base = RunResult(run_id="x", run_dir="out/runs/x", status="ok", brief=brief,
                     angles=[Angle(hook="h", pain="p", feature="f", claim_ids=[])], drafts=[PASSED], usage=USAGE)
    return base.model_copy(update=update)


class Calls(list):
    """The briefs run_brief was given; .update changes the canned RunResult it returns."""
    update: dict


@pytest.fixture
def drafted(monkeypatch):
    calls = Calls()
    calls.update = {}

    def run_brief(brief, *, out_root):
        calls.append(brief)
        return canned(brief, **calls.update)
    monkeypatch.setattr(api.index, "run_brief", run_brief)
    monkeypatch.setattr(server.storage, "upload_run", lambda run_dir: None)
    return calls


def test_plan_for_fixed_week(client):
    r = client.get("/api/plan", params={"week": IFTA_WEEK.isoformat()})
    assert r.status_code == 200
    assert [i["pain"] for i in r.json()["items"]] == [p.brief.pain for p in plan_week(IFTA_WEEK)]
    assert isinstance(r.json()["skipped"], list)


def test_draft_returns_only_passed_ads(client, drafted):
    drafted.update["angles"] = [Angle(hook="h", pain="p", feature="f", claim_ids=[])] * 2
    drafted.update["drafts"] = [FAILED, PASSED]
    ads = client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 0}).json()["ads"]
    assert len(ads) == 1 and ads[0]["title"] == "CANNED DRAFT" and ads[0]["body"] == "Command starts at $99 a month."
    assert ads[0]["cta_text"] == "Start free" and ads[0]["cta_url"].startswith("https://command.hemut.com/signup")


def test_draft_returns_the_pain_it_drafted(client, drafted):
    r = client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 1})
    assert r.json()["pain"] == plan_week(IFTA_WEEK)[1].brief.pain == drafted[0].pain


def test_draft_index_out_of_range_400(client, drafted):
    assert client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 99}).status_code == 400
    assert not drafted


@pytest.mark.parametrize("status", ["blocked_sensitive", "failed_validation"])
def test_blocked_and_failed_status_pass_through(client, drafted, status):
    drafted.update.update(status=status, drafts=[] if status == "blocked_sensitive" else [FAILED])
    body = client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 0}).json()
    assert body["status"] == status and body["ads"] == []


def test_usage_only_with_flag(client, drafted, monkeypatch):
    week = {"week": IFTA_WEEK.isoformat(), "index": 0}
    assert "usage" not in client.post("/api/draft", json=week).json()
    monkeypatch.setenv("SHOW_API_USE", "1")
    assert client.post("/api/draft", json=week).json()["usage"]["calls"] == 1


def test_approval_badge_flag(client, drafted):
    post = TrxckwrldPost(title="t", body="b", cta_text="c", cta_url=URL, claim_ids_used=[], requires_approval=True)
    drafted.update["drafts"] = [[DraftAttempt(attempt=0, raw_post=post, rendered_text=AD, violations=[])]]
    assert client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 0}).json()["ads"][0]["needs_approval"] is True


def test_ad_image_is_a_file_name(client, drafted, tmp_path):
    drafted.update["images"] = [AdImage(path=str(tmp_path / "01b-overview-kpi-cards-closeup.png"), caption="Cards at a glance.")]
    ad = client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 0}).json()["ads"][0]
    assert ad["image"] == "01b-overview-kpi-cards-closeup.png" and ad["caption"] == "Cards at a glance."


def test_run_uploaded_even_on_error(client, monkeypatch):
    uploaded = []

    def run_brief(brief, *, out_root):
        (out_root / "20261129-run").mkdir(parents=True)
        raise RuntimeError("API down")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "test")
    monkeypatch.setattr(api.index, "run_brief", run_brief)
    monkeypatch.setattr(server.storage, "upload_run", lambda run_dir: uploaded.append(run_dir.name))
    monkeypatch.setattr(server.storage, "sync_screenshots", lambda dest: None)
    r = client.post("/api/draft", json={"week": IFTA_WEEK.isoformat(), "index": 0})
    assert r.status_code == 502 and r.json()["error"] == "RuntimeError: API down"
    assert uploaded == ["20261129-run"]


# ---------------------------------------------------------------- screenshots

from conftest import TINY_PNG  # noqa: E402


def test_image_served_locally(client, shots_dir):
    (shots_dir / "board-a.png").write_bytes(TINY_PNG)
    r = client.get("/api/image", params={"name": "board-a.png"})
    assert r.status_code == 200 and r.content == TINY_PNG and r.headers["content-type"] == "image/png"


@pytest.mark.parametrize("name", ["../.env", "..\\.env", "a/b.png", ".."])
def test_image_rejects_path_tricks(client, name):
    assert client.get("/api/image", params={"name": name}).status_code == 400


def test_image_unknown_404(client):
    assert client.get("/api/image", params={"name": "nope.png"}).status_code == 404


def test_screenshot_exists_locally(shots_dir):
    (shots_dir / "board-a.png").write_bytes(TINY_PNG)
    assert server.storage.screenshot_exists("board-a.png") and not server.storage.screenshot_exists("nope.png")


def test_sync_screenshots_skips_when_folder_has_files(monkeypatch, tmp_path):
    (tmp_path / "x.png").write_bytes(TINY_PNG)
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "test")
    monkeypatch.setattr(server.storage, "_download_all", lambda prefix: pytest.fail("should not list Blob"))
    server.storage.sync_screenshots(tmp_path)


def test_sync_screenshots_downloads_into_empty_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "test")
    monkeypatch.setattr(server.storage, "_download_all", lambda prefix: {"screenshots/a.png": TINY_PNG})
    server.storage.sync_screenshots(tmp_path / "shots")
    assert (tmp_path / "shots" / "a.png").read_bytes() == TINY_PNG
