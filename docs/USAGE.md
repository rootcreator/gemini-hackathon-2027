# Using Simulacra

A guide for anyone evaluating or demoing the product — no technical
background needed.

## What it does

You describe a system in everyday language — "a clinic with 3 rooms where
patients arrive every 8 minutes" — and Simulacra builds a working
simulation of it. You can then change assumptions, run what-if scenarios,
and ask why the results look the way they do.

The key idea: **the AI writes the model, a math engine computes the
results.** Numbers always come from deterministic simulation, never from
the AI guessing.

## The workspace

Three panels:

- **Left — Conversation**: type or speak instructions; the assistant
  builds, patches and explains models here.
- **Center — Model canvas**: the simulation drawn as a graph of entities,
  resources and relationships. Click a node to inspect it.
- **Right/bottom — Experiments**: run the baseline and alternative
  scenarios, compare metrics, get plain-English explanations.

The header has a workspace switcher — each workspace keeps its own model,
scenarios, runs **and chat history** across refreshes.

## Typical journey

### 1. Describe a system

Type (or dictate) something concrete:

> A small clinic has 3 consultation rooms and 2 nurses. Patients arrive
> every 8 minutes, get 5 minutes of nurse triage, then 20 minutes with a
> doctor. Open for 8 hours.

Gemini converts this into a structured model: entities (patients),
resources (nurses, rooms), arrival events, service rules, metrics. If the
description is missing critical details, the assistant may ask
clarifying questions — answer them in the chat.

The model appears on the canvas within seconds, named automatically
(e.g. "Small Clinic Simulation").

### 2. Inspect the model

- **Canvas**: nodes are color-coded by kind — entities, resources,
  variables. Edges show relationships and rules.
- **Inspector**: click any node to open the property panel on the right.
  You can edit fields directly:
  - **Apply to model** — permanently changes the model (creates a new
    version; history is kept).
  - **Run as scenario override** — keeps the model intact and runs a
    what-if with your values.

### 3. Run the baseline

Click **Run baseline** in the experiment panel. The deterministic engine
executes the model and reports metrics: throughput, waiting times, queue
lengths, resource utilization — plus warnings if anything looks off
(e.g. ignored overrides, truncated runs).

### 4. Explore what-ifs

Three ways to test a change:

- **Chat**: "add a second doctor" or "make arrivals every 5 minutes" —
  the assistant patches the model (new version) or, for run-only tweaks,
  you can ask it to simulate instead.
- **Inspector**: edit a node's fields → "Run as scenario override".
- **Experiment panel**: enter overrides like `consultation_room.capacity: 2`
  (use exact ids shown on the canvas) and run the alternative scenario.

Baseline and alternative results appear side by side with a diff of the
metrics that changed.

### 5. Ask why

With a run selected, type or say **"explain the results"** (or "why did
waiting time spike?"). Gemini explains the actual engine output —
bottlenecks, utilization, queue buildup — grounded in the numbers, not
invented.

### 6. Voice & gesture (optional)

- **Voice button**: click, speak, release. Try "run the baseline",
  "explain the results", or a model change.
- **Gesture camera**: enable it, then use your index finger as a pointer —
  a purple cursor appears over the canvas. Hold **point** or **open palm**
  over a node to select it as the target, then speak/type the change
  ("double its capacity"). **Pinch** is a secondary modifier.
  Gesture is optional — everything works with mouse and keyboard alone.

## Worked example (clinic)

1. Paste the clinic description above → model v1 builds.
2. Run baseline → 57 patients served, rooms ~81% utilized, no queue.
3. Inspector: select `consultation_room`, set capacity to `2` →
   "Run as scenario override" → alternative run shows ~46 min average
   wait, queue of 12, rooms ~98% utilized.
4. "Explain the results" → the assistant explains the bottleneck in
   plain English.

## Limitations (honest ones)

- Models are simplified: fixed intervals are used for "on average"
  arrivals; distributions are supported but keep them simple.
- Discrete-event models support sequential resource stages
  (triage → consult), FIFO queues, breakdown/repair events.
- Stock-flow models support inflows/outflows with rates, capacity,
  floors, active-hours windows and unmet demand. Inflows apply before
  outflows each step (a stated convention).
- `state_transition` models validate but aren't executable yet.
- Gesture recognition needs a webcam and good light; it selects targets,
  it doesn't replace the mouse.
