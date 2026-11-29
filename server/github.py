"""Add feature's commits: read knowledge/ at main's head, write every changed file as one commit on main.
Uses GITHUB_TOKEN (fine-grained, contents write on this repo only) and GITHUB_REPO."""
import base64
import io
import os
import tarfile
from pathlib import Path

import httpx

API = "https://api.github.com"


class MainMoved(Exception):
    """main moved since head_sha(): someone else saved first."""


def _repo() -> str:
    return os.environ.get("GITHUB_REPO", "blchen10203/HemutContentPipelineProto")


def _client() -> httpx.Client:
    return httpx.Client(base_url=f"{API}/repos/{_repo()}", timeout=30, follow_redirects=True, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"})


def head_sha() -> str:
    with _client() as c:
        r = c.get("/git/ref/heads/main")
        r.raise_for_status()
        return r.json()["object"]["sha"]


def fetch_knowledge(sha: str, dest: Path) -> None:
    """Extract knowledge/ of commit sha into dest/knowledge (the deployed copy can be older than main)."""
    with _client() as c:
        r = c.get(f"/tarball/{sha}")
        r.raise_for_status()
    with tarfile.open(fileobj=io.BytesIO(r.content), mode="r:gz") as tar:
        for m in tar.getmembers():
            _, _, rel = m.name.partition("/")  # drop the "<owner>-<repo>-<sha>/" top folder
            if m.isfile() and rel.startswith("knowledge/") and ".." not in Path(rel).parts:
                out = dest / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(tar.extractfile(m).read())


def commit_files(files: dict[str, bytes], message: str, parent: str) -> str:
    """One commit on top of parent with these files; main moves only if it is still at parent."""
    with _client() as c:
        base_tree = _ok(c.get(f"/git/commits/{parent}"))["tree"]["sha"]
        tree = [{"path": path, "mode": "100644", "type": "blob",
                 "sha": _ok(c.post("/git/blobs", json={"content": base64.b64encode(body).decode(), "encoding": "base64"}))["sha"]}
                for path, body in files.items()]
        new_tree = _ok(c.post("/git/trees", json={"base_tree": base_tree, "tree": tree}))["sha"]
        commit = _ok(c.post("/git/commits", json={"message": message, "tree": new_tree, "parents": [parent]}))["sha"]
        r = c.patch("/git/refs/heads/main", json={"sha": commit, "force": False})
        if r.status_code == 422:  # not a fast forward: main moved
            raise MainMoved()
        r.raise_for_status()
        return commit


def _ok(r: httpx.Response) -> dict:
    r.raise_for_status()
    return r.json()
