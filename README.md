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

## Quick start

```bash
# backend
python -m venv .venv && .venv/Scripts/activate   # Windows
pip install django djangorestframework pydantic google-genai python-dotenv django-cors-headers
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

## Submission notes

- Public repo + live URL required; demo video 1–2 min.
- Gemini API is called at runtime for model generation, patching and
  explanations. All simulation numbers come from the deterministic engine.
