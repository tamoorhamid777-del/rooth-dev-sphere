"""Tests for the telemetry pillar."""

from __future__ import annotations

import pytest

from devsphere.core.exceptions import TelemetryError
from devsphere.telemetry.collector import (
    MockCollector,
    OTLPCollector,
    Trace,
    make_collector,
)
from devsphere.telemetry.flow import Breakpoint, DataFlowEngine, PerformanceHeatmap


def test_mock_collector_deterministic():
    a = MockCollector(seed=1).collect(limit=5)
    b = MockCollector(seed=1).collect(limit=5)
    assert len(a) == len(b) == 5
    assert a[0].to_dict() == b[0].to_dict()


def test_trace_properties():
    traces = MockCollector().collect(limit=3)
    for t in traces:
        assert t.duration_ms >= 0
        assert isinstance(t.has_error, bool)
        d = t.to_dict()
        assert "spans" in d


def test_make_collector_mock():
    assert isinstance(make_collector("mock"), MockCollector)


def test_make_collector_otlp():
    assert isinstance(make_collector("otlp", "http://x"), OTLPCollector)


def test_make_collector_unknown():
    with pytest.raises(TelemetryError):
        make_collector("bogus")


def test_otlp_requires_endpoint_or_sdk():
    c = OTLPCollector(endpoint=None)
    with pytest.raises(TelemetryError):
        c.connect()


def test_flow_particles():
    traces = MockCollector().collect(limit=2)
    engine = DataFlowEngine()
    snapshot = engine.process(traces)
    assert snapshot["trace_count"] == 2
    assert len(snapshot["particles"]) > 0
    assert all("color" in p for p in snapshot["particles"])


def test_breakpoint_traps_service():
    engine = DataFlowEngine()
    bp = engine.add_breakpoint("postgres")
    traces = MockCollector().collect(limit=3)
    engine.process(traces)
    assert bp.service == "postgres"


def test_breakpoint_condition_error():
    from devsphere.telemetry.flow import FlowParticle

    bp = Breakpoint(service="db", condition="error")
    ok = FlowParticle("t", "a", "db", 1.0, "ok")
    err = FlowParticle("t", "a", "db", 1.0, "error")
    assert bp.check(ok) is False
    assert bp.check(err) is True


def test_breakpoint_disabled():
    from devsphere.telemetry.flow import FlowParticle

    bp = Breakpoint(service="db", enabled=False)
    assert bp.check(FlowParticle("t", "a", "db", 1.0, "error")) is False


def test_heatmap():
    hm = PerformanceHeatmap()
    hm.record("svc", 50.0, "ok")
    hm.record("svc", 150.0, "error")
    assert hm.avg_ms("svc") == 100.0
    assert hm.error_rate("svc") == 0.5
    assert hm.color_for("svc").startswith("#")
    assert hm.avg_ms("missing") == 0.0
    rows = hm.summary()
    assert rows[0]["service"] == "svc"
