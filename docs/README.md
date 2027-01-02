# Simulacra Documentation

Simulacra is a natural-language simulation environment: describe a system in
plain English (or by voice), Gemini turns it into a validated simulation
model, a deterministic engine computes the outcomes, and you explore
scenarios side by side.

## Guides

| Document | Audience | Contents |
|---|---|---|
| [SETUP.md](SETUP.md) | Developers & judges | Local dev setup, environment variables, tests, production deployment (Render + Vercel) |
| [USAGE.md](USAGE.md) | End users & presenters | How to use the app: describe → build → inspect → run → compare → explain |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Developers & researchers | How the system works: schema, validation, engines, Gemini pipeline, API |

## 30-second version

```
You type/speak: "A clinic has 3 rooms, patients arrive every 8 min..."
        │
        ▼
Gemini  →  structured JSON model  →  3-level validation (auto-repair)
        │
        ▼
Deterministic engine (Python)  →  metrics, timelines, warnings
        │
        ▼
React Flow canvas + Recharts + grounded Gemini explanation
```

Gemini **proposes**; the engine **computes**. No simulation number ever
comes from the language model.
