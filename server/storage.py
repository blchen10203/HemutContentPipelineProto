"""Private Vercel Blob: run records under runs/, screenshots under screenshots/. Off (no-ops) without BLOB_READ_WRITE_TOKEN.
asyncio.run per call is safe only because every caller is a sync route (worker thread, no running loop): keep routes `def`."""
import asyncio
import os
import threading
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


_sync_lock = threading.Lock()
SYNCED = ".synced"  # written last, so a half-finished download is retried, never trusted


def sync_screenshots(dest: Path) -> None:
    """Fill dest from Blob screenshots/ once per warm instance (dest is /tmp/screenshots on Vercel).
    Concurrent callers wait for the whole set instead of picking from a partial folder."""
    if not blob_enabled():
        return
    with _sync_lock:
        if (dest / SYNCED).is_file():
            return
        dest.mkdir(parents=True, exist_ok=True)
        for pathname, body in _download_all("screenshots/").items():
            (dest / Path(pathname).name).write_bytes(body)
        (dest / SYNCED).touch()


def screenshot_exists(name: str) -> bool:
    if blob_enabled():
        try:
            asyncio.run(blob.head_blob(f"screenshots/{name}"))
            return True
        except blob.BlobNotFoundError:
            return False
    return (generate.SCREENSHOTS / name).is_file()
