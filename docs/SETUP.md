# Setup & Deployment

How to run Simulacra locally (developer machine) and deploy it for judging.

## Prerequisites

- **Python 3.11+** (developed on 3.13) — note: Python 3.14 currently ships
  without `html.entities`; use 3.13 or older.
- **Node.js 20+** and npm.
- A **Gemini API key** from Google AI Studio (free tier works).
- `uv` is recommended for Python env management (the repo venv was built
  with it), but plain `venv` + `pip` works too.

## Local development

### 1. Configure environment

```bash
cp .env.example .env
# edit .env — at minimum set GEMINI_API_KEY
```

Key variables:

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Gemini API access | required for AI features |
| `GEMINI_MODEL` | Model name | `gemini-3.5-flash-lite` |
| `DEBUG` | Django debug mode | `1` |
| `ALLOWED_HOSTS` | Comma-separated hosts | `*` in debug |
| `CORS_ALLOWED_ORIGINS` | Allowed browser origins (prod) | unset in debug |
| `DATABASE_URL` | Postgres URL (optional) | falls back to SQLite |
| `DJANGO_SECRET_KEY` | Django secret | dev fallback |
| `NEXT_PUBLIC_API_URL` | Frontend → API URL | `http://localhost:8000/api` |

The app **runs without a Gemini key**, but model generation, patching,
interpretation and explanations will return errors.

### 2. Backend (Django + DRF)

```bash
# from repo root — create env (uv) or use your own venv
uv venv .venv --python 3.13
uv pip install --python .venv/Scripts/python.exe -r requirements.txt   # Windows
# Linux/macOS: uv pip install --python .venv/bin/python -r requirements.txt

cd backend
../.venv/Scripts/python.exe manage.py migrate        # Windows
../.venv/bin/python manage.py migrate                # Linux/macOS
../.venv/Scripts/python.exe manage.py runserver 8000
```

API docs are browsable at `http://localhost:8000/api/` (DRF browsable API).
Health check: `http://localhost:8000/health/` → `ok`.

### 3. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev    # http://localhost:3000
```

### 4. Tests

```bash
cd backend
../.venv/Scripts/python.exe tests/test_engine.py
```

12 tests cover determinism, queueing under capacity pressure, scenario
overrides, schema rejection, and all stock-flow behaviors.

## Production deployment

Target architecture: **Next.js on Vercel** (static frontend) +
**Django on Render** (API + free Postgres).

### Backend → Render

`render.yaml` at the repo root is a Render Blueprint — it creates:

- a Python web service (`simulacra-api`) running gunicorn + WhiteNoise,
- a free Postgres database wired via `DATABASE_URL`,
- build step: `pip install` → `collectstatic` → `migrate`,
- start step: `gunicorn config.wsgi --workers 2 --threads 2`.

Steps:

1. Push the repo to GitHub (already public).
2. Render dashboard → **New → Blueprint** → select the repo.
3. After the first deploy, set these env vars on the service:
   - `GEMINI_API_KEY` — your key
   - `CORS_ALLOWED_ORIGINS` — `https://<your-app>.vercel.app`
   - `ALLOWED_HOSTS` already defaults to `simulacra-api.onrender.com`
     (adjust if Render assigns a different name)
4. Note the service URL, e.g. `https://simulacra-api.onrender.com`.

### Frontend → Vercel

1. Vercel → **Add New Project** → import the same repo.
2. **Root Directory**: `frontend`.
3. Environment variable: `NEXT_PUBLIC_API_URL=https://<api>.onrender.com/api`.
4. Deploy, then copy the Vercel URL back into Render's
   `CORS_ALLOWED_ORIGINS`.

### Keeping the free tier awake

Render free services sleep after ~15 min of no inbound traffic. For
judging, set a free monitor (cron-job.org or UptimeRobot) to GET
`https://<api>.onrender.com/health/` every ~10 minutes. The endpoint does
no DB or Gemini work, so it costs almost nothing.

### Data notes

- SQLite is used locally (`backend/db.sqlite3`, gitignored).
- Production uses Render Postgres via `DATABASE_URL`
  (`dj-database-url` + `psycopg`). Migrations run on deploy.
- Each browser gets an anonymous owner id (`X-Simulacra-Client` header);
  workspaces/models/runs are scoped to it. Clearing site data orphans
  local workspaces — export anything important before resetting.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `Backend unreachable` in UI | Django not running on :8000, or wrong `NEXT_PUBLIC_API_URL` |
| CORS errors in browser | `CORS_ALLOWED_ORIGINS` missing the frontend origin |
| 502 from generate/patch | Gemini quota/outage — check `GEMINI_API_KEY` and model name |
| `DisallowedHost` in prod | `ALLOWED_HOSTS` missing the `onrender.com` domain |
| Cold start on first visit | Render free tier slept — ping `/health/` or wait ~30 s |
