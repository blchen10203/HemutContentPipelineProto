"""The site's whole /api: one FastAPI app that Vercel runs as a single Python function.
Thin glue over the unchanged pipeline (generate, planner, modes, knowledge); never posts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the pipeline modules live at the repo root

from dotenv import load_dotenv  # noqa: E402
import datetime  # noqa: E402
import os  # noqa: E402
import hmac  # noqa: E402
import mimetypes  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

import httpx  # noqa: E402

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Response, UploadFile  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, ValidationError  # noqa: E402

from knowledge.add_feature import NewFeature, add_feature  # noqa: E402
from knowledge.loader import load_audiences, load_claims, load_features, load_seasons  # noqa: E402
import generate  # noqa: E402
from generate import run_brief  # noqa: E402
from planner import plan_week  # noqa: E402
from server import github, storage  # noqa: E402
from server.auth import COOKIE, MAX_AGE, gate_token, phrase, require_gate  # noqa: E402
from server.present import plan_view, result_view  # noqa: E402

load_dotenv()  # local runs; on Vercel the env vars are set in the project
HEMUT_TZ = "America/Los_Angeles"  # dates for snapshots and checked: the operator's zone, not the server's UTC
MAX_SHOT = 4 * 1024 * 1024  # under Vercel's ~4.5 MB request-body limit
SAVED = "Saved. It will be usable in about a minute, once the site redeploys."

app = FastAPI()
gated = APIRouter(dependencies=[Depends(require_gate)])  # every route but /api/login


class Login(BaseModel):
    phrase: str


@app.post("/api/login", status_code=204)
def login(body: Login, response: Response) -> None:
    p = phrase()
    if p and not hmac.compare_digest(body.phrase, p):
        raise HTTPException(401, "wrong phrase")
    response.set_cookie(COOKIE, gate_token(p or ""), max_age=MAX_AGE, httponly=True, secure=True, samesite="lax", path="/")


@gated.get("/api/health")
def health() -> dict:
    return {"claims": len(load_claims())}


@gated.get("/api/plan")
def plan(week: datetime.date) -> dict:
    skipped: list[str] = []
    items = plan_week(week, skipped=skipped)
    return {"items": [plan_view(i, item) for i, item in enumerate(items)], "skipped": skipped}


class DraftRequest(BaseModel):
    week: datetime.date
    index: int


@gated.post("/api/draft")
def draft(req: DraftRequest):
    # The server rebuilds the plan, so the browser can only pick an item, never send a Brief of its own.
    items = plan_week(req.week)
    if not 0 <= req.index < len(items):
        raise HTTPException(400, f"no plan item {req.index} for the week of {req.week}")
    # Own folder per request (requests can share a warm instance); sits next to SCREENSHOTS_DIR in /tmp, so each
    # draft-N.md's ../../screenshots/<name> link still resolves inside Blob.
    storage.sync_screenshots(generate.SCREENSHOTS)  # pick_image needs the files on disk
    out_root = Path(tempfile.mkdtemp(prefix="runs-")) if storage.blob_enabled() else generate.OUT
    try:
        return result_view(run_brief(items[req.index].brief, out_root=out_root))
    except Exception as e:
        return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=502)
    finally:
        if storage.blob_enabled():
            try:  # the archive must never cost the person the drafts they already paid for
                for run_dir in out_root.iterdir():
                    storage.upload_run(run_dir)
            except Exception as e:
                print(f"run archive upload failed: {type(e).__name__}: {e}", file=sys.stderr)
            finally:
                shutil.rmtree(out_root, ignore_errors=True)


@gated.get("/api/image")
def image(name: str) -> Response:
    if not name or name != Path(name).name or "\\" in name or name in (".", ".."):
        raise HTTPException(400, "not a file name")
    storage.sync_screenshots(generate.SCREENSHOTS)
    path = generate.SCREENSHOTS / name
    if not path.is_file():
        raise HTTPException(404, "no such screenshot")
    return Response(path.read_bytes(), media_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
                    headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


@gated.get("/api/knowledge")
def knowledge_tables() -> dict:
    storage.sync_screenshots(generate.SCREENSHOTS)
    return {
        "seasons": [{"id": s.id, "window": f"{s.start} to {s.end}", "lead days": s.lead_days,
                     "verified": s.verified_by or "UNVERIFIED", "source": s.source_url} for s in load_seasons()],
        "features": [{"id": f.id, "label": f.label, "claims": ", ".join(f.claim_ids),
                      "screenshots": f"{sum((generate.SCREENSHOTS / x.file).exists() for x in f.screenshots)} of {len(f.screenshots)}"}
                     for f in load_features().values()],
        "claims": [{"id": c.id, "type": c.type, "approval": "needs approval" if c.requires_approval else "",
                    "wording": " | ".join(c.phrasings) or "(record only)", "checked": str(c.checked), "source": c.source_url}
                   for c in load_claims().values()],
        "audiences": [{"id": a.id, "label": a.label} for a in load_audiences().values()],
    }


def hemut_today(now: datetime.datetime | None = None) -> datetime.date:
    return (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(ZoneInfo(HEMUT_TZ)).date()


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@gated.post("/api/feature")
def feature(name: str = Form(""), does: str = Form(""), url: str = Form(""), wordings: list[str] = Form([]),
            verified_by: str = Form(""), pain: str = Form(""), audiences: list[str] = Form([]), caption: str = Form(""),
            screenshot: UploadFile | None = File(None)):
    shot = screenshot.file.read() if screenshot and screenshot.filename else None
    if shot and len(shot) > MAX_SHOT:
        return _error(413, "screenshot: keep it under 4 MB")
    try:
        f = NewFeature(name=name, does=does, url=url, wordings=wordings, verified_by=verified_by, pain=pain,
                       audiences=audiences, screenshot=shot, caption=caption or None,
                       screenshot_ext=screenshot.filename.rsplit(".", 1)[-1].lower() if shot else None)
    except ValidationError as e:
        return _error(400, e.errors()[0]["msg"])
    try:
        if not os.environ.get("GITHUB_TOKEN"):  # local: the working tree, as the Streamlit form did
            _, changed = add_feature(f)
            return {"message": "Live: the next Mode B week can use it. Commit these files: "
                               + ", ".join(p.as_posix() for p in changed)}
        saved = _save_to_main(f)
        return {"message": saved} if saved else _error(409, "Someone else saved at the same moment. Try again.")
    except ValueError as e:
        return _error(400, str(e))
    except httpx.HTTPError as e:
        return _error(502, f"Could not save to GitHub: {e}")


def _save_to_main(f: NewFeature) -> str | None:
    """add_feature() on a temp copy of knowledge/ at main's head, then one commit. Returns the message for the
    person, or None if main moved twice."""
    shot = f"{f.id}.{f.screenshot_ext}" if f.screenshot else None
    for _ in range(2):  # main moved under us: start again from the new head, once
        head = github.head_sha()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            github.fetch_knowledge(head, root)
            if shot and storage.screenshot_exists(shot):
                raise ValueError(f"screenshot: {shot} already exists")
            fid, changed = add_feature(f, root=root, today=hemut_today())
            try:
                github.commit_files({p.as_posix(): (root / p).read_bytes() for p in changed},
                                    f"Add feature {fid} (verified by {f.verified_by})", parent=head)
            except github.MainMoved:
                continue
            if shot:  # only after the commit, so a failed save leaves no orphan screenshot
                try:
                    storage.put(f"screenshots/{shot}", (root / "assets" / "screenshots" / shot).read_bytes())
                except Exception as e:  # the feature is on main already: say so, or a retry would look like a duplicate
                    return (f"Saved, but the screenshot {shot} did not upload ({e}). "
                            "The feature works without it; add the image by hand later.")
            return SAVED
    return None


app.include_router(gated)  # last, after every gated route is declared
