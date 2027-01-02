"""Stock-and-flow simulation engine (time-stepped, deterministic).

Models accumulate and deplete quantities over time: inventory, energy
storage, cash, capacity buffers. Stocks are variables with role="stock";
stock_inflow / stock_outflow rules move quantity at a rate per time unit.

Rate specification (rule.parameters.rate):
  - number                      constant rate
  - {"variable": "<var_id>"}    rate tracked from a model variable
  - {"min_variable": ..., "max_variable": ...}  not supported in MVP

Optional parameters:
  - active_hours: [start, end]  rule only applies inside this window (model time units)
  - efficiency: 0..1            fraction of rate actually transferred
  - allow_unmet: true           outflows may exceed available stock (tracks unmet)
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from simulacra.schema.model import SimModel
from simulacra.engine.discrete import RunResult, _sample

ENGINE_VERSION = "0.1.0"
MAX_STOCK = 1e12


@dataclass
class StockState:
    id: str
    level: float
    capacity: float | None
    floor: float = 0.0          # lowest level the stock may drain to
    min_level: float = 0.0      # lowest level observed (metric)
    history: list[tuple[float, float]] = field(default_factory=list)


def _rate_value(rate_spec: Any, variables: dict[str, Any]) -> float:
    if isinstance(rate_spec, (int, float)):
        return float(rate_spec)
    if isinstance(rate_spec, dict):
        ref = rate_spec.get("variable")
        if ref is not None:
            return float(variables.get(ref, rate_spec.get("default", 0.0)))
        if "value" in rate_spec:
            return float(rate_spec["value"])
    return 0.0


def _in_window(t: float, rule_params: dict) -> bool:
    hours = rule_params.get("active_hours")
    if not hours or len(hours) != 2:
        return True
    start, end = float(hours[0]), float(hours[1])
    if start <= end:
        return start <= t < end
    return t >= start or t < end  # overnight window


def run_stock_flow(
    model: SimModel,
    scenario_overrides: dict[str, Any] | None = None,
    seed: int = 42,
) -> RunResult:
    overrides = scenario_overrides or {}
    rng = random.Random(seed)
    warnings: list[str] = []

    variables: dict[str, Any] = {}
    for v in model.variables:
        if v.id in overrides:
            variables[v.id] = overrides[v.id]
        elif v.distribution:
            variables[v.id] = _sample(v.distribution, rng, v.value)
        else:
            variables[v.id] = v.value

    stocks: dict[str, StockState] = {}
    for v in model.variables:
        if v.role == "stock":
            level = float(variables.get(v.id, v.value) or 0.0)
            capacity = v.capacity
            if capacity is None and v.bounds:
                capacity = v.bounds.get("max")
            floor = float(v.bounds.get("min", 0.0)) if v.bounds else 0.0
            stocks[v.id] = StockState(
                id=v.id, level=level, capacity=capacity,
                floor=floor, min_level=level,
            )

    if not stocks:
        return RunResult(status="failed",
                         metrics={}, warnings=["no stock variables declared"],
                         engine_version=ENGINE_VERSION)

    flows = []
    for rule in model.rules:
        if rule.rule_type in ("stock_inflow", "stock_outflow"):
            if not rule.source or rule.source not in stocks:
                warnings.append(f"rule {rule.id} references unknown stock {rule.source!r}")
                continue
            flows.append(rule)
        elif rule.rule_type == "capacity_constraint":
            # implicit: stocks always clamp to capacity
            continue
        elif rule.rule_type == "scheduled_event":
            continue
        else:
            warnings.append(f"rule type {rule.rule_type!r} ignored by stock-flow engine")

    both = ({r.source for r in flows if r.rule_type == "stock_inflow"}
            & {r.source for r in flows if r.rule_type == "stock_outflow"})
    for sid in sorted(both):
        warnings.append(
            f"stock {sid!r} has both inflow and outflow rules; inflows are "
            "applied before outflows within each time step")

    dt = float(model.time.resolution or 1.0)
    t = float(model.time.start)
    end = float(model.time.end)
    steps = int((end - t) / dt)
    if steps <= 0 or steps > 2_000_000:
        return RunResult(status="failed",
                         metrics={}, warnings=[f"invalid step count {steps}"],
                         engine_version=ENGINE_VERSION)

    unmet: dict[str, float] = {sid: 0.0 for sid in stocks}
    sample_every = max(1, steps // 500)  # keep history bounded
    inflow_totals: dict[str, float] = {sid: 0.0 for sid in stocks}
    outflow_totals: dict[str, float] = {sid: 0.0 for sid in stocks}

    for step in range(steps):
        now = t + step * dt
        # inflows first, then outflows
        for rule in flows:
            sid = rule.source
            st = stocks[sid]
            if not _in_window(now, rule.parameters):
                continue
            rate = _rate_value(rule.parameters.get("rate", 0), variables)
            eff = float(rule.parameters.get("efficiency", 1.0))
            amount = rate * eff * dt
            if rule.rule_type == "stock_inflow":
                st.level = min(st.level + amount,
                               st.capacity if st.capacity is not None else MAX_STOCK)
                inflow_totals[sid] += amount
            else:  # outflow
                allow_unmet = bool(rule.parameters.get("allow_unmet", False))
                if st.level >= amount or allow_unmet:
                    if allow_unmet:
                        unmet[sid] += max(0.0, amount - st.level)
                        actual = amount
                    else:
                        actual = min(amount, st.level)
                    st.level = max(st.floor, st.level - actual)
                    outflow_totals[sid] += actual
                else:
                    unmet[sid] += amount - st.level
                    drained = st.level - st.floor
                    st.level = st.floor
                    outflow_totals[sid] += max(0.0, drained)

        for st in stocks.values():
            if st.capacity is not None:
                st.level = min(st.level, st.capacity)
            st.level = max(st.level, st.floor)
            st.min_level = min(st.min_level, st.level)
            if step % sample_every == 0 or step == steps - 1:
                st.history.append((round(now, 6), round(st.level, 6)))

    metrics: dict[str, Any] = {}
    horizon = end - t
    for sid, st in stocks.items():
        metrics[f"final_level.{sid}"] = round(st.level, 4)
        metrics[f"min_level.{sid}"] = round(st.min_level, 4)
        metrics[f"inflow_total.{sid}"] = round(inflow_totals[sid], 4)
        metrics[f"outflow_total.{sid}"] = round(outflow_totals[sid], 4)
        if unmet[sid] > 0:
            metrics[f"unmet.{sid}"] = round(unmet[sid], 4)
        # expose history under a stable key
        metrics[f"history.{sid}"] = st.history

    for m in model.metrics:
        if m.id in metrics:
            continue
        src = m.source or ""
        if src.startswith("history.") and src[8:] in stocks:
            metrics[m.id] = stocks[src[8:]].history
        elif src in metrics:
            metrics[m.id] = metrics[src]
        elif m.metric_type == "stock_level":
            target = src.split(".")[-1] if src else next(iter(stocks), None)
            metrics[m.id] = metrics.get(f"final_level.{target}")
        else:
            metrics[m.id] = None
            warnings.append(f"metric {m.id!r} could not be computed")

    return RunResult(status="completed", metrics=metrics, warnings=warnings,
                     engine_version=ENGINE_VERSION)


def run_model(model: SimModel, overrides: dict | None, seed: int = 42) -> RunResult:
    """Dispatch on simulation_type."""
    if model.simulation_type == "stock_flow":
        return run_stock_flow(model, overrides, seed)
    # discrete_event and hybrid: run discrete engine (hybrid stock rules are
    # reported as warnings by validation in MVP)
    from simulacra.engine.discrete import run_discrete_event
    return run_discrete_event(model, overrides, seed)
