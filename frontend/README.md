# Simulacra — Frontend

Next.js (App Router) + TypeScript + Tailwind workspace UI for Simulacra:
natural-language system descriptions become validated simulation models,
rendered as a graph canvas with scenario comparison and Gemini-powered
explanations.

## Stack

- Next.js 16 (Turbopack), React 19, TypeScript
- Tailwind CSS, React Flow (model canvas), Recharts (experiment charts)
- Web Speech API (voice input), MediaPipe HandLandmarker (gesture input)

## Develop

```bash
npm install
npm run dev   # http://localhost:3000
```

The Django API must be running on `:8000` (see `../backend`). Point the
frontend at a different API with `NEXT_PUBLIC_API_URL`.

## Layout

- `src/app/page.tsx` — workspace shell: conversation, canvas, experiments,
  workspace switcher, voice/gesture controls, inspector panel
- `src/components/` — `ConversationPanel`, `ModelCanvas`, `ExperimentPanel`,
  `VoiceButton`, `GestureButton`, `InspectorPanel`
- `src/lib/api.ts` — typed API client (sends `X-Simulacra-Client` owner header)
- `src/lib/types.ts` — shared API/model types

## Deploy (Vercel)

1. Import the repo in Vercel; set **Root Directory** to `frontend`.
2. Environment variables:
   - `NEXT_PUBLIC_API_URL` = `https://<your-api>.onrender.com/api`
3. Deploy. Then set the Vercel URL as `CORS_ALLOWED_ORIGINS` on Render
   (comma-separated if you use preview domains too).

The backend lives on Render — see `render.yaml` at the repo root and
`../README.md` for the full deployment walkthrough.
