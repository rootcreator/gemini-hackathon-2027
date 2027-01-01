# Simulacra — Post-Hackathon Architecture & Product Plan

Status: planning document. The hackathon MVP proves the core loop
(NL → model → deterministic execution → comparison). This document scopes
the full architecture for the product beyond the hackathon.

## 1. Product vision

Simulacra is an **everyday decision-experimentation platform**: people
describe a situation or decision in ordinary language, and the system
constructs an explicit, inspectable, executable model so they can explore
consequences before acting.

The long-term audience is not educators or researchers — it is anyone making
a recurring decision: a household budgeting for a move, a shop owner testing
a price change, a team lead exploring a staffing cut, a farmer modeling
water allocation.

**Core principle (unchanged):** AI constructs the model. The engine
calculates the outcome. The user controls the experiment.

## 2. Layered architecture

```
┌─────────────────────────────────────────────────────────┐
│  Experience layer — decision workflows, not simulators  │
│  "What if I earn 20% less next month?"                   │
├─────────────────────────────────────────────────────────┤
│  Domain model library — validated templates per domain  │
│  finance · household · small business · logistics ·     │
│  energy · projects · health-ops · education             │
├─────────────────────────────────────────────────────────┤
│  Model compiler — NL → canonical schema → validation    │
│  Gemini proposes; deterministic validators dispose      │
├─────────────────────────────────────────────────────────┤
│  Simulation kernel — primitives + engines               │
│  discrete-event · stock/flow · state-transition ·       │
│  (future) system-dynamics, agent-based, Monte Carlo     │
├─────────────────────────────────────────────────────────┤
│  Kernel services — runs, scenarios, provenance,         │
│  reproducibility, experiment history                    │
├─────────────────────────────────────────────────────────┤
│  Persistence & platform — workspaces, auth, tenancy,    │
│  model storage, sharing, API/SDK                        │
└─────────────────────────────────────────────────────────┘
```

Key architectural rule: **users never need to know which simulation type
they are running.** A personal-finance question compiles to a stock/flow
model; a staffing question compiles to a resource-queue model. The
domain layer hides the machinery.

## 3. What changes vs. the hackathon MVP

| Area | Hackathon MVP | Post-hackathon |
|---|---|---|
| Persistence | SQLite, single workspace | PostgreSQL, multi-tenant, auth |
| Engines | discrete-event + stock/flow | + state-transition, system dynamics, stochastic/Monte Carlo, optimization |
| Model creation | free-form NL only | NL + domain templates + guided builders + import (CSV/sheets) |
| Interaction | voice + gesture in one workspace | persistent multimodal layer, model manipulation, sharing |
| Trust | assumptions shown inline | provenance graph, calibration against real data, uncertainty quantification |
| Distribution | single public demo | hosted SaaS + self-hosted option + API/SDK |
| Billing | none | subscriptions, team plans, usage-based API |

## 4. Domain model library (the moat)

Reusable, validated domain templates are the durable asset. Each template
defines canonical variables, stocks, flows, rules, metrics and guardrails
(e.g., finance models must label outputs as scenarios, not advice).

| Domain family | Everyday questions it answers |
|---|---|
| Personal finance | "What if my income drops 20% for 3 months?" |
| Household | "Can we afford this move with current savings?" |
| Small business | "What if I raise prices 10% and lose 5% of customers?" |
| Projects | "What happens if two engineers are out for a month?" |
| Energy/utilities | "Is the battery big enough for overnight demand?" |
| Logistics | "Can 2 drivers cover weekend deliveries?" |
| Career/work | "Can I take this course while working full-time?" |
| Education | "What schedule keeps all classes under capacity?" |

Template lifecycle: community/validated templates → versioned →
certified for specific question types. Templates are data (JSON schema
instances), not code — safe to share and audit.

## 5. Engine roadmap

1. **Now (hackathon):** discrete-event, stock/flow, seeded determinism.
2. **Next:** state-transition engine (formal statecharts), stochastic
   parameters with distributions, Monte Carlo replications with confidence
   intervals, sensitivity analysis (one-at-a-time + Sobol-lite).
3. **Then:** system-dynamics feedback loops (stocks with coupled flows —
   already partially supported), simple agent-based models for
   queueing/crowding, optimization ("what's the minimum vehicles to serve
   demand?" — inverse problems via search over scenario space).
4. **Later:** calibration — fit model parameters to historical data the
   user provides; uncertainty propagation; model comparison (which template
   best explains observed outcomes).

Every engine must keep the contract: deterministic given
(model version, scenario, engine version, seed); results traceable to
parameters and rules; no fabricated numbers.

## 6. Platform evolution

- **Identity & tenancy:** accounts, private workspaces, team workspaces,
  role-based sharing of models/scenarios/runs.
- **Model library:** publish/share simulation templates; fork and adapt;
  ratings and usage stats.
- **Experiment history:** every run already stores model+scenario+seed;
  add diffing, annotations, export (PDF/JSON).
- **API & SDK:** the same endpoints the frontend uses become a public API;
  embeddable "simulation widgets" for other apps; webhooks for run
  completion.
- **Data connectivity:** CSV/spreadsheet import → auto-mapping to model
  variables; later, read-only connectors (bank exports, IoT telemetry)
  with explicit provenance.
- **Multimodal depth:** persistent voice sessions, gesture+speech
  arbitration (point at element + speak instruction), spatial/AR
  exploration of model graphs.

## 7. Commercial model

| Tier | Contents | Price hypothesis |
|---|---|---|
| Free | N simulations/month, public templates, watermarked export | $0 |
| Personal | Unlimited sims, private models, history, export | ~$10–15/mo |
| Pro | Templates library, calibration, Monte Carlo, API credits | ~$30–50/mo |
| Team/Org | Shared workspaces, SSO, self-host, SLA | custom |
| Self-hosted | Air-gapped deployment for sensitive domains | license |

Willingness-to-pay must be validated post-hackathon with the three demo
domains' real users before building billing.

## 8. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Users can't tell simulation from prediction | Persistent "assumptions & limitations" panel; confidence language; domain disclaimers |
| Gemini generates plausible-but-wrong models | Validation-repair loop (already built); user review step before run; assumption provenance labels |
| Template quality varies | Template certification pipeline; community ratings; official curated set |
| Consequential-domain liability (finance/health) | Scenario-not-advice labeling; no professional advice features; terms of service |
| Engine scope creep | Primitive-based compiler; reject unsupported rules explicitly; engines ship incrementally |
| Free-tier API limits at scale | Model routing (flash-lite default, flash for complex); caching of compiled models; BYOK option |

## 9. Sequenced roadmap

**Phase 1 — Hackathon (Jan 1–10):** MVP loop, 3 demo domains, public demo.

**Phase 2 — Everyday decisions (weeks 1–6 post):** auth + Postgres,
personal finance + household + small-business templates, mobile-friendly
UI, run history, share links. Goal: 100 real users trying real decisions.

**Phase 3 — Professional decisions (months 2–4):** project/logistics/
energy templates, team workspaces, CSV import, Monte Carlo + sensitivity,
public API beta.

**Phase 4 — Advanced simulation (months 4–8):** state-transition engine,
calibration, optimization queries, model marketplace, self-hosted option.

**Phase 5 — Ecosystem (6+ months):** third-party templates, embeddable
widgets, integrations, domain-specific verticals if demand concentrates.

## 10. What we deliberately will NOT build

- A general physics/engineering simulator (CFD, FEA, circuit sim)
- Real-time digital twins of physical infrastructure
- Autonomous control of real systems
- Arbitrary code execution from generated models
- Social feed / community network features (sharing yes, feeds no)

## 11. Success metrics (post-hackathon)

- % of generated models users actually run
- % of users who create a second scenario (the "habit" signal)
- Time from description to first successful simulation
- Template reuse rate; shared-model count
- Willingness-to-pay conversion; NPS among small-business users
- Simulation accuracy feedback: do users report outcomes matching reality?
