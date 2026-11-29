"""Private Vercel Blob: run records under runs/, screenshots under screenshots/. Off (no-ops) without BLOB_READ_WRITE_TOKEN."""
import asyncio
import os
from pathlib import Path

from vercel import blob


def blob_enabled() -> bool:
    return bool(os.environ.get("BLOB_READ_WRITE_TOKEN"))


def put(pathname: str, body: bytes) -> None:
    asyncio.run(blob.put_blob(pathname, body, access="private", allow_overwrite=True))


def upload_run(run_dir: Path) -> None:
    """Archive one run folder (result.json, meta.json, draft-N.md) at runs/<run id>/."""
    if not blob_enabled():
        return
    for f in sorted(run_dir.iterdir()):
        if f.is_file():
            put(f"runs/{run_dir.name}/{f.name}", f.read_bytes())
