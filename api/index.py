"""The site's whole /api: one FastAPI app that Vercel runs as a single Python function.
Thin glue over the unchanged pipeline (generate, planner, modes, knowledge); never posts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the pipeline modules live at the repo root

from dotenv import load_dotenv  # noqa: E402
from fastapi import FastAPI  # noqa: E402

from knowledge.loader import load_claims  # noqa: E402

load_dotenv()  # local runs; on Vercel the env vars are set in the project
app = FastAPI()


@app.get("/api/health")
def health() -> dict:
    return {"claims": len(load_claims())}
