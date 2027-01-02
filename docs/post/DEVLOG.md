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

- Added stock-and-flow engine (`engine/stockflow.py`): time-stepped stocks,
  inflows/outflows with rates, active_hours windows, efficiency, allow_unmet
  tracking, capacity/floor clamping, level histories. Fixed a floor/min-level
  conflation bug found via microgrid test.
- Validation now enforces per-type rule sets and stock-reference integrity.
- Gemini client: switched default model to gemini-3.5-flash-lite (free tier),
  added unit-consistency prompt rules and a validation-repair pass that feeds
  semantic/execution issues back to Gemini once.
- Verified live: delivery prompt → valid discrete_event model; microgrid
  prompt → valid stock_flow model with sensible energy balance results.
- Wrote docs/POST_HACKATHON.md: full post-hackathon product architecture
  (layered stack, domain template library, engine/platform roadmap, pricing
  hypotheses, risks, 5-phase roadmap).

## Pending

- Deployment target TBD (Render/Railway/Fly/VPS).
- Demo video + submission materials.

## 2027-01-01 (cont.) — hardening + deploy prep

- Workspace persistence: chat_log per workspace, workspace list/switch/
  delete, state restore endpoint; workspaces auto-name from model name.
- Fixed engine multi-stage flows: multiple resource_queue rules on one
  entity now form an ordered pipeline (triage -> consult), with per-stage
  queue waits. Fixed utilization to accumulate unit-time (was wall-clock).
- Fixed intent routing ("results"/"explain" no longer trigger patches),
  React Flow nodeTypes warning, gesture landmarker leak, 204 JSON parse.
- Security pass: SECRET_KEY/DEBUG/ALLOWED_HOSTS/CORS from env, /health
  endpoint, anon+expensive rate throttling, per-client workspace ownership
  (X-Simulacra-Client header, legacy unowned rows still visible).
- Removed duplicate Gemini patch call: interpret now runs full validation
  and the frontend persists the exact proposal (one Gemini call per edit).
- Wired clarification_questions into first-time generation.
- Truncated runs now report status "truncated"; interval-event scheduling
  capped; stockflow warns when a stock has both inflow+outflow (ordering
  convention documented).
- Added InspectorPanel: click a canvas node to edit fields, apply to model
  or run as scenario override. Gesture point now drives an on-canvas cursor
  that selects nodes for the next instruction.
- Deploy config: render.yaml (Django+gunicorn+WhiteNoise+free Postgres via
  DATABASE_URL), Vercel for frontend, updated .env.example, frontend README.
