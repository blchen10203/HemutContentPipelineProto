# Move the app from Streamlit to a Vercel site

Date: 2026-11-29. Status: approved 2026-11-29. Hosting: Vercel Hobby, `blchen` team.

## Why

Hemut is no longer posting on the Trxckwrld forum. The pipeline becomes a website that Hemut staff open from a shared
link, so nobody has to install Python or run `streamlit run app.py` on their own machine. Streamlit does not fit
Vercel (long-lived websocket sessions, disk wiped between requests), so the Streamlit shell is replaced and the
Python core stays.

## Goals

- One URL, hosted on Vercel, that anyone at Hemut with the link and the shared phrase can use.
- The same three screens as today's `app.py`: Manual post (Mode A), Weekly plan (Mode B), Knowledge (tables + Add feature).
- Add feature updates the knowledge pool for everyone, with no review step: knowing the phrase is the permission.
- Same drafts, same validator, same golden tests, same `meta.json` record as today.

## Non-goals

- Real accounts, per-user logins, roles. The phrase is a speed bump, not security.
- Posting anywhere. Still never posts, never calls a platform write API.
- Run history browsing in the UI (today's app does not have it either). Runs are archived, not shown.
- Any change to prompts, validator rules or the planner. The legal-checks work is a separate project that comes after this one.
- Rewriting the Python core in TypeScript.

## Anti-goals (a failure even if it works)

- The validator or golden tests are changed, weakened or bypassed to make the move easier.
- The shared phrase, the Anthropic key, a GitHub token or any staging screenshot ends up in the public GitHub repo.
- Two people adding features at the same moment silently overwrite each other's facts.
- A half-applied Add feature (some knowledge files changed, others not) reaches `main`.

## Constraints

- **The GitHub repo is public** (`blchen10203/HemutContentPipelineProto`). Everything committed is public. Screenshots
  (`assets/`, staging images with a customer's tenant name painted over) must never be committed; `research/` and `.env`
  stay gitignored as today.
- **Vercel plan: the free Hobby plan for now** (user's decision, 2026-11-29), on the personal `blchen` team. Hobby's
  terms are for personal, non-commercial use; moving to a Pro team later is a settings change, not a redesign.
  Function time limits must allow one brief's run (25-55 s measured in `reports/eval_2026-10-27_after.txt`): set
  `maxDuration` to Hobby's maximum and confirm with `vercel inspect <url> --json` on the first preview deploy. Stay
  inside Hobby's free Blob and function usage; nothing in this design needs a paid feature (the phrase gate replaces
  Vercel's paid Password Protection).
- **Who does what on the accounts:** the user creates or upgrades the Vercel team, creates the GitHub token and types
  secrets into Vercel's env-var settings. The builder may create the Vercel project, link the repo, create the private
  Blob store and deploy through the Vercel CLI/MCP once the team exists, asking before each of those steps. The builder
  never handles secret values.
- Vercel functions keep nothing on disk between requests; only `/tmp` is writable during a request.
- CLAUDE.md conventions still hold: thin shell (no business logic, validation or prompt text in the frontend), knowledge
  is always loaded, facts only from `knowledge/`, `meta.json` on every run, `pytest` before `validate.py`/`schemas.py` changes are done.
- Commits go straight to `main` (project convention).

## Approaches considered

1. **Next.js frontend + Python backend on Vercel, knowledge stays in git (picked).** The Streamlit pages become Next.js
   pages. `generate.py`, `validate.py`, `planner.py`, `modes/`, `knowledge/` run unchanged as Python functions. Add
   feature commits straight to `main`; Vercel redeploys and the new feature is live in about a minute. Keeps the
   validator and golden tests untouched and keeps a git history of every fact.
2. **Same, but knowledge lives in Vercel Blob.** New features usable instantly, but facts leave git (no history), the
   knowledge-file tests must read from Blob, and local copies drift.
3. **Full TypeScript rewrite.** One language, but the validator regexes, schemas and golden tests must all be re-ported
   and re-proven: the riskiest code to touch.

Chosen by the user: 1. The cost is the ~1-minute wait before a new feature is usable.

## Design

### Shape

```
Browser (Next.js pages)
  ├─ /login                 phrase page
  ├─ /                      Manual post | Weekly plan | Knowledge  (same tabs as app.py)
  └─ calls Python functions:
       GET  /api/plan?week=YYYY-MM-DD   -> plan_week(): plan items + "left out" lines
       POST /api/draft  {plan item}     -> run_brief() for ONE brief -> RunResult (passed drafts, images, usage)
       GET  /api/knowledge              -> seasons, features, claims tables, audiences (for the form)
       POST /api/feature {form + image} -> add_feature() then one commit to main
       GET  /api/image?name=...         -> a screenshot from private Blob (or a short-lived signed URL)
```

### Phrase gate

- A `/login` page with one field. The phrase is the `APP_PASSWORD` environment variable on Vercel, never in the repo.
- A correct phrase sets an HttpOnly, Secure cookie holding a value derived from the phrase (e.g. an HMAC of a fixed
  string keyed by `APP_PASSWORD`), so changing the phrase logs everyone out. Compare in constant time.
- Every page redirects to `/login` without the cookie. **Every Python endpoint also checks the cookie itself** and
  returns 401 without it, so the API (which spends Anthropic credit and writes to GitHub) is never open even if the
  page-level check misses a route.

### Weekly plan and drafting

- "Plan" calls `/api/plan`. "Draft all" sends one `/api/draft` request per plan item, in parallel from the browser.
  The request carries the week and the item's position; the server rebuilds the plan and drafts that item, so a
  hand-made Brief from the browser can never reach the pipeline (builder's call).
  Each request runs one brief end to end (angles, draft, validate, retries) and returns when done, so no single function
  runs the whole week, and progress is "3 of 5 ads ready" as each request finishes (today's app shows the same count).
- What is shown per ad is unchanged: only drafts that passed validation, the Approval needed badge, the image with its
  caption, title, body, CTA link. A failed brief shows "No draft passed the review checks this time. Run it again.";
  a sensitive brief shows the blocked message; an error shows the plain error with details folded away.
- The API-use caption stays behind `SHOW_API_USE=1`.
- Plan results and drafts live in the browser for the session, like `st.session_state` today. Changing the week clears them.

### Run records

- `run_brief` writes its run folder to `/tmp/runs/<id>/` (pass `out_root`), then the endpoint uploads `result.json`,
  `meta.json` and `draft-N.md` to private Vercel Blob under `runs/<id>/`. This replaces `out/runs/` as the archive.
  `meta.json` keeps every field CLAUDE.md requires. Upload happens in a `finally`, so an errored run is still archived.
- The `draft-N.md` image link points at the screenshot's Blob path instead of a relative local path.

### Screenshots

- The reviewed screenshots (`generate.RANDOM_SCREENSHOTS` and those listed in `features.yaml`) are uploaded once to
  a private Vercel Blob store (`access="private"`; the `vercel` Python SDK has `put_blob` / `get_blob`) under
  `screenshots/`. They are never committed (public repo).
- The Add feature form caps an uploaded screenshot below Vercel's ~4.5 MB request-body limit (builder's call; today's
  screenshots are all under 1 MB).
- `pick_image` currently checks files on disk in `assets/screenshots/`. On Vercel it must see the Blob listing instead
  (e.g. the function downloads the screenshots it needs to `/tmp/screenshots/` and points `SCREENSHOTS` there, or the
  existence check reads the Blob listing). Locally, `assets/screenshots/` keeps working as today.
- The browser shows images through `/api/image` (phrase-gated) or a short-lived signed URL, never a public Blob URL.

### Add feature

- The form fields, checks and error messages are exactly today's (`knowledge.add_feature.NewFeature`, `add_feature()`):
  hemut.com snapshot, verified_by "Name (Role)", wordings, pain, readers, optional screenshot and caption.
- On the server: copy `knowledge/` to `/tmp`, run `add_feature()` against that copy (it already snapshots the URL,
  appends claims/feature/bridge/caption, regenerates `fact_sheet.md` and rolls back on failure), then commit **all
  changed files as one commit** to `main` through the GitHub API (blobs, tree, commit, then update the ref only if `main`
  is still at the commit it started from). If `main` moved, re-run on a fresh copy of `main` once; if it still fails, tell
  the user to try again. Nothing reaches `main` unless every file does.
- The screenshot goes to Blob `screenshots/`, not the commit; `features.yaml` lists its file name as today.
- The token is a fine-grained GitHub token with contents write on this one repo only, stored as a Vercel env var. It
  belongs to the repo owner's account (`blchen10203`), which must be a member of the Vercel team that hosts the site;
  otherwise Vercel can refuse to deploy commits by that author and new features would land on `main` but never go live.
  Check this on the first real Add feature run.
- The screenshot is uploaded to Blob only after the commit succeeds, and its name is checked against Blob for
  duplicates (builder's call).
- With no `GITHUB_TOKEN` set (local use), Add feature writes to the working tree exactly as today (builder's call).
- Success message: "Saved. It will be usable in about a minute, once the site redeploys." (replaces the old "commit
  these files" text).
- Commit message names the feature and the verified_by person, so `git log knowledge/` shows who added what.
- Anyone working locally must `git pull` before editing knowledge files, because the site now commits to `main`.

### Manual post (Mode A)

- Pure frontend: the typed title, body, button text and link shown exactly as typed. No API call, no validator, nothing
  saved, as today.

### Local use

- `cli.py` and `pytest` keep working with no Vercel services: local runs still write to `out/runs/` and read
  `assets/screenshots/`. Blob and GitHub are used only when their env vars are set.
- A local dev command runs the Next.js site against the Python functions (e.g. `vercel dev`), added to
  `.claude/launch.json`.

### Removed

- `app.py`, the `streamlit` dependency, `.streamlit/`, and the Streamlit `AppTest` tests in `tests/test_app.py`
  (their behaviors move to tests of the new API layer and site, below).

### Tests

- Existing tests for `validate.py`, `schemas.py`, golden outputs, planner, generate, loader, add_feature keep passing unchanged.
- New pytest tests for each Python endpoint with the Anthropic client, Blob and GitHub faked: 401 without the cookie;
  plan for a fixed week; draft returns only passed drafts; run files uploaded even on error; Add feature makes one commit
  with every changed file, and makes none when `add_feature()` fails or `main` moved twice.
- A small test of the phrase gate (wrong phrase, right phrase, changed phrase).
- What today's `tests/test_app.py` checks about display (only passed drafts shown, badge, blocked message, usage caption
  off by default) is re-checked against the new pages.

### Config

Vercel env vars: `ANTHROPIC_API_KEY`, `APP_PASSWORD`, `GITHUB_TOKEN`, `BLOB_READ_WRITE_TOKEN`, optional `SHOW_API_USE`.
`.env.example` lists them. Recommend setting a monthly spend limit on the Anthropic key, since anyone with the phrase can run drafts.

### CLAUDE.md updates

Replace "Streamlit thin shell, local only, no auth" with the Next.js + Python on Vercel shape and the phrase gate; `out/`
becomes "Blob `runs/` when hosted, `out/runs/` locally"; Add feature commits to `main`; drop the Trxckwrld-first framing
in the opening line only where it now misleads (the `TrxckwrldPost` schema name and UTM `utm_source=trxckwrld` stay
until the legal/destination work decides where ads go).

## Left to the builder

- Next.js version and layout of the repo (Next.js at the root with Python functions in `api/`, or another layout Vercel
  supports), as long as one Vercel project serves both. Verify early on a preview deploy that the Python functions get
  `knowledge/` and `prompts/` in their bundle and stay under the size limit.
- How Python endpoints are written (plain Vercel Python handlers or one small ASGI app).
- How screenshots reach `pick_image` on Vercel (download to `/tmp` or a Blob listing), keeping local behavior unchanged.
- Styling: plain and readable, close to today's app; no design work needed.
- The exact cookie scheme, within the rules above.
- Vercel runs in UTC: set the time zone the snapshot names and `checked` dates use (America/Chicago or whatever matches
  local runs), so a feature added in the evening is not dated tomorrow.

