"""Canonical simulation model schema (versioned, shared contract).

Gemini generates JSON conforming to this schema. The engine executes it.
Never let the model contain executable code.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = "0.1.0"


class TimeSpec(BaseModel):
    start: float = 0.0
    end: float = Field(gt=0)
    unit: str = "minute"
    resolution: float = Field(default=1.0, gt=0)


class AttributeDef(BaseModel):
    type: Literal["integer", "number", "boolean", "string", "categorical"]
    default: Any = None
    unit: Optional[str] = None
    distribution: Optional[dict] = None  # e.g. {"kind": "uniform", "min": 10, "max": 25}


class EntityDef(BaseModel):
    id: str
    name: str
    entity_type: str = "generic"
    attributes: dict[str, AttributeDef] = Field(default_factory=dict)
    initial_count: int = Field(default=1, ge=0)


class ResourceDef(BaseModel):
    id: str
    name: str
    capacity: int = Field(default=1, ge=1)
    availability: float = Field(default=1.0, ge=0, le=1)
    resource_type: Literal["exclusive", "shared", "count"] = "exclusive"


class VariableDef(BaseModel):
    id: str
    name: str
    type: Literal["integer", "number", "boolean", "categorical"]
    value: Any
    unit: Optional[str] = None
    bounds: Optional[dict] = None
    modifiable: bool = True
    value_type: Optional[Literal["constant", "distribution"]] = None
    distribution: Optional[dict] = None
    role: Literal["parameter", "stock"] = "parameter"
    capacity: Optional[float] = Field(default=None, ge=0)  # stock upper bound


class RelationshipDef(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: Literal[
        "dependency", "resource_assignment", "flow", "influence", "containment"
    ]


class EventTrigger(BaseModel):
    type: Literal["scheduled", "interval", "at_time", "on_state"]
    interval: Optional[float] = None
    unit: Optional[str] = None
    at: Optional[float] = None
    state: Optional[str] = None


class EventDef(BaseModel):
    id: str
    event_type: Literal[
        "entity_arrival", "entity_departure", "resource_breakdown",
        "resource_repair", "state_change", "threshold", "custom"
    ]
    target: str
    trigger: EventTrigger
    parameters: dict[str, Any] = Field(default_factory=dict)


class RuleDef(BaseModel):
    id: str
    rule_type: Literal[
        "resource_queue", "resource_allocation", "stock_inflow",
        "stock_outflow", "state_transition", "scheduled_event",
        "capacity_constraint", "threshold_trigger"
    ]
    source: Optional[str] = None
    target: Optional[str] = None
    resource: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class AssumptionDef(BaseModel):
    id: str
    description: str
    value: Any = None
    unit: Optional[str] = None
    source: Literal["user_provided", "model_default", "ai_proposed", "imported_data"] = "model_default"
    confidence: Literal["explicit", "estimated", "assumed"] = "assumed"


class MetricDef(BaseModel):
    id: str
    name: str
    metric_type: Literal[
        "count", "throughput", "utilization", "waiting_time",
        "queue_length", "stock_level", "completion", "availability", "custom"
    ]
    aggregation: Literal["sum", "avg", "max", "min", "last", "time_series"] = "sum"
    source: str


class SimModel(BaseModel):
    schema_version: str = SCHEMA_VERSION
    model_id: str = "model"
    name: str
    description: str = ""
    domain: str = "general"
    simulation_type: Literal["discrete_event", "stock_flow", "state_transition", "hybrid"] = "discrete_event"
    time: TimeSpec
    entities: list[EntityDef] = Field(default_factory=list)
    resources: list[ResourceDef] = Field(default_factory=list)
    variables: list[VariableDef] = Field(default_factory=list)
    relationships: list[RelationshipDef] = Field(default_factory=list)
    events: list[EventDef] = Field(default_factory=list)
    rules: list[RuleDef] = Field(default_factory=list)
    assumptions: list[AssumptionDef] = Field(default_factory=list)
    metrics: list[MetricDef] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("schema_version")
    @classmethod
    def check_version(cls, v: str) -> str:
        if v != SCHEMA_VERSION:
            raise ValueError(f"unsupported schema_version {v!r}, expected {SCHEMA_VERSION!r}")
        return v
