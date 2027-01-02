# Architecture

How Simulacra works under the hood — for developers and researchers
evaluating the system.

## The core split

```
 Natural language / voice / gesture
              │
              ▼
   ┌─────────────────────┐
   │   Gemini API        │  interprets intent, proposes JSON models
   │  (proposes only)    │  and JSON-patch edits, writes explanations
   └─────────┬───────────┘
             │ structured JSON / patches
             ▼
   ┌─────────────────────┐
   │  Validation layer   │  3 levels: structural → semantic → execution
   └─────────┬───────────┘
             │ valid SimModel only
             ▼
   ┌─────────────────────┐
   │  Deterministic      │  discrete-event OR stock-flow engine
   │  engine (Python)    │  seeded RNG → reproducible results
   └─────────┬───────────┘
             │ metrics, timelines, warnings
             ▼
   ┌─────────────────────┐
   │  Django REST API    │  workspaces, models, scenarios, runs,
   │  + persistence      │  compare, assistant interpret/explain
   └─────────┬───────────┘
             ▼
   ┌─────────────────────┐
   │  Next.js frontend   │  conversation + React Flow canvas +
   │                     │  Recharts + voice + gesture + inspector
   └─────────────────────┘
```

**Design principle:** Gemini never computes simulation results and never
executes code. It translates messy human intent into a formal, versioned
JSON model; the engine computes everything numerically. This is the
answer to "isn't this just an LLM wrapper?" — the LLM is the
*compiler*, the engine is the *runtime*.

## Canonical model schema

`backend/simulacra/schema/model.py` (Pydantic, `schema_version: "0.1.0"`):

- **entities** — countable things that move through the system
  (patients, packages, vehicles), with typed attributes and distributions
- **resources** — capacitated, possibly shared/breakable capacity
  (rooms, nurses, servers)
- **variables** — numeric parameters (rates, thresholds, probabilities)
- **relationships** — typed edges between elements
- **events** — scheduled, interval, at-time triggers
- **rules** — typed behaviors. `resource_queue` rules on the same entity
  form an **ordered pipeline** of stages (e.g. triage → consult);
  `stock_inflow`/`stock_outflow` drive the stock-flow engine
- **assumptions** — explicit, confidence-tagged assumptions the model
  made ("arrivals every 8 min, assumed")
- **metrics** — declared outputs mapped onto engine-computed values

Every generated or patched model is stored as an immutable
`SimulationModel` version row — full history is kept per workspace.

## Validation (3 levels)

`backend/simulacra/validation/validators.py`:

1. **Structural** — Pydantic schema conformance.
2. **Semantic** — referential integrity (rules/events point at real
   ids), per-rule-type parameter checks, stock references.
3. **Execution** — a dry-run probe catches models that validate but
   can't execute (e.g. no path to completion).

Generation includes a **validation-repair pass**: if the first Gemini
output fails, the issues are fed back once for correction. Interpret
(preview) and patch (persist) both run full validation, so a proposal
is only ever stored if it executes.

## Engines

Two deterministic engines, selected by `simulation_type`:

### Discrete-event (`engine/discrete.py`)

- Event priority queue (time, seq) — fully deterministic given a seed.
- Entities spawn via interval/scheduled events, flow through ordered
  `resource_queue` stages with FIFO queues per resource.
- Tracks per-instance wait time (accumulated across stages), service
  time, departures.
- Resources support capacity, availability, breakdown/repair events.
- Metrics: throughput, avg/max wait, queue peaks, per-resource
  utilization (unit-time / capacity×horizon).
- Guards: `MAX_EVENTS` cap → `status: "truncated"` (not "completed");
  interval schedules capped at 50k firings; per-firing spawn capped.

### Stock-flow (`engine/stockflow.py`)

- Time-stepped difference model: `level += (inflows − outflows) × dt`.
- Rates may reference variables; `active_hours` windows, `efficiency`,
  `allow_unmet` (tracks unmet demand), capacity/floor clamping.
- Convention (surfaced as a run warning when both flow types touch a
  stock): **inflows apply before outflows** within each step.
- Produces bounded level histories for charting.

## API surface (`/api/`)

| Endpoint | Purpose |
|---|---|
| `GET/POST /workspaces/` | list/create workspaces (owner-scoped) |
| `GET /workspaces/{id}/state/` | full restore: models + scenarios + runs + chat log |
| `PATCH /workspaces/{id}/` | update name / `chat_log` |
| `DELETE /workspaces/{id}/` | cascade delete |
| `POST /generate-model/` | NL → validated model (asks clarifying questions on first pass) |
| `POST /assistant/interpret/` | NL instruction → validated patch proposal (one Gemini call) |
| `POST /models/{id}/patch/` | proposal → new model version |
| `POST /models/` | persist an approved `model_json` as next version |
| `POST /scenarios/` | named override sets (`{element.field: value}`) |
| `POST /runs/` | execute scenario → metrics + timeline + warnings |
| `POST /compare/` | metric diffs across runs |
| `POST /assistant/explain/` | grounded explanation of a run's results |

Ownership: every request carries `X-Simulacra-Client` (anonymous per-
browser id); all queries are scoped to it. Expensive Gemini endpoints are
throttled at 20/min, everything else 120/min.

## Frontend

- `page.tsx` — shell: workspace restore/switch/delete, intent routing
  (explain/run/patch), chat persistence.
- `ModelCanvas` — React Flow rendering of entities/resources/variables
  and rule/relationship edges; node click → inspector.
- `InspectorPanel` — edit scalar fields → apply-to-model (Gemini patch)
  or run-as-scenario (engine overrides).
- `ExperimentPanel` — baseline vs alternative runs, metric diff table,
  Recharts series.
- `VoiceButton` — Web Speech API transcript → same chat pipeline.
- `GestureButton` — MediaPipe HandLandmarker (GPU delegate); fingertip
  drives an on-canvas cursor that hit-tests React Flow nodes to set the
  instruction target. Gesture is strictly secondary input.

## Request flows worth knowing

**Generate**: `generate-model` → Gemini (system prompt + description +
optional clarifications) → Pydantic parse → semantic/execution
validation → one repair pass if needed → clarification questions (first
pass only) → persist version → response includes model + workspace
(auto-renamed if placeholder).

**Edit**: chat text → `assistant/interpret` → Gemini JSON-patch ops →
apply → full validation → return proposal → frontend persists via
`POST /models/` as the next version. One Gemini call per edit.

**Run**: scenario `overrides_json` keys match `element.field`
(`consultation_room.capacity`, `patient.arrival_time`, bare variable
ids). Unmatched keys are reported back as `ignored_overrides` so users
can self-correct.

## Known simplifications

- "Every 8 minutes on average" becomes a fixed interval unless the model
  declares a distribution — recorded in `assumptions` with
  `confidence: "assumed"`.
- No authentication beyond the anonymous owner header — fine for a
  hackathon, would need real auth for multi-user production.
- `state_transition` simulation type validates but isn't executable.
- Gesture→canvas mapping is proportional (fingertip normalized coords →
  canvas rect), not calibrated per-user.
