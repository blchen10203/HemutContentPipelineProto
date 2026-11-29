"""The site's whole /api: one FastAPI app that Vercel runs as a single Python function.
Thin glue over the unchanged pipeline (generate, planner, modes, knowledge); never posts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the pipeline modules live at the repo root

from dotenv import load_dotenv  # noqa: E402
import datetime  # noqa: E402
import hmac  # noqa: E402
import mimetypes  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from knowledge.loader import load_claims  # noqa: E402
import generate  # noqa: E402
from generate import run_brief  # noqa: E402
from planner import plan_week  # noqa: E402
from server import storage  # noqa: E402
from server.auth import COOKIE, MAX_AGE, gate_token, phrase, require_gate  # noqa: E402
from server.present import plan_view, result_view  # noqa: E402

load_dotenv()  # local runs; on Vercel the env vars are set in the project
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
            for run_dir in out_root.iterdir():
                storage.upload_run(run_dir)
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


app.include_router(gated)  # last, after every gated route is declared
