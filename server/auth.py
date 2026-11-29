"""The shared-phrase gate. Not real auth: anyone with the phrase gets in. proxy.ts computes the same token."""
import hashlib
import hmac
import os

from fastapi import HTTPException, Request

COOKIE = "hemut_gate"
MAX_AGE = 30 * 24 * 3600


def gate_token(phrase: str) -> str:
    # keyed by the phrase, so changing APP_PASSWORD logs everyone out
    return hmac.new(phrase.encode(), b"hemut-content-gate", hashlib.sha256).hexdigest()


def phrase() -> str | None:
    """The phrase, or None when the gate is off (local runs only). Raises 503 on Vercel without one."""
    p = os.environ.get("APP_PASSWORD")
    if not p and os.environ.get("VERCEL"):
        raise HTTPException(503, "APP_PASSWORD is not set")
    return p or None


def require_gate(request: Request) -> None:
    p = phrase()
    if p and not hmac.compare_digest(request.cookies.get(COOKIE, ""), gate_token(p)):
        raise HTTPException(401, "log in first")
