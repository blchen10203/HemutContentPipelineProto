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


# Any of these means the code runs hosted; checked as a set so one missing variable cannot open the site.
HOSTED = ("VERCEL", "VERCEL_ENV", "VERCEL_URL", "VERCEL_REGION", "AWS_LAMBDA_FUNCTION_NAME")


def hosted() -> bool:
    return any(os.environ.get(k) for k in HOSTED)


def phrase() -> str | None:
    """The phrase, or None when the gate is off (local runs only). Raises 503 when hosted without one."""
    p = os.environ.get("APP_PASSWORD")
    if not p and hosted():
        raise HTTPException(503, "APP_PASSWORD is not set")
    return p or None


def require_gate(request: Request) -> None:
    p = phrase()
    if p and not hmac.compare_digest(request.cookies.get(COOKIE, ""), gate_token(p)):
        raise HTTPException(401, "log in first")
