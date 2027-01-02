# Simulacra

A multimodal, natural-language simulation environment.
**Describe a system. Explore what happens.**

Gemini interprets natural language and constructs a structured simulation
model; a deterministic engine executes it; users inspect, modify and compare
scenarios through a hybrid workspace (conversation + model canvas) with
voice-first and gesture-secondary interaction.

Built for the Google DeepMind × Cerebral Valley New Year Virtual Hackathon
2027 (Rootcreator).

## Architecture

- `backend/` — Django + DRF API, canonical JSON schema, 3-level validation,
  deterministic discrete-event engine, Gemini client.
- `frontend/` — Next.js + TypeScript + Tailwind + React Flow + Recharts.
- `docs/` — PRD/spec notes and dev log.
- `demo/` — scripted demo scenarios.

Core principle: **Gemini constructs the model. The engine calculates the
outcome. The user controls the experiment.**

## Documentation

- [docs/README.md](docs/README.md) — index
- [docs/SETUP.md](docs/SETUP.md) — local dev, env vars, tests, Render + Vercel deploy
- [docs/USAGE.md](docs/USAGE.md) — end-user guide (no technical background needed)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — schema, validation, engines, API
- `docs/post/` — dev log, PRD notes, post-hackathon roadmap

## Quick start

```bash
# backend
python -m venv .venv && .venv/Scripts/activate   # Windows
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py runserver 8000

# frontend
cd frontend
npm install
npm run dev
```

Set `GEMINI_API_KEY` in `.env` (see `.env.example`). The app runs without it,
but model generation/patch/explain endpoints require a key.

Open http://localhost:3000.

## Tests

```bash
cd backend && python tests/test_engine.py
```

## Deployment

- **Backend → Render** (free tier): `render.yaml` at repo root defines the
  web service + free Postgres. Set `GEMINI_API_KEY`, `CORS_ALLOWED_ORIGINS`
  (your Vercel URL) in the Render dashboard; `ALLOWED_HOSTS` defaults to the
  `onrender.com` domain.
- **Frontend → Vercel**: import repo, Root Directory = `frontend`, set
  `NEXT_PUBLIC_API_URL=https://<api>.onrender.com/api`.
- Keep the backend awake for judging with a free cron ping (cron-job.org /
  UptimeRobot) hitting `https://<api>.onrender.com/health/` every ~10 min.

## Submission notes

- Public repo + live URL required; demo video 1–2 min.
- Gemini API is called at runtime for model generation, patching and
  explanations. All simulation numbers come from the deterministic engine.
