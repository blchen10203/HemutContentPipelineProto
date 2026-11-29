# Vercel Site Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Streamlit app with a Next.js site on Vercel (Hobby) whose `/api/*` is one Python FastAPI app over the unchanged pipeline, behind a shared-phrase gate.

**Architecture:** Next.js (App Router, TypeScript) at the repo root serves the pages. `api/index.py` is a FastAPI app that Vercel runs as one Python function; it imports `generate`, `planner`, `modes`, `knowledge` from the repo root unchanged. Small `server/` modules hold the glue: gate cookie, view shaping, Blob storage, GitHub commits. Locally, `next dev` proxies `/api/*` to `uvicorn`.

**Tech Stack:** Next.js + React + TypeScript; Python 3.12, FastAPI, `python-multipart`, `vercel` (Blob SDK), `httpx` (GitHub API); pytest with FastAPI `TestClient`.

**Spec:** `docs/superpowers/specs/2026-11-29-vercel-site-design.md`

## Global Constraints

- Never posts, never calls a platform write API. The only external writes are Vercel Blob and commits to this repo's `main`.
- `validate.py`, `schemas.py`, `prompts/`, `planner.py` and the golden tests are not changed. `pytest` passes after every task.
- The repo is public: no secret, phrase or screenshot is ever committed. `research/`, `assets/`, `.env`, `out/` stay gitignored.
- Env vars: `ANTHROPIC_API_KEY`, `APP_PASSWORD`, `GITHUB_TOKEN`, `BLOB_READ_WRITE_TOKEN`, optional `SHOW_API_USE`, `GITHUB_REPO` (default `blchen10203/HemutContentPipelineProto`).
- Hosting: Vercel Hobby, team `blchen`. No paid Vercel feature.
- Dates for Add feature come from `HEMUT_TZ = "America/Los_Angeles"` (the operator's local zone), not the server's UTC.
- Thin shell: no validation, prompt text or business rules in the TypeScript. The API returns display-ready data.
- The user creates tokens and types secret values into Vercel; the implementer asks before creating the Vercel project, the Blob store, or deploying, and never handles secret values.
- Commits go straight to `main`.

## Review Focus

1. The knowledge on the deployed site changed between "Plan" and "Draft all" (a feature was added and the site redeployed), so plan index 3 is now a different brief. Expected: the ad still shows under the pain it was actually drafted for. Pinned in Task 3: `test_draft_returns_the_pain_it_drafted`, and the UI titles each ad from the response, not the old plan.
2. The phrase was changed in Vercel while someone was logged in. Expected: their next API call gets 401 and the page sends them to `/login`. Pinned in Task 2: `test_old_cookie_rejected_after_phrase_change`.
3. The site is deployed without `APP_PASSWORD` set. Expected: everything locked, not everything open. Pinned in Task 2: `test_missing_phrase_on_vercel_locks_everything`.
4. A draft request hits the Hobby time limit and Vercel answers with a non-JSON 504. Expected: the plain "Drafting stopped" error, not a crashed page. Pinned in Task 6: the `api()` fetch helper treats any non-JSON or non-2xx reply as an error; verified by stopping the API server mid-draft in the local preview.
5. Add feature: the commit fails after `add_feature()` succeeded in the temp copy. Expected: nothing on `main`, no screenshot in Blob, a plain error. Pinned in Task 5: `test_commit_failure_uploads_no_screenshot`.

---

### Task 1: Scaffold Next.js + Python API and prove the layout deploys

**Files:**
- Create: `package.json`, `tsconfig.json`, `next.config.ts`, `app/layout.tsx`, `app/page.tsx` (placeholder), `api/index.py`, `server/__init__.py`, `vercel.json`, `tests/test_api.py`
- Modify: `pyproject.toml` (add `fastapi`, `python-multipart`, `vercel`, `uvicorn`; add `server` to packages; keep `streamlit` until Task 7), `.gitignore` (add `node_modules/`, `.next/`, `.vercel/`), `.claude/launch.json`

**Interfaces:**
- Produces: `api.index.app: FastAPI`; `GET /api/health -> {"claims": int}` (count from `load_claims()`). `ROOT` on `sys.path` so root modules import.

- [ ] **Step 1: Write the failing test** in `tests/test_api.py`

```python
from fastapi.testclient import TestClient
from api.index import app
from knowledge.loader import load_claims

def test_health_loads_knowledge():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200 and r.json() == {"claims": len(load_claims())}
```

- [ ] **Step 2:** `pytest tests/test_api.py -v` → FAIL (no module `api.index`).
- [ ] **Step 3: Implement** `api/index.py`: insert the repo root on `sys.path`, `load_dotenv()` (no override), create `app = FastAPI()`, add `/api/health`. Add `api/__init__.py` so pytest imports it.
- [ ] **Step 4:** `pytest -q` → all pass.
- [ ] **Step 5: Next.js shell.** `package.json` with `next`, `react`, `react-dom`, `typescript`, `@types/react`, `@types/node`; scripts `dev`, `build`, `start`. `next.config.ts`: in development only, rewrite `/api/:path*` to `http://127.0.0.1:8000/api/:path*`. `app/page.tsx` fetches `/api/health` and prints the count. `npm install && npm run build` → succeeds.
- [ ] **Step 6: `vercel.json`:** `functions."api/index.py"`: `maxDuration: 300`, `excludeFiles: "{tests/**,research/**,out/**,assets/**,reports/**,docs/**,node_modules/**,.venv/**}"`; rewrite `/api/(.*)` → `/api/index`.
- [ ] **Step 7: `.claude/launch.json`:** replace the Streamlit entry with `api` (`.venv/Scripts/python.exe -m uvicorn api.index:app --port 8000`) and `web` (`npm run dev`, port 3000). Start both with preview_start; the page shows the claim count.
- [ ] **Step 8: Preview deploy (ask the user first).** Create/link the Vercel project on team `blchen` to the GitHub repo, `vercel deploy` (preview). Check: `/api/health` returns the claim count (proves `knowledge/` is in the bundle), and `vercel inspect <url> --json` shows the function `timeout`. If the Hobby maximum is below 300, set `maxDuration` to that maximum and note it in the spec (one run takes 25–55 s). If the layout fails to deploy, stop and report before Task 2.
- [ ] **Step 9: Commit** `git commit -m "Scaffold Next.js site with Python API on Vercel"` and push.

### Task 2: Phrase gate

**Files:**
- Create: `server/auth.py`, `middleware.ts`, `app/login/page.tsx`
- Modify: `api/index.py`, `tests/test_api.py`

**Interfaces:**
- Produces: `server.auth.COOKIE = "hemut_gate"`; `gate_token(phrase: str) -> str` = hex HMAC-SHA256 keyed by `phrase` over `b"hemut-content-gate"`; `require_gate(request: Request) -> None` (FastAPI dependency; raises 401). `POST /api/login {"phrase": str}` → 204 + cookie, 401 on wrong phrase. Every other `/api/*` route except `/api/login` depends on `require_gate`.
- Rules: no `APP_PASSWORD` and no `VERCEL` env var → gate off (local dev). No `APP_PASSWORD` but `VERCEL` set → every gated route 503 "APP_PASSWORD is not set". Compare with `hmac.compare_digest`. Cookie: HttpOnly, SameSite=Lax, Secure, Max-Age 30 days, Path `/`.

- [ ] **Step 1: Failing tests** (monkeypatch env; `/api/health` becomes gated). Add an autouse fixture in `tests/test_api.py` that deletes `APP_PASSWORD`, `VERCEL`, `GITHUB_TOKEN`, `BLOB_READ_WRITE_TOKEN`, `SHOW_API_USE` for every test, because `api/index.py`'s `load_dotenv()` may have loaded them from a local `.env`:
  - `test_wrong_phrase_401`: login `"nope"` with `APP_PASSWORD=hemut1234` → 401, no cookie.
  - `test_right_phrase_sets_cookie_and_opens_api`: login `"hemut1234"` → 204, cookie `hemut_gate == gate_token("hemut1234")`; then `/api/health` → 200.
  - `test_no_cookie_401`: `/api/health` without cookie → 401.
  - `test_old_cookie_rejected_after_phrase_change`: cookie from `"hemut1234"`, env changed to `"other"` → 401.
  - `test_missing_phrase_on_vercel_locks_everything`: `VERCEL=1`, no `APP_PASSWORD` → `/api/health` 503.
  - `test_local_without_phrase_is_open`: neither set → 200.
- [ ] **Step 2:** `pytest tests/test_api.py -v` → new tests FAIL.
- [ ] **Step 3: Implement** `server/auth.py` and wire `require_gate` + `/api/login` into `api/index.py`.
- [ ] **Step 4:** `pytest -q` → pass.
- [ ] **Step 5: `middleware.ts`:** for every path except `/login`, `/api/*`, `/_next/*`, `/favicon.ico`: if `APP_PASSWORD` is set (or `VERCEL` is set), compute the same HMAC with Web Crypto and redirect to `/login` unless the cookie matches. `/login` page: one password field, POST to `/api/login`, on 204 go to `/`, on 401 show "Wrong phrase."
- [ ] **Step 6: Verify** in the local preview with `APP_PASSWORD` in `.env`: `/` redirects to `/login`; wrong phrase shows the message; right phrase lands on `/`.
- [ ] **Step 7: Commit** `"Add shared-phrase gate"`.

### Task 3: Plan and draft endpoints, run archive

**Files:**
- Create: `server/present.py`, `server/storage.py`
- Modify: `api/index.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `planner.plan_week(day, skipped=list)`, `generate.run_brief(brief, out_root=Path)`, `generate.usage_total`, `schemas.RunResult`.
- Produces:
  - `server.present.FORMAT` (move the label dict from `app.py`), `ad_view(text: str, needs_approval: bool, image: AdImage | None) -> dict` with keys `title, body, cta_text, cta_url, needs_approval, image (basename or None), caption`. Split rule copied from `app.show_ad`: parts on `"\n\n"`, first is title, last is `"<cta text> <url>"` split on the last space, the rest joined is body.
  - `server.present.result_view(r: RunResult) -> dict`: `{"pain", "status", "ads": [ad_view of each draft whose last attempt passed]}` plus `"usage": usage_total(r.usage)` only when `SHOW_API_USE == "1"`.
  - `server.storage.blob_enabled() -> bool` (`BLOB_READ_WRITE_TOKEN` set); `upload_run(run_dir: Path) -> None`: puts every file in `run_dir` to private Blob at `runs/<run_dir.name>/<file>`; no-op when Blob is off.
  - `GET /api/plan?week=YYYY-MM-DD` → `{"items": [{"index", "pain", "origin", "format", "hemut_feature", "reason"}], "skipped": [str]}`.
  - `POST /api/draft {"week": "YYYY-MM-DD", "index": int}` → `result_view`; rebuilds `plan_week(week)` and drafts `items[index].brief`; 400 on an index out of range; `out_root` is `/tmp/runs` when Blob is on, else `generate.OUT`; `upload_run` runs in `finally`; a raised error returns 502 `{"error": "<Type>: <msg>"}`.

- [ ] **Step 1: Failing tests** (monkeypatch `api.index.run_brief` with a canned `RunResult` like `tests/test_app.py`'s `RESULT`; fixed week `datetime.date(2026, 10, 12)`):
  - `test_plan_for_fixed_week`: items match `plan_week(IFTA_WEEK)` pains in order; `skipped` is a list.
  - `test_draft_returns_only_passed_ads`: a result with one passing and one failing draft → one ad, title `"CANNED DRAFT"`, `cta_url` starts with `https://command.hemut.com/signup`.
  - `test_draft_returns_the_pain_it_drafted`: response `pain` equals `items[index].brief.pain`.
  - `test_draft_index_out_of_range_400`.
  - `test_blocked_and_failed_status_pass_through`: statuses `blocked_sensitive` and `failed_validation` come back with `ads == []`.
  - `test_usage_only_with_flag`: no `usage` key by default; present with `SHOW_API_USE=1`.
  - `test_run_uploaded_even_on_error`: `run_brief` raises after creating the run dir → 502 with `error`, and `upload_run` was called with that dir.
  - `test_approval_badge_flag`: a draft whose `raw_post.requires_approval` is true → `needs_approval: true`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `server/present.py`, `server/storage.py` (`vercel.blob.put_blob(..., access="private", allow_overwrite=True)`), the two routes.
- [ ] **Step 4:** `pytest -q` → pass.
- [ ] **Step 5: Commit** `"Plan and draft API with Blob run archive"`.

### Task 4: Screenshots from private Blob

**Files:**
- Create: `scripts/upload_screenshots.py`
- Modify: `generate.py` (one line), `server/storage.py`, `api/index.py`, `tests/test_api.py`, `tests/test_generate.py`

**Interfaces:**
- Produces:
  - `generate.SCREENSHOTS = Path(os.environ.get("SCREENSHOTS_DIR") or ROOT / "assets" / "screenshots")`. On Vercel `SCREENSHOTS_DIR=/tmp/screenshots`, so `_write_run`'s relative image link from `/tmp/runs/<id>/` resolves to Blob `screenshots/<name>` with no other change.
  - `server.storage.sync_screenshots(dest: Path) -> None`: when Blob is on and `dest` has no files yet, download every blob under `screenshots/` into `dest`. Called at the start of `/api/draft` and `/api/knowledge`.
  - `server.storage.screenshot_exists(name: str) -> bool` (Blob when on, else `generate.SCREENSHOTS / name`).
  - `GET /api/image?name=<file>` (gated): bytes with the right content type from Blob, or from `generate.SCREENSHOTS` when Blob is off; 404 for an unknown name; reject any `name` containing `/` or `\` or `..` with 400.
  - `scripts/upload_screenshots.py`: reads `.env`, uploads `generate.RANDOM_SCREENSHOTS` plus every file named in `features.yaml` that exists in `assets/screenshots/` to Blob `screenshots/<name>`; prints what it uploaded and what was missing.

- [ ] **Step 1: Failing tests:** `test_screenshots_dir_env_override` (reload `generate` with `SCREENSHOTS_DIR`); `test_image_served_locally` (tmp file in a monkeypatched `SCREENSHOTS`); `test_image_rejects_path_tricks` (`../.env` → 400); `test_image_unknown_404`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** `pytest -q` → pass.
- [ ] **Step 5: Create the Blob store (ask first):** private store connected to the project (`vercel blob create-store hemut-content --access private`). The user copies `BLOB_READ_WRITE_TOKEN` into `.env`; run `python scripts/upload_screenshots.py`; confirm the expected names were uploaded.
- [ ] **Step 6: Commit** `"Serve screenshots from private Blob"`.

### Task 5: Knowledge endpoint and Add feature that commits to main

**Files:**
- Create: `server/github.py`
- Modify: `api/index.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `knowledge.add_feature.add_feature(f, *, root, today) -> (fid, changed_paths_relative_to_root)`, `NewFeature`, the loaders.
- Produces:
  - `server.github.MainMoved(Exception)`; `head_sha() -> str`; `fetch_knowledge(sha: str, dest: Path) -> None` (downloads the repo tarball at `sha` and extracts only `knowledge/` into `dest/knowledge`); `commit_files(files: dict[str, bytes], message: str, parent: str) -> str` (blobs → tree on `parent`'s tree → commit → `PATCH refs/heads/main` with `force: false`; a 422 "not a fast forward" raises `MainMoved`). All calls use `GITHUB_TOKEN` and `GITHUB_REPO` via `httpx`.
  - `GET /api/knowledge` → `{"seasons", "features", "claims", "audiences": [{"id", "label"}]}` with the same columns as today's Knowledge tab (`app.py` lines 150–162).
  - `POST /api/feature` (multipart: the `NewFeature` fields, `wordings` as three fields, `audiences` repeated, optional `screenshot` file + `caption`) → 200 `{"message": "Saved. It will be usable in about a minute, once the site redeploys."}` or 400 `{"error": <first pydantic msg or ValueError text>}`; 413 `{"error": "screenshot: keep it under 4 MB"}` above 4 MB.
  - Flow with `GITHUB_TOKEN` set: `head_sha` → fresh temp root → `fetch_knowledge` → reject if `screenshot_exists(name)` → `add_feature(f, root=tmp, today=now(HEMUT_TZ).date())` → `commit_files({p.as_posix(): (tmp / p).read_bytes() for p in changed}, f"Add feature {fid} (verified by {f.verified_by})", parent=head)`; on `MainMoved` repeat the whole flow once, then 409 `{"error": "Someone else saved at the same moment. Try again."}`; only after the commit, upload `tmp/assets/screenshots/<name>` to Blob `screenshots/<name>`.
  - Without `GITHUB_TOKEN`: `add_feature(f)` on the working tree as today; message lists the changed files as `app.py` does now.

- [ ] **Step 1: Failing tests** (fake `server.github` functions and Blob; `fetch_knowledge` fake copies the repo's real `knowledge/` into `dest`; `snapshot` faked as in `tests/test_add_feature.py`):
  - `test_feature_commits_every_changed_file_once`: one `commit_files` call whose keys are exactly `add_feature`'s changed paths (claims, features, bridge_map, fact_sheet, the snapshot files) with `parent` = head; screenshot uploaded after.
  - `test_feature_validation_error_400_no_commit`: bad `verified_by` → 400 `"write it as 'Name (Role)'"`, no commit.
  - `test_main_moved_retries_once_then_409`: `commit_files` raises `MainMoved` twice → 409, `fetch_knowledge` called twice, no upload.
  - `test_commit_failure_uploads_no_screenshot`: `commit_files` raises `httpx.HTTPError` → 502 error, no upload.
  - `test_duplicate_screenshot_rejected`: `screenshot_exists` true → 400, no commit.
  - `test_oversized_screenshot_413`.
  - `test_local_mode_writes_working_tree`: no token → `add_feature` called with the default root (monkeypatched).
  - `test_knowledge_tables_shape`: keys and one claim row's columns.
  - `test_feature_date_uses_hemut_tz`: freeze UTC at `2026-11-30T03:00Z` → `today == date(2026, 11, 29)`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `server/github.py` and the routes. Keep `HEMUT_TZ` in `api/index.py`.
- [ ] **Step 4:** `pytest -q` → pass.
- [ ] **Step 5: Commit** `"Knowledge API; Add feature commits to main"`.

### Task 6: The pages

**Files:**
- Create: `app/page.tsx` (replace placeholder), `app/api.ts`, `app/components/ManualPost.tsx`, `WeeklyPlan.tsx`, `Knowledge.tsx`, `AddFeatureForm.tsx`, `Ad.tsx`, `app/globals.css`

**Interfaces:**
- Consumes: the routes from Tasks 2–5 exactly as specified there.
- Produces: `api<T>(path: string, init?: RequestInit): Promise<T>` in `app/api.ts`: on 401 → `location.href = "/login"`; on non-2xx or non-JSON body → throws `Error` with the `error` field if present, else `"HTTP <status>"`.

- [ ] **Step 1: Build the page** with three tabs, same labels as today: "Manual post", "Weekly plan", "Knowledge"; header "Hemut content pipeline" and caption "Drafts for human review only. Nothing is posted."
  - Manual post: title, body, button text, link; "Create post" shows exactly what was typed (button text falls back to the link; no link → bold button text only). No API call.
  - Weekly plan: date (default today), "Plan", "Draft all". Plan lists `n. pain`, `origin · format · Hemut answer: hemut_feature`, `Why: reason`, then "Left out" lines. Draft all fires one `/api/draft` per item in parallel, shows "Drafting the week: k ads ready", and renders each result under its returned `pain` as it arrives. Changing the date clears plan and drafts. Error → "Status: error. Drafting stopped before it finished. Anything done so far was saved for review." with the message in a collapsed details element. `blocked_sensitive` → "Blocked: sensitive topic. A human decides whether to write about this."; `failed_validation` → "No draft passed the review checks this time. Run it again."; usage line when present.
  - Ad: "Approval needed" badge, image via `/api/image?name=` (max height ~450 px) with caption, title, body, CTA link `text →`.
  - Knowledge: Seasons, Features, Claims tables, then the Add feature form with today's labels (`app.py` lines 167–180); client rejects a screenshot over 4 MB; shows the returned message or error.
- [ ] **Step 2:** `npm run build` → no type errors.
- [ ] **Step 3: Verify in the local preview** (api + web): log in; Plan for 2026-10-12 lists the IFTA brief first; Draft all on a real key produces ads with images; Manual post shows text exactly as typed including `$99`; stop the API server mid-draft → the plain error shows, page still works; Knowledge tables load. Screenshot as proof.
- [ ] **Step 4: Commit** `"Next.js pages for the three tabs"`.

### Task 7: Remove Streamlit, update docs, deploy

**Files:**
- Delete: `app.py`, `.streamlit/`, `tests/test_app.py`
- Modify: `pyproject.toml` (drop `streamlit`), `README.md` (setup: `npm install`, run api + web, deploy notes), `.env.example` (all env vars from Global Constraints, commented), `CLAUDE.md` (per the spec's "CLAUDE.md updates"; the `app.py` lines in Layout and Conventions become `app/` + `api/index.py` + `server/`), `knowledge/add_feature.py` (the `shortcut: no lock` comment now points at the commit's fast-forward check)

- [ ] **Step 1:** Delete and edit. `grep -rn "streamlit\|app.py" --include=*.py --include=*.md --include=*.toml .` shows only historical docs under `docs/`.
- [ ] **Step 2:** `pytest -q` → pass; `npm run build` → pass.
- [ ] **Step 3: Commit and push** `"Retire the Streamlit app"`.
- [ ] **Step 4: Production deploy (ask first).** The user sets `ANTHROPIC_API_KEY`, `APP_PASSWORD`, `GITHUB_TOKEN` (fine-grained, contents write on this repo only), `SCREENSHOTS_DIR=/tmp/screenshots` in Vercel; Blob token is already linked. Push to `main` deploys. Check on the production URL: `/` → `/login`; log in; plan and one real draft with an image; `runs/<id>/meta.json` appears in Blob.
- [ ] **Step 5: Add feature end to end (ask the user first; it adds a real fact).** Either the user adds a real feature, or skip and note it. If run: one commit on `main` authored by the token's account, Vercel deploys it, and the feature appears in the Knowledge tab about a minute later.
