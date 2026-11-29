"""server/github.py against a fake GitHub (httpx.MockTransport): the code that writes to the public repo."""
import io
import json
import tarfile

import httpx
import pytest

import server.github as gh


def fake_github(monkeypatch, handler):
    monkeypatch.setenv("GITHUB_TOKEN", "test")
    monkeypatch.setattr(gh, "_client", lambda: httpx.Client(base_url=f"{gh.API}/repos/o/r", transport=httpx.MockTransport(handler)))


def tarball(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, body in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return buf.getvalue()


def test_fetch_knowledge_keeps_only_knowledge(monkeypatch, tmp_path):
    body = tarball({"o-r-abc/knowledge/claims.yaml": b"[]", "o-r-abc/knowledge/sources/x.txt": b"x",
                    "o-r-abc/research/notes.md": b"private", "o-r-abc/knowledge/../evil.txt": b"no", "o-r-abc/.env": b"KEY=1"})
    fake_github(monkeypatch, lambda req: httpx.Response(200, content=body))
    gh.fetch_knowledge("abc", tmp_path)
    got = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert got == ["knowledge/claims.yaml", "knowledge/sources/x.txt"]


def test_commit_files_makes_one_commit_on_parent(monkeypatch):
    seen = []

    def handler(req):
        seen.append((req.method, req.url.path))
        path = req.url.path
        if path.endswith("/git/commits/parent1"):
            return httpx.Response(200, json={"tree": {"sha": "basetree"}})
        if path.endswith("/git/blobs"):
            return httpx.Response(201, json={"sha": "blob-" + str(len(seen))})
        if path.endswith("/git/trees"):
            assert json.loads(req.content)["base_tree"] == "basetree"
            return httpx.Response(201, json={"sha": "newtree"})
        if path.endswith("/git/commits"):
            assert json.loads(req.content) | {} == {"message": "m", "tree": "newtree", "parents": ["parent1"]}
            return httpx.Response(201, json={"sha": "newcommit"})
        if path.endswith("/git/refs/heads/main"):
            assert json.loads(req.content) == {"sha": "newcommit", "force": False}
            return httpx.Response(200, json={})
        return httpx.Response(404)
    fake_github(monkeypatch, handler)
    assert gh.commit_files({"knowledge/a.yaml": b"a", "knowledge/b.yaml": b"b"}, "m", parent="parent1") == "newcommit"
    assert [m for m, _ in seen].count("POST") == 4 and seen[-1][0] == "PATCH"  # 2 blobs, tree, commit; then the ref


def test_ref_not_fast_forward_raises_main_moved(monkeypatch):
    def handler(req):
        if req.method == "PATCH":
            return httpx.Response(422, json={"message": "Update is not a fast forward"})
        return httpx.Response(200 if req.method == "GET" else 201, json={"sha": "s", "tree": {"sha": "t"}})
    fake_github(monkeypatch, handler)
    with pytest.raises(gh.MainMoved):
        gh.commit_files({"knowledge/a.yaml": b"a"}, "m", parent="p")


def test_github_server_error_raises(monkeypatch):
    fake_github(monkeypatch, lambda req: httpx.Response(500, json={}))
    with pytest.raises(httpx.HTTPStatusError):
        gh.commit_files({"knowledge/a.yaml": b"a"}, "m", parent="p")


def test_head_sha(monkeypatch):
    fake_github(monkeypatch, lambda req: httpx.Response(200, json={"object": {"sha": "abc"}}))
    assert gh.head_sha() == "abc"
