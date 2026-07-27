"""Ripple / blast-radius impact analysis.

Given a target symbol, traces all downstream files that (transitively) import
the file defining it, producing a "blast radius" the viewer illuminates and a
report the engine can export.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Dict, List, Optional, Set

from devsphere.core.exceptions import AnalysisError
from devsphere.renderer.ast_parser import ParseResult


@dataclass
class ImpactReport:
    """Result of a ripple analysis."""

    target: str
    origin_file: str
    direct: List[str] = field(default_factory=list)
    transitive: List[str] = field(default_factory=list)
    depth_map: Dict[str, int] = field(default_factory=dict)

    @property
    def blast_radius(self) -> int:
        return len(self.direct) + len(self.transitive)

    def to_dict(self) -> Dict[str, object]:
        return {
            "target": self.target,
            "origin_file": self.origin_file,
            "blast_radius": self.blast_radius,
            "direct_dependents": self.direct,
            "transitive_dependents": self.transitive,
            "depth_map": self.depth_map,
        }


class RippleAnalyzer:
    """Computes downstream dependents of a symbol or file."""

    def __init__(self, parse_result: ParseResult) -> None:
        self.parse_result = parse_result
        self._reverse = self._build_reverse_graph()

    def _stem_map(self) -> Dict[str, str]:
        m: Dict[str, str] = {}
        for f in self.parse_result.files:
            m.setdefault(PurePosixPath(f.path).stem, f.path)
        return m

    def _build_reverse_graph(self) -> Dict[str, Set[str]]:
        """reverse[X] = set of files that import X."""
        stem_map = self._stem_map()
        reverse: Dict[str, Set[str]] = {f.path: set() for f in self.parse_result.files}
        for f in self.parse_result.files:
            for imp in f.imports:
                target_stem = PurePosixPath(imp.replace(".", "/")).name
                dst = stem_map.get(target_stem)
                if dst and dst != f.path:
                    reverse[dst].add(f.path)
        return reverse

    def _find_origin(self, target: str) -> Optional[str]:
        # target may be a file path or a symbol name
        for f in self.parse_result.files:
            if f.path == target:
                return f.path
        for f in self.parse_result.files:
            for s in f.symbols:
                if s.name == target or any(c.name == target for c in s.children):
                    return f.path
        # try stem
        return self._stem_map().get(target)

    def analyze(self, target: str) -> ImpactReport:
        origin = self._find_origin(target)
        if origin is None:
            raise AnalysisError(f"Could not locate target '{target}' in the codebase")

        direct = sorted(self._reverse.get(origin, set()))
        report = ImpactReport(target=target, origin_file=origin, direct=direct)
        report.depth_map = {origin: 0}
        for d in direct:
            report.depth_map[d] = 1

        # BFS for transitive dependents
        visited: Set[str] = {origin, *direct}
        queue: deque[tuple[str, int]] = deque((d, 1) for d in direct)
        transitive: List[str] = []
        while queue:
            node, depth = queue.popleft()
            for dep in sorted(self._reverse.get(node, set())):
                if dep not in visited:
                    visited.add(dep)
                    transitive.append(dep)
                    report.depth_map[dep] = depth + 1
                    queue.append((dep, depth + 1))
        report.transitive = transitive
        return report

    def scene_highlight(self, report: ImpactReport) -> Dict[str, object]:
        """Return node ids to illuminate for the viewer."""
        return {
            "origin": f"file::{report.origin_file}",
            "highlight": [f"file::{p}" for p in report.direct + report.transitive],
            "blast_radius": report.blast_radius,
        }
