"""Gemini intelligence layer.

Gemini interprets natural language and produces/patches canonical model JSON.
It never executes code and never invents simulation results — the engine
computes outcomes and explanations are grounded in actual run output.
"""
from __future__ import annotations

import json
import os
from typing import Any

from pydantic import ValidationError

from simulacra.schema.model import SCHEMA_VERSION, SimModel

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

_SYSTEM_PROMPT = """You are the model-generation engine for Simulacra, a simulation environment.

Your job: convert a natural-language description of a system into a single JSON
object conforming EXACTLY to the Simulacra canonical schema below. Output only
JSON — no markdown, no commentary.

Rules:
- Use only the rule_type, event_type and metric_type values listed in the schema.
- Every id must be snake_case and unique across the whole model.
- Prefer explicit numeric values the user gave. When you must assume a value,
  record it in "assumptions" with source "ai_proposed" and confidence "assumed".
- Entities with initial_count > 0 spawn at simulation start. Use "interval"
  trigger events for recurring arrivals.
- For queueing systems use rule_type "resource_queue" with source=<entity id>,
  resource=<resource id>, parameters.service_duration=<minutes>.
- Keep models SMALL: at most ~6 entities, ~4 resources, ~8 events, ~6 rules.
- simulation_type is usually "discrete_event". For accumulation/depletion
  systems (energy storage, inventory, budgets, tanks) use "stock_flow" instead.
- In stock_flow models: declare stocks as variables with "role":"stock",
  "value"=initial level, optional "capacity". Every stock_inflow and
  stock_outflow rule's "source" MUST be the exact id of a role="stock"
  variable. Move quantity with rules stock_inflow/stock_outflow:
  parameters.rate is a number or {"variable":"<var_id>"}, optional
  "active_hours":[start,end] (model time units) and "efficiency".
  Outflows support "allow_unmet":true to track unmet demand. Metrics can
  use source "final_level.<stock_id>", "min_level.<stock_id>",
  "history.<stock_id>".
- time.end must cover the described operating period.
- UNITS MATTER: flow rates are multiplied by the simulation time step. If a
  rate is "per hour" (kW, deliveries/hour, units/hour), set time.unit="hour"
  and resolution in hours (e.g. 0.25). Never mix per-hour rates with
  minute-resolution time — that inflates flows 60x.

Schema (version %s):
{
  "schema_version": "%s",
  "name": string, "description": string, "domain": string,
  "simulation_type": "discrete_event",
  "time": {"start": number, "end": number, "unit": "minute", "resolution": 1},
  "entities": [{"id","name","entity_type","initial_count",
                "attributes": {name: {"type","default","unit","distribution"?}}}],
  "resources": [{"id","name","capacity","availability","resource_type"}],
  "variables": [{"id","name","type","value","unit","bounds"?,"modifiable"}],
  "relationships": [{"id","source","target","relationship_type"}],
  "events": [{"id","event_type","target","trigger":{"type","interval"?,"at"?},
              "parameters": {}}],
  "rules": [{"id","rule_type","source"?,"target"?,"resource"?,"parameters":{}}],
  "assumptions": [{"id","description","value"?,"unit"?,"source","confidence"}],
  "metrics": [{"id","name","metric_type","aggregation","source"}],
  "metadata": {}
}
Supported rule_type: resource_queue, resource_allocation, scheduled_event,
capacity_constraint, threshold_trigger, stock_inflow, stock_outflow.
Supported simulation_type: discrete_event, stock_flow (state_transition is
declared in the schema but NOT executable — do not use it).
Supported event_type: entity_arrival, entity_departure, resource_breakdown,
resource_repair, state_change, threshold.
Supported metric_type: count, throughput, utilization, waiting_time,
queue_length, stock_level, completion, availability, custom.
Supported relationship_type: dependency, resource_assignment, flow,
influence, containment.
Supported trigger.type: scheduled (needs at), interval (needs interval),
at_time (needs at), on_state (needs state).
""" % (SCHEMA_VERSION, SCHEMA_VERSION)

_CLARIFY_PROMPT = """You are Simulacra's clarification engine. Given a partially specified
simulation request and a draft model, list ONLY the missing facts that would
materially change simulation results. Return JSON: {"questions": [string]}.
At most 4 questions. If nothing material is missing, return {"questions": []}.
Output only JSON."""

_PATCH_PROMPT = """You are Simulacra's model editor. Given the current canonical model JSON
and a user instruction, produce a JSON PATCH object:
{"operations": [{"op": "replace"|"add"|"remove", "path": "/variables/0/value",
 "value": ...}]}
Paths use JSON-pointer style into the model object. Only modify what the
instruction requires. Never invent simulation results. Output only JSON."""

_EXPLAIN_PROMPT = """You are Simulacra's explanation engine. You are given a simulation
model summary and ACTUAL engine outputs (metrics). Explain what happened in
2-4 sentences, grounded ONLY in the provided numbers. Explicitly label any
model assumptions as assumptions, not facts. Never invent numbers that are
not in the provided results. Output plain text, no JSON."""


class GeminiUnavailable(RuntimeError):
    pass


def _client():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise GeminiUnavailable("GEMINI_API_KEY is not set")
    try:
        from google import genai
    except ImportError as e:  # pragma: no cover
        raise GeminiUnavailable("google-genai package not installed") from e
    return genai.Client(api_key=api_key)


def _generate(prompt: str, system: str | None = None, json_mode: bool = True) -> str:
    client = _client()
    config = None
    if json_mode:
        config = {"response_mime_type": "application/json"}
    kwargs: dict[str, Any] = {"model": MODEL_NAME, "contents": prompt}
    if config:
        kwargs["config"] = config
    if system:
        kwargs["config"] = {**(kwargs.get("config") or {}), "system_instruction": system}
    try:
        resp = client.models.generate_content(**kwargs)
    except Exception as e:
        raise GeminiUnavailable(f"Gemini request failed: {str(e)[:300]}") from e
    text = getattr(resp, "text", None)
    if not text:
        raise GeminiUnavailable("Gemini returned an empty response")
    return text


def _parse_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def generate_model(description: str, answers: list[str] | None = None) -> tuple[SimModel | None, list[str], str | None]:
    """NL description -> (model, clarification questions, raw error).

    Includes one validation-repair pass: if the generated model fails
    semantic/execution validation, the issues are fed back to Gemini once.
    """
    from simulacra.validation.validators import validate_model

    prompt = f"System description:\n{description}\n"
    if answers:
        prompt += "\nUser clarifications:\n" + "\n".join(f"- {a}" for a in answers) + "\n"
    try:
        raw = _generate(_SYSTEM_PROMPT + "\n\n" + prompt)
        data = _parse_json(raw)
        model = SimModel.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as e:
        # one repair attempt for malformed JSON / schema errors
        try:
            repair = _generate(
                "The following JSON failed schema validation. Fix it and return "
                "only valid JSON.\nError: " + str(e)[:2000] + "\n\nJSON:\n" + raw)
            data = _parse_json(repair)
            model = SimModel.model_validate(data)
        except Exception as e2:
            return None, [], f"model generation failed: {e2}"
    except GeminiUnavailable as e:
        return None, [], str(e)

    # validation-repair pass
    result = validate_model(model)
    if not result.valid:
        issues_text = "\n".join(f"- {i.message} (path: {i.path})" for i in result.issues)
        try:
            fix_prompt = (
                "This simulation model JSON failed validation. Fix ALL issues and "
                "return only corrected JSON.\n\nIssues:\n" + issues_text +
                "\n\nModel JSON:\n" + json.dumps(model.model_dump())[:12000])
            fixed_raw = _generate(_SYSTEM_PROMPT + "\n\n" + fix_prompt)
            fixed = SimModel.model_validate(_parse_json(fixed_raw))
            if validate_model(fixed).valid:
                model = fixed
        except Exception:
            pass  # keep original model; caller sees validation issues

    # ask clarifying questions only on the initial generation — once the
    # user has answered, regenerate without re-asking
    questions = [] if answers else clarification_questions(
        description, model.model_dump())
    return model, questions, None


def clarification_questions(description: str, draft: dict | None = None) -> list[str]:
    prompt = f"Request:\n{description}\n"
    if draft:
        prompt += "\nDraft model:\n" + json.dumps(draft)[:6000] + "\n"
    try:
        data = _parse_json(_generate(_CLARIFY_PROMPT + "\n\n" + prompt))
        qs = data.get("questions", [])
        return [str(q) for q in qs][:4]
    except Exception:
        return []


def propose_patch(model_json: dict, instruction: str) -> dict:
    """Return {"operations": [...]} patch proposal. Raises on failure."""
    prompt = (f"Current model:\n{json.dumps(model_json)[:12000]}\n\n"
              f"Instruction: {instruction}\n")
    return _parse_json(_generate(_PATCH_PROMPT + "\n\n" + prompt))


def apply_patch(model_json: dict, operations: list[dict]) -> dict:
    """Apply JSON-pointer-ish patch ops to a model dict. Returns new dict."""
    import copy
    doc = copy.deepcopy(model_json)
    for op in operations:
        path = op.get("path", "").strip("/")
        parts = [p for p in path.split("/") if p != ""]
        if not parts:
            continue
        *parents, last = parts
        node = doc
        try:
            for p in parents:
                node = node[int(p)] if isinstance(node, list) else node[p]
            if op["op"] == "remove":
                if isinstance(node, list):
                    node.pop(int(last))
                else:
                    node.pop(last, None)
            elif op["op"] == "add":
                if isinstance(node, list):
                    node.insert(int(last), op.get("value"))
                else:
                    node[last] = op.get("value")
            elif op["op"] == "replace":
                if isinstance(node, list):
                    node[int(last)] = op.get("value")
                else:
                    node[last] = op.get("value")
        except (KeyError, IndexError, ValueError, TypeError):
            continue
    return doc


def explain_result(model_summary: dict, metrics: dict, warnings: list[str] | None = None) -> str:
    payload = {
        "model": model_summary,
        "engine_results": metrics,
        "warnings": warnings or [],
    }
    try:
        return _generate(_EXPLAIN_PROMPT + "\n\nData:\n" + json.dumps(payload)[:8000],
                         json_mode=False).strip()
    except GeminiUnavailable as e:
        return f"(explanation unavailable: {e})"
