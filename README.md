# Hemut Content Pipeline

Turns a short brief into review-ready static content for Hemut Command. Drafts and exports only; nothing is ever posted. See `CLAUDE.md` for rules and status.

The site: https://hemut-content.vercel.app (asks for the shared phrase).

## Setup

Requires Python 3.11+ and Node 20+.

```sh
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
npm install
cp .env.example .env          # then set ANTHROPIC_API_KEY
pytest
```

## Run the site locally

Two processes; `next dev` forwards `/api/*` to the Python API.

```sh
uvicorn api.index:app --port 8000
npm run dev                   # http://localhost:3000
```

Without `APP_PASSWORD` in `.env` the phrase page is skipped locally. `python cli.py week` still drafts from the terminal.

## Deploy

Every push to `main` deploys to Vercel (project `hemut-content`, team `blchen`). Project settings hold
`ANTHROPIC_API_KEY`, `APP_PASSWORD`, `GITHUB_TOKEN`, `BLOB_READ_WRITE_TOKEN` and `SCREENSHOTS_DIR=/tmp/screenshots`.
After adding screenshots to `assets/screenshots/`, run `python scripts/upload_screenshots.py` (needs `BLOB_READ_WRITE_TOKEN` in `.env`).
Add feature on the site commits to `main`, so pull before editing `knowledge/` by hand.
