"""Deterministic discrete-event simulation engine.

Implements the MVP primitives: scheduled/interval arrivals, resource
allocation with FIFO queues, service durations, state changes, and metric
collection. All randomness uses a seeded RNG so runs are reproducible.
"""
from __future__ import annotations

import heapq
import itertools
import random
from dataclasses import dataclass, field
from typing import Any

from simulacra.schema.model import SimModel

MAX_EVENTS = 200_000


@dataclass
class SimEvent:
    time: float
    seq: int
    kind: str
    payload: dict[str, Any]

    def __lt__(self, other: "SimEvent") -> bool:
        return (self.time, self.seq) < (other.time, other.seq)


@dataclass
class EntityInstance:
    entity_id: str
    instance_id: str
    attributes: dict[str, Any]
    state: str = "pending"  # pending → queued → in_service → done | departed
    arrival_time: float = 0.0
    service_start: float = 0.0
    departure_time: float = 0.0
    resource_id: str | None = None
    stage: int = 0
    wait_time: float = 0.0
    queued_since: float | None = None


@dataclass
class ResourceState:
    id: str
    capacity: int
    available_units: float
    resource_type: str = "exclusive"
    in_use: int = 0
    busy_time: float = 0.0
    last_change: float = 0.0
    breakdown_until: float | None = None


@dataclass
class RunResult:
    status: str
    metrics: dict[str, Any]
    timeline: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    event_count: int = 0
    engine_version: str = "0.1.0"


def _sample(spec: dict | None, rng: random.Random, default: Any) -> Any:
    """Sample a value from an optional distribution spec."""
    if not spec:
        return default
    kind = spec.get("kind", "uniform")
    if kind == "uniform":
        return rng.uniform(spec.get("min", 0), spec.get("max", 1))
    if kind == "normal":
        return rng.gauss(spec.get("mean", 0), spec.get("std", 1))
    if kind == "exponential":
        return rng.expovariate(1.0 / max(spec.get("mean", 1.0), 1e-9))
    if kind == "constant":
        return spec.get("value", default)
    return default


def _resolve_var(model: SimModel, overrides: dict[str, Any]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    rng = random.Random(0)  # deterministic defaults
    for v in model.variables:
        if v.id in overrides:
            values[v.id] = overrides[v.id]
        elif v.distribution:
            values[v.id] = _sample(v.distribution, rng, v.value)
        else:
            values[v.id] = v.value
    return values


def run_discrete_event(
    model: SimModel,
    scenario_overrides: dict[str, Any] | None = None,
    seed: int = 42,
    max_events: int = MAX_EVENTS,
) -> RunResult:
    overrides = scenario_overrides or {}
    rng = random.Random(seed)
    variables = _resolve_var(model, overrides)
    warnings: list[str] = []

    # --- initialize state -------------------------------------------------
    resources: dict[str, ResourceState] = {}
    for r in model.resources:
        availability = overrides.get(f"{r.id}.availability", r.availability)
        capacity = int(overrides.get(f"{r.id}.capacity", r.capacity))
        resources[r.id] = ResourceState(
            id=r.id, capacity=capacity,
            available_units=capacity * availability,
            resource_type=r.resource_type,
        )

    entity_defs = {e.id: e for e in model.entities}
    instances: dict[str, EntityInstance] = {}
    queues: dict[str, list[str]] = {r.id: [] for r in model.resources}
    service_times: dict[str, float] = {}  # instance_id -> service duration

    # resource_queue rules: entity -> ordered list of (resource, duration)
    # stages. Multiple rules on the same entity form a sequential pipeline
    # (e.g. triage nurse -> consultation room).
    queue_stages: dict[str, list[tuple[str, float]]] = {}
    for rule in model.rules:
        if rule.rule_type == "resource_queue" and rule.source and rule.resource:
            dur = float(rule.parameters.get("service_duration",
                                          rule.parameters.get("duration", 1.0)))
            queue_stages.setdefault(rule.source, []).append((rule.resource, dur))

    # --- schedule initial arrivals ---------------------------------------
    queue: list[SimEvent] = []
    seq = itertools.count()

    def push(t: float, kind: str, payload: dict) -> None:
        heapq.heappush(queue, SimEvent(t, next(seq), kind, payload))

    # spawn initial entities at t=0 (or staggered by interval event params)
    instance_counter = itertools.count()

    def spawn(entity_id: str, t: float, count: int = 1) -> None:
        ent = entity_defs.get(entity_id)
        if ent is None:
            warnings.append(f"spawn for unknown entity {entity_id!r}")
            return
        for _ in range(count):
            iid = f"{entity_id}_{next(instance_counter)}"
            attrs = {}
            for aname, adef in ent.attributes.items():
                attrs[aname] = _sample(
                    adef.distribution, rng,
                    overrides.get(f"{iid}.{aname}", overrides.get(f"{entity_id}.{aname}", adef.default)))
            inst = EntityInstance(entity_id=entity_id, instance_id=iid,
                                  attributes=attrs, arrival_time=t)
            instances[iid] = inst
            push(t, "arrive", {"instance_id": iid})

    # initial population
    for ent in model.entities:
        if ent.initial_count > 0:
            iv = ent.attributes.get("interarrival") or ent.attributes.get("interval")
            interval = None
            if iv and iv.distribution:
                interval = iv.distribution.get("mean") or iv.distribution.get("value")
            if interval:
                for i in range(ent.initial_count):
                    spawn(ent.id, model.time.start + i * float(interval))
            else:
                spawn(ent.id, model.time.start, ent.initial_count)

    # scheduled / interval events from the model
    for ev in model.events:
        if ev.trigger.type == "scheduled":
            at = ev.trigger.at
            if at is None:
                warnings.append(f"event {ev.id} has no 'at' time; skipped")
                continue
            push(float(at), "model_event", {"event": ev.model_dump()})
        elif ev.trigger.type == "interval":
            interval = ev.trigger.interval
            if not interval:
                warnings.append(f"interval event {ev.id} lacks interval; skipped")
                continue
            t = model.time.start
            per_firing = min(int(ev.parameters.get("count", 1)), 1000)
            firings = 0
            while t <= model.time.end:
                push(t, "model_event",
                     {"event": {**ev.model_dump(),
                                "parameters": {**ev.parameters, "count": per_firing}}})
                t += float(interval)
                firings += 1
                if firings >= MAX_EVENTS // 4:
                    warnings.append(
                        f"interval event {ev.id} exceeds scheduling cap "
                        f"({MAX_EVENTS // 4} firings); schedule truncated")
                    break
        elif ev.trigger.type == "at_time":
            at = ev.trigger.at if ev.trigger.at is not None else model.time.start
            push(float(at), "model_event", {"event": ev.model_dump()})

    # --- helpers ----------------------------------------------------------
    def try_allocate(inst: EntityInstance, t: float) -> bool:
        stages = queue_stages.get(inst.entity_id)
        if not stages:
            # no resource needed → straight to service
            dur = float(inst.attributes.get("duration",
                         inst.attributes.get("service_time", 1.0)))
            inst.state = "in_service"
            inst.service_start = t
            service_times[inst.instance_id] = (
                service_times.get(inst.instance_id, 0.0) + dur)
            push(t + dur, "depart", {"instance_id": inst.instance_id})
            return True
        rid, base_dur = stages[min(inst.stage, len(stages) - 1)]
        res = resources.get(rid)
        if res is None:
            warnings.append(f"rule references unknown resource {rid!r}")
            return False
        if res.breakdown_until is not None and t < res.breakdown_until:
            queues[rid].append(inst.instance_id)
            inst.state = "queued"
            if inst.queued_since is None:
                inst.queued_since = t
            return False
        units_needed = 1 if res.resource_type != "count" else int(
            inst.attributes.get("units", 1))
        if res.available_units >= units_needed and res.in_use < res.capacity:
            res.available_units -= units_needed
            res.in_use += units_needed
            res.last_change = t
            inst.state = "in_service"
            inst.service_start = t
            inst.resource_id = rid
            dur = float(inst.attributes.get(
                f"stage_{inst.stage}_duration", base_dur))
            service_times[inst.instance_id] = (
                service_times.get(inst.instance_id, 0.0) + dur)
            push(t + dur, "depart", {"instance_id": inst.instance_id})
            if inst.queued_since is not None:
                inst.wait_time += t - inst.queued_since
                inst.queued_since = None
            return True
        queues[rid].append(inst.instance_id)
        inst.state = "queued"
        if inst.queued_since is None:
            inst.queued_since = t
        return False

    def release_resource(inst: EntityInstance, t: float) -> None:
        rid = inst.resource_id
        if rid is None:
            return
        res = resources[rid]
        units = 1 if res.resource_type != "count" else int(inst.attributes.get("units", 1))
        res.available_units += units
        res.in_use -= units
        res.last_change = t
        # promote next in queue
        q = queues.get(rid, [])
        while q:
            nxt_id = q.pop(0)
            nxt = instances.get(nxt_id)
            if nxt is None or nxt.state != "queued":
                continue
            if try_allocate(nxt, t):
                break
        inst.resource_id = None

    # --- main loop ---------------------------------------------------------
    timeline: list[dict] = []
    waits: list[float] = []
    completed = 0
    processed = 0
    peak_queue = 0

    truncated = False
    while queue:
        ev = heapq.heappop(queue)
        processed += 1
        if processed > max_events:
            warnings.append(f"event limit {max_events} reached; run truncated")
            truncated = True
            break
        if ev.time > model.time.end:
            break
        t = ev.time

        # accumulate busy unit-time for resources
        for res in resources.values():
            res.busy_time += res.in_use * (t - res.last_change)
            res.last_change = t

        if ev.kind == "arrive":
            inst = instances[ev.payload["instance_id"]]
            if try_allocate(inst, t):
                pass
            peak_queue = max(peak_queue, max((len(q) for q in queues.values()), default=0))
        elif ev.kind == "depart":
            inst = instances[ev.payload["instance_id"]]
            release_resource(inst, t)
            stages = queue_stages.get(inst.entity_id, [])
            if inst.stage + 1 < len(stages):
                # finished one stage → advance to the next resource queue
                inst.stage += 1
                try_allocate(inst, t)
            else:
                inst.state = "done"
                inst.departure_time = t
                completed += 1
                if inst.wait_time > 0:
                    waits.append(inst.wait_time)
            # entity_departure events handled via model events; departure is terminal
        elif ev.kind == "model_event":
            med = ev.payload["event"]
            etype = med["event_type"]
            target = med.get("target")
            if etype == "entity_arrival":
                count = int(med.get("parameters", {}).get("count", 1))
                if target in entity_defs:
                    spawn(target, t, count)
            elif etype == "resource_breakdown":
                rid = target if target in resources else med.get("parameters", {}).get("resource")
                if rid and rid in resources:
                    res = resources[rid]
                    dur = float(med.get("parameters", {}).get("duration", 60))
                    res.breakdown_until = t + dur
                    # requeue in-service? keep simple: new arrivals queue until repair
                    push(t + dur, "model_event",
                         {"event": {**med, "event_type": "resource_repair",
                                    "parameters": {"resource": rid}}})
            elif etype == "resource_repair":
                rid = target if target in resources else med.get("parameters", {}).get("resource")
                if rid and rid in resources:
                    resources[rid].breakdown_until = None
            elif etype == "state_change":
                # record only; state machines are a stretch primitive
                timeline.append({"t": t, "kind": "state_change", "target": target,
                                 "to": med.get("parameters", {}).get("to")})
            elif etype == "threshold":
                pass  # threshold triggers evaluated via metrics post-run
            else:
                warnings.append(f"unhandled model event type {etype!r}")

        if ev.kind in ("arrive", "depart", "model_event") and len(timeline) < 20_000:
            timeline.append({"t": round(t, 6), "kind": ev.kind,
                             **{k: v for k, v in ev.payload.items() if k != "event"}})

    # finalize busy time
    end_t = model.time.end
    for res in resources.values():
        res.busy_time += res.in_use * (end_t - res.last_change)

    # --- metrics -----------------------------------------------------------
    metrics: dict[str, Any] = {}
    total_time = max(model.time.end - model.time.start, 1e-9)
    metrics["completed"] = completed
    metrics["spawned"] = len(instances)
    metrics["avg_waiting_time"] = round(sum(waits) / len(waits), 4) if waits else 0.0
    metrics["max_waiting_time"] = round(max(waits), 4) if waits else 0.0
    metrics["avg_service_time"] = round(
        sum(service_times.values()) / len(service_times), 4) if service_times else 0.0
    metrics["peak_queue_length"] = peak_queue
    metrics["final_queue_length"] = sum(len(q) for q in queues.values())
    for rid, res in resources.items():
        metrics[f"utilization.{rid}"] = round(res.busy_time / (res.capacity * total_time), 4)
        metrics[f"in_use.{rid}"] = res.in_use
    for m in model.metrics:
        if m.id not in metrics:
            # map declared metrics onto computed ones where possible
            key_map = {
                "throughput": "completed", "completion": "completed",
                "waiting_time": "avg_waiting_time", "queue_length": "peak_queue_length",
                "utilization": None, "count": "completed",
            }
            mapped = key_map.get(m.metric_type)
            if mapped:
                metrics[m.id] = metrics.get(mapped)
            elif m.metric_type == "utilization" and m.source in resources:
                metrics[m.id] = metrics[f"utilization.{m.source}"]
            elif m.source in metrics:
                metrics[m.id] = metrics[m.source]
            else:
                metrics[m.id] = None
                warnings.append(f"metric {m.id!r} could not be computed from engine outputs")

    status = "truncated" if truncated else "completed"
    if not truncated and len(instances) and completed == 0 and any(i.state != "done" for i in instances.values()):
        status = "completed_with_pending" if metrics["final_queue_length"] else status

    return RunResult(status=status, metrics=metrics, timeline=timeline,
                     warnings=warnings, event_count=processed)
