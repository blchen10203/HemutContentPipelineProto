"""Private Vercel Blob: run records under runs/, screenshots under screenshots/. Off (no-ops) without BLOB_READ_WRITE_TOKEN."""
import asyncio
import os
from pathlib import Path

from vercel import blob

import generate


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


def _download_all(prefix: str) -> dict[str, bytes]:
    async def go():
        names = [b.pathname async for b in blob.query_blobs(prefix=prefix)]
        return {n: (await blob.get_blob(n, access="private")).body for n in names}
    return asyncio.run(go())


def sync_screenshots(dest: Path) -> None:
    """Fill dest from Blob screenshots/ once per warm instance (dest is /tmp/screenshots on Vercel)."""
    if not blob_enabled() or (dest.is_dir() and any(dest.iterdir())):
        return
    dest.mkdir(parents=True, exist_ok=True)
    for pathname, body in _download_all("screenshots/").items():
        (dest / Path(pathname).name).write_bytes(body)


def screenshot_exists(name: str) -> bool:
    if blob_enabled():
        try:
            asyncio.run(blob.head_blob(f"screenshots/{name}"))
            return True
        except blob.BlobNotFoundError:
            return False
    return (generate.SCREENSHOTS / name).is_file()
