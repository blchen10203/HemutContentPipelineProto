# Hemut Content Pipeline

Generates review-ready ad/post text promoting Hemut's TMS (Hemut Command), Trxckwrld first. Output is drafts + export files. **Nothing is ever posted.**

## Two modes, one core
Mode B decides *what to write about* and produces a `Brief`; everything after that is the core pipeline:

`Brief -> angles -> draft -> validate -> retry (max 2) -> human review -> out/`

**Mode A: Manual post.** In the app, a Hemut person types the post themselves (title, body, optional button text and link) and it is shown exactly as typed: no API calls, no validator, nothing saved to `out/`. It stands in for posting by hand on Trxckwrld once the pipeline is integrated there. Mode A does not use the core pipeline; the generation rules below apply to Mode B.

**Mode B: Automated.** **Seasonal** Briefs come from recurring problems and deadlines in trucking (produce season, winter weather, IFTA quarters, enforcement weeks, etc.). Active seasons boost how often Hemut's matching solution is advertised.
A weekly planner mixes seasonal + evergreen Briefs into a content plan.

## Hard rules
- Never post, publish, or call any write API for Trxckwrld, Meta, X, TikTok, or any platform. Run records go to `out/runs/` locally and to private Vercel Blob `runs/` on the hosted site; the only other write is Add feature's commit to this repo's `main`.
- Never push to the Trxckwrld repo. The Trxckwrld repo is NOT available yet: don't guess its schema or block on it. Use our own `TrxckwrldPost`; `export/trxckwrld.py` will map it once we have access.
- The knowledge base is ALWAYS loaded for every generation. Facts come only from `knowledge/`.
- Every number in generated copy must map to a `claims.yaml` entry or be flagged for human review. Never silently allowed.
- No testimonials, no invented quotes, no first-person customer/driver voice. Every post is visibly from Hemut (FTC fake-review rule; Hemut co-owns Trxckwrld) and names "Hemut" in its title, body or CTA text (validator: MISSING_HEMUT). Manual Mode A posts are not checked, so the person writing them owns this.
- Product names only from `voice.yaml` (Command, Control, Hemi, Forge, Custom, Hemut Diesel). "Core" and "Reach" are retired names.
- Seasonal facts (dates, deadlines) are claims too: they need a source URL.
- Seasons and evergreen pillars only reach a Brief through `knowledge/bridge_map.yaml` (tag -> pain -> feature -> claims). No bridge, no Brief.
- Sensitive topics are never drafted automatically: crashes, deaths, injuries, layoffs, bankruptcies, immigration / English-proficiency / non-domiciled CDL enforcement, politics. Flag them `sensitivity: high`; the run stops there for a human.
- New features are added through the app's Add feature form (knowledge/add_feature.py). Its hemut.com snapshot plus verified_by "Name (Role)" is the sign-off; wordings are free text, so the verifier owns their accuracy.
- Secrets in `.env`, never committed.

## research/
research/ holds secondary research. It is never loaded into prompts and is never a source for claims.
research/ is kept locally and is gitignored, because it contains Hemut-internal notes and personal details.
A fact from research/ enters claims.yaml only after its primary source is snapshotted into
knowledge/sources/. If it can't be snapshotted, it stays out. Persona and bridge text drawn from
research/ must contain no numbers, no dates and no first-person or quoted speech.
Bryan Chen fact-checked research/hemut_market_brief_2026-10.md against its primary sources on 2026-10-26. Entries built
from it get verified_by: Bryan Chen (season windows) and checked: 2026-10-26 (claims). This does
not remove the need for a snapshot in knowledge/sources/ and does not change requires_approval.

## Layout
```
knowledge/       fact_sheet.md  claims.yaml  voice.yaml  audiences.yaml (reader personas)  seasonality.yaml  features.yaml  screenshot_captions.yaml (caption under each Mode B screenshot)  bridge_map.yaml  sources/ (dated snapshots)
                 loader.py (loads + checks claims.yaml / voice.yaml / audiences.yaml / features.yaml)   build_fact_sheet.py (fact_sheet.md is generated from claims.yaml)
                 add_feature.py (the app's Add feature form: snapshots a hemut.com URL, appends claims/feature/bridge/caption, rolls back on failure)
fetch_sources.py snapshots hemut.com pages into knowledge/sources/ (never overwrites a dated snapshot)
app/  proxy.ts  Next.js pages (the site on Vercel, team blchen, Hobby) and the phrase gate
api/index.py     the site's whole /api: one FastAPI app over generate.py, modes/, planner.py, knowledge/
server/          glue for api/: auth.py (phrase cookie), present.py (display-ready views), storage.py (private Blob), github.py (Add feature commits)
brief_sources/   seasonal.py
export/          trxckwrld.py (adapter, later)
research/        secondary research, never loaded into prompts (see research/ rules)
assets/          local only, gitignored; brand files downloaded from hemut.com. Only screenshots/ is used, and only in Mode B (Mode A ads get no image): each finished Mode B ad gets its feature's screenshot from assets/screenshots/ (listed in knowledge/features.yaml), else a random Command staging screenshot from the reviewed list generate.RANDOM_SCREENSHOTS (generate.pick_image); demo data only, no real customer, driver or broker names; shown in the app and linked (not copied) from its draft-N.md; no folder, no image. The hosted site never reads assets/: `python scripts/upload_screenshots.py` copies the reviewed ones to private Blob `screenshots/` (never commit them: the repo is public), and the API downloads them to SCREENSHOTS_DIR=/tmp/screenshots. The testimonials/ photos show real people and customer brands: never use them without Hemut's written permission.
```

## Conventions
- Keep it boring: no vector DB, no agent framework.
- One site as a thin shell: Next.js pages (app/) over one Python API (api/index.py + server/). The API only calls functions in generate.py, modes/, planner.py, and knowledge/; the pages only lay out what the API returns. No business logic, validation, or prompt text in either. Never posts.
- Access is a shared phrase (APP_PASSWORD), not real auth: proxy.ts sends pages to /login and every API route checks the cookie itself. On Vercel without APP_PASSWORD everything stays locked. Locally without it the gate is off.
- Hosted, Add feature runs add_feature() on a temp copy of knowledge/ at main's head and saves every changed file as one commit to main (server/github.py); Vercel redeploys in about a minute. Locally (no GITHUB_TOKEN) it writes the working tree. Pull before editing knowledge files by hand.
- Fact sheet goes into the system prompt whole (prompt caching). No retrieval for facts.
- Every run writes `meta.json`: mode, brief origin, wall-clock `duration_s` of the whole run, prompt versions, knowledge checked-dates, model, temperature or effort, validator results, and token usage and `duration_s` per API call with a run total (incl. `call_seconds`, which can exceed the wall time when several drafts run in parallel) and $ estimate (prices in generate.PRICES).
- Schemas are the contract between modules. Don't change them without updating tests.

## Testing
- `tests/golden/` holds hand-written good and bad outputs. The validator must pass every good one and reject every bad one.
- Run `pytest` before any change to `validate.py` or `schemas.py` is considered done.
- Seasonal and planner code is tested with fixed dates, never live network calls.

## Status
Both modes run end to end on the site (https://hemut-content.vercel.app; locally `next dev` + `uvicorn api.index:app`, see .claude/launch.json): knowledge/, schemas, validator + golden tests, generate.py core, Mode A (manual post), Mode B (seasonal + evergreen). There is no demo deadline any more. Ads are no longer posted on the Trxckwrld forum; where they will run is not decided yet.

## Next
- LLM judge, diversity check, source-similarity check
- Image templates
- Trxckwrld export adapter