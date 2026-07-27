"""Live data-flow visualization model.

Turns collected traces into a stream of "particle" events the 3D viewer
animates along the code-city bridges, plus breakpoint barriers and a
performance heatmap that colors nodes by execution time / error rate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from devsphere.telemetry.collector import Trace


@dataclass
class FlowParticle:
    """A payload traveling between two services/nodes."""

    trace_id: str
    from_service: str
    to_service: str
    duration_ms: float
    status: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "type": "particle",
            "trace_id": self.trace_id,
            "from": self.from_service,
            "to": self.to_service,
            "duration_ms": round(self.duration_ms, 3),
            "status": self.status,
            "color": "#ff5470" if self.status == "error" else "#4ea1ff",
        }


@dataclass
class Breakpoint:
    """A spatial barrier that pauses flow and expands variable state."""

    service: str
    condition: Optional[str] = None
    enabled: bool = True
    hits: int = 0

    def check(self, particle: FlowParticle) -> bool:
        """Return True if this breakpoint traps the given particle."""
        if not self.enabled:
            return False
        if particle.to_service != self.service:
            return False
        if self.condition == "error" and particle.status != "error":
            return False
        self.hits += 1
        return True


class PerformanceHeatmap:
    """Aggregates per-service timing / error stats into heat colors."""

    def __init__(self) -> None:
        self._total: Dict[str, float] = {}
        self._count: Dict[str, int] = {}
        self._errors: Dict[str, int] = {}

    def record(self, service: str, duration_ms: float, status: str) -> None:
        self._total[service] = self._total.get(service, 0.0) + duration_ms
        self._count[service] = self._count.get(service, 0) + 1
        if status == "error":
            self._errors[service] = self._errors.get(service, 0) + 1

    def avg_ms(self, service: str) -> float:
        c = self._count.get(service, 0)
        return self._total.get(service, 0.0) / c if c else 0.0

    def error_rate(self, service: str) -> float:
        c = self._count.get(service, 0)
        return self._errors.get(service, 0) / c if c else 0.0

    def color_for(self, service: str) -> str:
        avg = self.avg_ms(service)
        intensity = min(1.0, avg / 100.0)
        r = int(60 + 195 * intensity)
        g = int(200 * (1 - intensity))
        return f"#{r:02x}{g:02x}40"

    def summary(self) -> List[Dict[str, object]]:
        rows = []
        for svc in sorted(self._count):
            rows.append(
                {
                    "service": svc,
                    "avg_ms": round(self.avg_ms(svc), 3),
                    "error_rate": round(self.error_rate(svc), 4),
                    "calls": self._count[svc],
                    "color": self.color_for(svc),
                }
            )
        return rows


class DataFlowEngine:
    """Converts traces into particles and runs breakpoint checks."""

    def __init__(self, breakpoints: Optional[List[Breakpoint]] = None) -> None:
        self.breakpoints: List[Breakpoint] = breakpoints or []
        self.heatmap = PerformanceHeatmap()

    def add_breakpoint(self, service: str, condition: Optional[str] = None) -> Breakpoint:
        bp = Breakpoint(service=service, condition=condition)
        self.breakpoints.append(bp)
        return bp

    def particles_from_trace(self, trace: Trace) -> List[FlowParticle]:
        by_id = {s.span_id: s for s in trace.spans}
        particles: List[FlowParticle] = []
        for span in trace.spans:
            self.heatmap.record(span.service, span.duration_ms, span.status)
            if span.parent_id and span.parent_id in by_id:
                parent = by_id[span.parent_id]
                particles.append(
                    FlowParticle(
                        trace_id=trace.trace_id,
                        from_service=parent.service,
                        to_service=span.service,
                        duration_ms=span.duration_ms,
                        status=span.status,
                    )
                )
        return particles

    def trapped(self, particle: FlowParticle) -> List[Breakpoint]:
        """Return breakpoints that trap this particle."""
        return [bp for bp in self.breakpoints if bp.check(particle)]

    def process(self, traces: List[Trace]) -> Dict[str, object]:
        """Process traces into a full flow snapshot for the viewer."""
        all_particles: List[FlowParticle] = []
        trap_events: List[Dict[str, object]] = []
        for tr in traces:
            for p in self.particles_from_trace(tr):
                all_particles.append(p)
                for bp in self.trapped(p):
                    trap_events.append(
                        {
                            "type": "breakpoint",
                            "service": bp.service,
                            "trace_id": p.trace_id,
                            "hits": bp.hits,
                        }
                    )
        return {
            "particles": [p.to_dict() for p in all_particles],
            "breakpoints": trap_events,
            "heatmap": self.heatmap.summary(),
            "trace_count": len(traces),
        }
