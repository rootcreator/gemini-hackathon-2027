"""Three-level model validation: structural → semantic → execution-support.

Structural validation is handled by Pydantic. This module performs semantic
validation (references, bounds, rule compatibility) and execution validation
(whether the engine supports the model).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from simulacra.schema.model import SimModel


@dataclass
class ValidationIssue:
    level: str  # "semantic" | "execution"
    code: str
    message: str
    path: str = ""


@dataclass
class ValidationResult:
    valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)

    def errors(self) -> list[dict]:
        return [{"level": i.level, "code": i.code, "message": i.message, "path": i.path} for i in self.issues]


def validate_semantic(model: SimModel) -> ValidationResult:
    issues: list[ValidationIssue] = []

    ids = {
        "entity": {e.id for e in model.entities},
        "resource": {r.id for r in model.resources},
        "variable": {v.id for v in model.variables},
        "event": {e.id for e in model.events},
        "rule": {r.id for r in model.rules},
        "metric": {m.id for m in model.metrics},
    }
    all_ids = set().union(*ids.values())
    if len(all_ids) != sum(len(s) for s in ids.values()):
        issues.append(ValidationIssue("semantic", "duplicate_id", "Duplicate ids across model elements"))

    for rel in model.relationships:
        for endpoint, kind in ((rel.source, "element"), (rel.target, "element")):
            if endpoint not in all_ids:
                issues.append(ValidationIssue(
                    "semantic", "bad_reference",
                    f"Relationship {rel.id} references unknown {kind} {endpoint!r}",
                    f"relationships.{rel.id}"))

    for ev in model.events:
        if ev.target not in all_ids:
            issues.append(ValidationIssue(
                "semantic", "bad_reference",
                f"Event {ev.id} targets unknown element {ev.target!r}",
                f"events.{ev.id}"))
        if ev.trigger.type == "interval" and not ev.trigger.interval:
            issues.append(ValidationIssue(
                "semantic", "missing_param",
                f"Interval event {ev.id} lacks trigger.interval", f"events.{ev.id}"))
        if ev.trigger.type == "at_time" and ev.trigger.at is None:
            issues.append(ValidationIssue(
                "semantic", "missing_param",
                f"At-time event {ev.id} lacks trigger.at", f"events.{ev.id}"))

    for rule in model.rules:
        for ref_name, ref in (("source", rule.source), ("target", rule.target), ("resource", rule.resource)):
            if ref is not None and ref not in all_ids:
                issues.append(ValidationIssue(
                    "semantic", "bad_reference",
                    f"Rule {rule.id} {ref_name} references unknown element {ref!r}",
                    f"rules.{rule.id}"))
        if rule.rule_type == "resource_queue" and not rule.resource:
            issues.append(ValidationIssue(
                "semantic", "missing_param",
                f"resource_queue rule {rule.id} requires a resource", f"rules.{rule.id}"))

    for var in model.variables:
        if var.bounds:
            lo, hi = var.bounds.get("min"), var.bounds.get("max")
            if lo is not None and hi is not None and lo > hi:
                issues.append(ValidationIssue(
                    "semantic", "bad_bounds",
                    f"Variable {var.id} has min > max", f"variables.{var.id}"))

    for metric in model.metrics:
        if metric.source and "." not in metric.source and metric.source not in all_ids:
            # sources like "delivery.completed" are dotted paths; bare ids must exist
            issues.append(ValidationIssue(
                "semantic", "bad_reference",
                f"Metric {metric.id} source {metric.source!r} does not resolve",
                f"metrics.{metric.id}"))

    return ValidationResult(valid=not issues, issues=issues)


# Rule types the discrete-event engine actually implements.
SUPPORTED_DISCRETE_RULES = {
    "resource_queue",
    "resource_allocation",
    "scheduled_event",
    "capacity_constraint",
    "threshold_trigger",
}

SUPPORTED_STOCK_RULES = {
    "stock_inflow",
    "stock_outflow",
    "capacity_constraint",
    "scheduled_event",
}

SUPPORTED_EVENT_TYPES = {
    "entity_arrival",
    "entity_departure",
    "resource_breakdown",
    "resource_repair",
    "state_change",
    "threshold",
}


def validate_execution(model: SimModel) -> ValidationResult:
    issues: list[ValidationIssue] = []

    if model.simulation_type == "stock_flow":
        allowed_rules = SUPPORTED_STOCK_RULES
        if not any(v.role == "stock" for v in model.variables):
            issues.append(ValidationIssue(
                "execution", "no_stocks",
                "stock_flow model requires at least one variable with role='stock'"))
        if not model.variables:
            issues.append(ValidationIssue(
                "execution", "empty_model", "stock_flow model has no variables"))
    elif model.simulation_type in ("discrete_event", "hybrid"):
        allowed_rules = SUPPORTED_DISCRETE_RULES
        if model.simulation_type == "hybrid":
            issues.append(ValidationIssue(
                "execution", "hybrid_partial",
                "hybrid models run only the discrete-event engine in the MVP; "
                "stock_flow rules will be ignored"))
    else:
        issues.append(ValidationIssue(
            "execution", "unsupported_type",
            f"simulation_type {model.simulation_type!r} is not executable in the MVP engine"))
        return ValidationResult(valid=False, issues=issues)

    for rule in model.rules:
        if rule.rule_type not in allowed_rules:
            issues.append(ValidationIssue(
                "execution", "unsupported_rule",
                f"Rule type {rule.rule_type!r} (rule {rule.id}) is not implemented "
                f"for simulation_type {model.simulation_type!r}"))

    for ev in model.events:
        if ev.event_type not in SUPPORTED_EVENT_TYPES:
            issues.append(ValidationIssue(
                "execution", "unsupported_event",
                f"Event type {ev.event_type!r} (event {ev.id}) is not implemented by the MVP engine"))

    if model.simulation_type in ("discrete_event", "hybrid") and \
            not model.entities and not model.resources and not model.variables:
        issues.append(ValidationIssue(
            "execution", "empty_model", "Model has no entities, resources or variables to simulate"))

    # stock rules must reference stock variables
    if model.simulation_type == "stock_flow":
        stock_ids = {v.id for v in model.variables if v.role == "stock"}
        for rule in model.rules:
            if rule.rule_type in ("stock_inflow", "stock_outflow") and \
                    rule.source not in stock_ids:
                issues.append(ValidationIssue(
                    "execution", "bad_stock_ref",
                    f"Rule {rule.id} source {rule.source!r} is not a stock variable",
                    f"rules.{rule.id}"))

    return ValidationResult(valid=not issues, issues=issues)


def validate_model(model: SimModel) -> ValidationResult:
    """Full pipeline. Structural errors are raised by Pydantic before this."""
    results = [validate_semantic(model), validate_execution(model)]
    issues = [i for r in results for i in r.issues]
    return ValidationResult(valid=not issues, issues=issues)
