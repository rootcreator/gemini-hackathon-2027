# Dev log — Simulacra (hackathon build)

All work on this project is new work created during the hackathon window
(Jan 1–10, 2027). No code is reused from other Rootcreator/Duomachina projects.

## 2027-01-01

- Locked product direction: Simulacra — multimodal NL simulation environment
  (hybrid workspace, voice-first, gesture-secondary; general domain;
  delivery/clinic/energy demo domains).
- Chose stack: Django + DRF backend, Next.js + TS + Tailwind + React Flow +
  Recharts frontend, SQLite, Gemini API server-side.
- Implemented canonical model schema (`backend/simulacra/schema/model.py`),
  3-level validation (structural/semantic/execution), deterministic
  discrete-event engine with FIFO resource queues and seeded RNG.
- Implemented DRF API: workspaces, models (generate/validate/patch),
  scenarios, runs, compare, assistant interpret/explain.
- Gemini client: model generation, clarification, JSON-patch edits,
  grounded explanations. Gemini never executes code or invents results.
- Frontend: workspace shell, conversation panel, React Flow model canvas,
  experiment panel with baseline/scenario comparison, Web Speech voice
  input, MediaPipe gesture recognition (point/pinch/open-palm).
- Engine tests pass (determinism, queueing, overrides, validation).

## Pending

- GEMINI_API_KEY required (Google AI Studio, free tier).
- End-to-end test with real Gemini calls.
- Deployment target TBD (Render/Railway/Fly/VPS).
- Demo video + submission materials.
