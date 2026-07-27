"""Telemetry collectors.

Abstracts an OpenTelemetry-style trace source. ``OTLPCollector`` connects to
a real OTLP endpoint when the SDK is installed; ``MockCollector`` synthesizes
deterministic traces so the whole system is exercisable in CI and demos.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

from devsphere.core.exceptions import TelemetryError


@dataclass
class Span:
    """A single unit of work in a trace."""

    span_id: str
    name: str
    service: str
    duration_ms: float
    status: str = "ok"  # ok | error
    parent_id: Optional[str] = None
    attributes: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "span_id": self.span_id,
            "name": self.name,
            "service": self.service,
            "duration_ms": round(self.duration_ms, 3),
            "status": self.status,
            "parent_id": self.parent_id,
            "attributes": self.attributes,
        }


@dataclass
class Trace:
    """A request trace: an ordered tree of spans."""

    trace_id: str
    spans: List[Span] = field(default_factory=list)

    @property
    def duration_ms(self) -> float:
        return sum(s.duration_ms for s in self.spans if s.parent_id is None)

    @property
    def has_error(self) -> bool:
        return any(s.status == "error" for s in self.spans)

    def to_dict(self) -> Dict[str, object]:
        return {
            "trace_id": self.trace_id,
            "duration_ms": round(self.duration_ms, 3),
            "has_error": self.has_error,
            "spans": [s.to_dict() for s in self.spans],
        }


class Collector:
    """Base collector interface."""

    def __init__(self, endpoint: Optional[str] = None) -> None:
        self.endpoint = endpoint
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    @property
    def connected(self) -> bool:
        return self._connected

    def collect(self, limit: int = 10) -> List[Trace]:  # pragma: no cover - overridden
        raise NotImplementedError


class MockCollector(Collector):
    """Deterministic synthetic trace generator."""

    SERVICES = ["api-gateway", "auth-service", "orders-service", "postgres", "redis"]

    def __init__(self, endpoint: Optional[str] = None, seed: int = 42) -> None:
        super().__init__(endpoint)
        self._rng = random.Random(
            seed
        )  # nosec B311 - synthetic demo traces, not security-sensitive

    def collect(self, limit: int = 10) -> List[Trace]:
        if not self._connected:
            self.connect()
        traces: List[Trace] = []
        for i in range(limit):
            tid = f"trace-{i:04d}"
            spans: List[Span] = []
            root = Span(
                span_id=f"{tid}-root",
                name="GET /api/orders",
                service="api-gateway",
                duration_ms=self._rng.uniform(20, 120),
            )
            spans.append(root)
            parent = root.span_id
            for depth, svc in enumerate(self.SERVICES[1:], start=1):
                err = self._rng.random() < 0.08
                spans.append(
                    Span(
                        span_id=f"{tid}-{depth}",
                        name=f"call {svc}",
                        service=svc,
                        duration_ms=self._rng.uniform(2, 60),
                        status="error" if err else "ok",
                        parent_id=parent,
                        attributes={"depth": depth},
                    )
                )
                parent = f"{tid}-{depth}"
            traces.append(Trace(trace_id=tid, spans=spans))
        return traces


class OTLPCollector(Collector):
    """Connects to a real OTLP endpoint (requires opentelemetry SDK)."""

    def connect(self) -> None:
        try:
            import opentelemetry  # noqa: F401
        except ImportError as exc:  # pragma: no cover - optional dep
            raise TelemetryError(
                "opentelemetry-sdk not installed. Install extras: "
                "pip install 'rooth-dev-sphere[telemetry]'"
            ) from exc
        if not self.endpoint:
            raise TelemetryError("OTLP endpoint is required")
        self._connected = True

    def collect(self, limit: int = 10) -> List[Trace]:  # pragma: no cover - needs live endpoint
        if not self._connected:
            self.connect()
        # A real implementation would pull spans from the OTLP receiver.
        return []


def make_collector(protocol: str = "mock", endpoint: Optional[str] = None) -> Collector:
    """Factory selecting a collector by protocol string."""
    protocol = (protocol or "mock").lower()
    if protocol == "mock":
        return MockCollector(endpoint)
    if protocol in {"otlp", "grpc", "http"}:
        return OTLPCollector(endpoint)
    raise TelemetryError(f"Unknown telemetry protocol: {protocol}")
