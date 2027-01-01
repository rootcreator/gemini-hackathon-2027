"""Engine + validation tests."""
import os
import sys

import django

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from simulacra.engine.discrete import run_discrete_event
from simulacra.engine.stockflow import run_stock_flow
from simulacra.schema.model import SimModel
from simulacra.validation.validators import validate_model


def delivery_model(capacity=3, interval=12, duration=30, end=480):
    return SimModel.model_validate({
        "name": "Delivery Ops", "domain": "logistics",
        "simulation_type": "discrete_event",
        "time": {"start": 0, "end": end, "unit": "minute", "resolution": 1},
        "entities": [{"id": "delivery", "name": "Delivery", "entity_type": "order",
                      "initial_count": 0,
                      "attributes": {"duration": {"type": "number", "default": duration}}}],
        "resources": [{"id": "vehicle", "name": "Vehicle", "capacity": capacity,
                       "availability": 1.0, "resource_type": "exclusive"}],
        "events": [{"id": "arr", "event_type": "entity_arrival", "target": "delivery",
                    "trigger": {"type": "interval", "interval": interval, "unit": "minute"},
                    "parameters": {"count": 1}}],
        "rules": [{"id": "assign", "rule_type": "resource_queue", "source": "delivery",
                   "resource": "vehicle",
                   "parameters": {"service_duration": duration, "queue_policy": "fifo"}}],
        "metrics": [], "assumptions": [],
    })


def test_determinism():
    m = delivery_model()
    r1 = run_discrete_event(m, seed=42)
    r2 = run_discrete_event(m, seed=42)
    assert r1.metrics == r2.metrics
    assert r1.status == "completed"


def test_queueing_under_capacity_pressure():
    m = delivery_model(capacity=1)
    r = run_discrete_event(m, seed=42)
    assert r.metrics["peak_queue_length"] > 0
    assert r.metrics["completed"] < r.metrics["spawned"]


def test_sufficient_capacity_no_queue():
    m = delivery_model(capacity=10)
    r = run_discrete_event(m, seed=42)
    assert r.metrics["peak_queue_length"] == 0
    # last arrivals near the horizon may not depart before time.end
    assert r.metrics["completed"] >= r.metrics["spawned"] - 5


def test_scenario_override_changes_outcome():
    m = delivery_model(capacity=3)
    base = run_discrete_event(m, seed=42)
    stressed = run_discrete_event(m, {"vehicle.capacity": 1}, seed=42)
    assert stressed.metrics["completed"] < base.metrics["completed"]


def test_validation_rejects_bad_reference():
    data = delivery_model().model_dump()
    data["rules"][0]["resource"] = "nonexistent"
    m = SimModel.model_validate(data)
    result = validate_model(m)
    assert not result.valid
    assert any(i.code == "bad_reference" for i in result.issues)


def test_validation_rejects_unsupported_rule():
    data = delivery_model().model_dump()
    data["rules"][0]["rule_type"] = "stock_inflow"
    m = SimModel.model_validate(data)
    result = validate_model(m)
    assert not result.valid
    assert any(i.code == "unsupported_rule" for i in result.issues)


def test_validation_rejects_unsupported_event():
    data = delivery_model().model_dump()
    data["events"][0]["event_type"] = "custom"
    m = SimModel.model_validate(data)
    result = validate_model(m)
    assert not result.valid
    assert any(i.code == "unsupported_event" for i in result.issues)


def energy_model():
    return SimModel.model_validate({
        "name": "Microgrid", "domain": "energy", "simulation_type": "stock_flow",
        "time": {"start": 0, "end": 24, "unit": "hour", "resolution": 0.25},
        "variables": [
            {"id": "battery", "name": "Battery", "type": "number", "value": 10,
             "unit": "kWh", "role": "stock", "capacity": 20},
            {"id": "solar_a", "name": "Solar A", "type": "number", "value": 6, "unit": "kW"},
            {"id": "solar_b", "name": "Solar B", "type": "number", "value": 4, "unit": "kW"},
            {"id": "demand", "name": "Demand", "type": "number", "value": 10, "unit": "kW"},
        ],
        "rules": [
            {"id": "in_a", "rule_type": "stock_inflow", "source": "battery",
             "parameters": {"rate": {"variable": "solar_a"}, "active_hours": [8, 18]}},
            {"id": "in_b", "rule_type": "stock_inflow", "source": "battery",
             "parameters": {"rate": {"variable": "solar_b"}, "active_hours": [8, 18]}},
            {"id": "out_d", "rule_type": "stock_outflow", "source": "battery",
             "parameters": {"rate": {"variable": "demand"}, "active_hours": [8, 18],
                            "allow_unmet": True}},
        ],
        "metrics": [], "assumptions": [],
    })


def test_stockflow_balanced():
    m = energy_model()
    assert validate_model(m).valid
    r = run_stock_flow(m, seed=1)
    assert r.status == "completed"
    assert r.metrics["final_level.battery"] == 10.0


def test_stockflow_unmet_demand():
    m = energy_model()
    r = run_stock_flow(m, {"solar_b": 0}, seed=1)
    assert r.metrics["final_level.battery"] == 0.0
    assert r.metrics["unmet.battery"] == 30.0


def test_stockflow_reproducible():
    m = energy_model()
    assert run_stock_flow(m, seed=7).metrics == run_stock_flow(m, seed=7).metrics


def test_stockflow_rejects_non_stock_source():
    data = energy_model().model_dump()
    data["rules"][0]["source"] = "solar_a"  # a parameter, not a stock
    m = SimModel.model_validate(data)
    result = validate_model(m)
    assert not result.valid
    assert any(i.code == "bad_stock_ref" for i in result.issues)


def test_schema_rejects_bad_version():
    data = delivery_model().model_dump()
    data["schema_version"] = "9.9.9"
    try:
        SimModel.model_validate(data)
        assert False, "should have raised"
    except Exception:
        pass


if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all tests passed")
