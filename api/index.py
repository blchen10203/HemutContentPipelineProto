"""The site's whole /api: one FastAPI app that Vercel runs as a single Python function.
Thin glue over the unchanged pipeline (generate, planner, modes, knowledge); never posts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the pipeline modules live at the repo root

from dotenv import load_dotenv  # noqa: E402
import hmac  # noqa: E402

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from knowledge.loader import load_claims  # noqa: E402
from server.auth import COOKIE, MAX_AGE, gate_token, phrase, require_gate  # noqa: E402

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


app.include_router(gated)  # last, after every gated route is declared
