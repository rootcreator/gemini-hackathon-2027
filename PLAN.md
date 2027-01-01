# Simulacra — Implementation Plan

Multimodal, natural-language simulation environment for the Google DeepMind ×
Cerebral Valley New Year Virtual Hackathon 2027 (submitted under Rootcreator,
solo, remote, deadline Jan 10 2027 23:59 PT).

Core principle: **Gemini constructs the model. The engine calculates the
outcome. The user controls the experiment.**

## Product

Users describe a system in natural language; Gemini generates a structured
simulation model; a deterministic engine executes it; users inspect, modify
and compare scenarios via a hybrid workspace (conversational + model canvas),
voice-first and gesture-secondary interaction.

Demo domains: delivery operations, clinic capacity/queues, energy
supply/demand.

## Stack

| Layer | Technology |
|---|---|
| Backend | Django + DRF |
| Frontend | Next.js + TypeScript + Tailwind + React Flow + Recharts |
| DB | SQLite (repository pattern allows Postgres later) |
| AI | Gemini API (server-side key only) |
| Voice | Browser Web Speech API → text → Gemini intent |
| Gesture | MediaPipe hand landmarks, local processing only |
| Schema | Canonical JSON model, Pydantic-style validation |

## Architecture

```
backend/          Django + DRF
  simulacra/
    schema/       Canonical model (entities, resources, variables,
                  relationships, events, rules, assumptions, metrics)
    validation/   Structural → semantic → execution-support
    engine/       Discrete-event engine (priority queue, seeded RNG)
                  + stock/flow engine (stretch)
    gemini/       Client, prompts, structured output, patch protocol
    api/          workspaces, models, scenarios, runs, assistant endpoints
  manage.py, settings, tests/

frontend/         Next.js app
  app/            Workspace shell, conversation panel, model canvas,
                  experiment panel, input arbitration
  lib/            API client, shared types

docs/             PRD/spec extract, architecture decisions, dev log
demo/             Scripted demo scenarios + recording notes
```

## Build phases

1. **Days 1–2 — Foundation:** scaffold, canonical schema, 3-level validator,
   discrete-event engine with FIFO resource queues, seeded determinism.
   Exit: hand-authored delivery model executes reproducibly.
2. **Days 3–4 — Gemini:** server-side client, model generation (structured
   output), clarification flow, patch-based modification, grounded
   explanation. Exit: NL → valid model → run → results.
3. **Days 5–6 — Workspace UI:** Next.js shell, React Flow canvas, property
   editor, scenario comparison, Recharts metrics.
4. **Day 7 — Multimodal:** push-to-talk voice → intent → patch; MediaPipe
   point/pinch/open-palm; input arbitration with preview+confirm.
5. **Day 8 — Cross-domain:** delivery, clinic, energy through same pipeline;
   reliability tests.
6. **Day 9 — Deploy + demo:** public hosting, env config, error handling,
   record 1–2 min demo.
7. **Day 10 — Submission:** public repo, README, disclosure, submission form.

## Safeguards

- Gemini never executes code or invents numbers; engine computes; explanations
  grounded in actual run output.
- Scenarios immutable after run; every run stores model version + seed.
- Gesture never required; every gesture action has visual/keyboard equivalent.
- AI-proposed assumptions flagged; consequential changes need confirmation.
- New work only: clean repo, dated dev log in `docs/`, no reuse of existing
  project code.
- `GEMINI_API_KEY` in `.env` (gitignored); free-tier key from AI Studio.
