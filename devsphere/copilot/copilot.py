"""AST-aware AI co-pilot.

Wraps an LLM backend with programmatic access to the parsed AST graph so it
can answer natural-language queries, explain nodes, and detect architectural
smells (circular deps, god classes, dead code) for autonomous refactoring
proposals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Set, Tuple

from devsphere.copilot.backend import LLMBackend, MockBackend
from devsphere.renderer.ast_parser import ParseResult


@dataclass
class RefactorFinding:
    """An architectural smell detected in the codebase."""

    kind: str  # circular_dependency | god_class | dead_code
    severity: str  # low | medium | high
    message: str
    locations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "message": self.message,
            "locations": self.locations,
        }


class Copilot:
    """AST-aware assistant."""

    GOD_CLASS_METHODS = 15
    GOD_CLASS_LINES = 400

    def __init__(self, parse_result: ParseResult, backend: Optional[LLMBackend] = None) -> None:
        self.parse_result = parse_result
        self.backend = backend or MockBackend()

    # -- context ------------------------------------------------------------
    def _all_symbols(self) -> List[str]:
        names: List[str] = []
        for f in self.parse_result.files:
            for s in f.symbols:
                names.append(s.name)
                names.extend(c.name for c in s.children)
        return names

    def _context(self, focus: Optional[str] = None) -> Dict[str, object]:
        ctx: Dict[str, object] = {
            "symbols": self._all_symbols(),
            "files": [f.path for f in self.parse_result.files],
        }
        if focus:
            for f in self.parse_result.files:
                for s in f.symbols:
                    if s.name == focus:
                        ctx.update({"focus": focus, "focus_kind": s.kind, "focus_file": f.path})
                        return ctx
        return ctx

    # -- public API ---------------------------------------------------------
    def ask(self, question: str) -> str:
        """Answer a natural-language question about the codebase."""
        return self.backend.generate(question, self._context())

    def explain(self, symbol: str) -> str:
        """Explain a specific symbol."""
        return self.backend.generate(f"explain {symbol}", self._context(focus=symbol))

    def query_nodes(self, natural_query: str) -> List[str]:
        """Return file/symbol names matching a natural-language selector."""
        q = natural_query.lower()
        keywords = [w for w in q.replace(",", " ").split() if len(w) > 2]
        matches: List[str] = []
        for f in self.parse_result.files:
            for s in f.symbols:
                hay = f"{s.name} {s.kind}".lower()
                if any(k in hay for k in keywords):
                    matches.append(f"{f.path}::{s.name}")
                # also consider nested symbols (methods within classes)
                for child in s.children:
                    child_hay = f"{child.name} {child.kind}".lower()
                    if any(k in child_hay for k in keywords):
                        matches.append(f"{f.path}::{s.name}.{child.name}")
        return matches

    # -- refactoring detection ---------------------------------------------
    def _build_import_graph(self) -> Dict[str, Set[str]]:
        stem_to_path: Dict[str, str] = {}
        for f in self.parse_result.files:
            stem_to_path.setdefault(PurePosixPath(f.path).stem, f.path)
        graph: Dict[str, Set[str]] = {f.path: set() for f in self.parse_result.files}
        for f in self.parse_result.files:
            for imp in f.imports:
                target_stem = PurePosixPath(imp.replace(".", "/")).name
                dst = stem_to_path.get(target_stem)
                if dst and dst != f.path:
                    graph[f.path].add(dst)
        return graph

    def _find_cycles(self, graph: Dict[str, Set[str]]) -> List[List[str]]:
        cycles: List[List[str]] = []
        seen_pairs: Set[Tuple[str, str]] = set()
        for a, deps in graph.items():
            for b in deps:
                if a in graph.get(b, set()):
                    key = tuple(sorted((a, b)))
                    if key not in seen_pairs:
                        seen_pairs.add(key)  # type: ignore[arg-type]
                        cycles.append([a, b])
        return cycles

    def detect_refactors(self) -> List[RefactorFinding]:
        """Detect circular deps, god classes, and dead code."""
        findings: List[RefactorFinding] = []

        graph = self._build_import_graph()
        for cycle in self._find_cycles(graph):
            findings.append(
                RefactorFinding(
                    kind="circular_dependency",
                    severity="high",
                    message=f"Circular import between {PurePosixPath(cycle[0]).name} and {PurePosixPath(cycle[1]).name}",
                    locations=cycle,
                )
            )

        for f in self.parse_result.files:
            for s in f.symbols:
                if s.kind == "class":
                    methods = [c for c in s.children if c.kind in ("method", "function")]
                    if len(methods) >= self.GOD_CLASS_METHODS or s.size >= self.GOD_CLASS_LINES:
                        findings.append(
                            RefactorFinding(
                                kind="god_class",
                                severity="medium",
                                message=f"Class '{s.name}' is large ({len(methods)} methods, {s.size} lines) — consider splitting.",
                                locations=[f"{f.path}:{s.lineno}"],
                            )
                        )

        # Dead code heuristic: private helpers whose name never appears as a
        # *reference* anywhere in the corpus (i.e. it occurs only at its single
        # definition site). We count raw name occurrences across all source so
        # a helper called elsewhere — even module-internally — is not flagged.
        ref_counts = self._reference_counts()
        for f in self.parse_result.files:
            for s in f.symbols:
                if (
                    s.kind == "function"
                    and s.name.startswith("_")
                    and not s.name.startswith("__")
                    and ref_counts.get(s.name, 0) <= 1
                ):
                    findings.append(
                        RefactorFinding(
                            kind="dead_code",
                            severity="low",
                            message=f"Private function '{s.name}' appears unused.",
                            locations=[f"{f.path}:{s.lineno}"],
                        )
                    )
        return findings

    def _reference_counts(self) -> Dict[str, int]:
        """Count identifier occurrences across all source files.

        Uses cached source when available; otherwise reads each file once.
        A definition contributes one occurrence, so a count > 1 implies the
        symbol is referenced somewhere beyond its definition.
        """
        import re
        from collections import Counter

        counter: Counter[str] = Counter()
        token = re.compile(r"[A-Za-z_]\w*")
        for f in self.parse_result.files:
            try:
                text = Path(f.path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                # Fall back to symbol names if the file is not readable.
                for s in f.symbols:
                    counter[s.name] += 1
                continue
            counter.update(token.findall(text))
        return dict(counter)

    def review(self) -> Dict[str, object]:
        """Full spatial code review payload."""
        findings = self.detect_refactors()
        return {
            "backend": self.backend.name,
            "finding_count": len(findings),
            "findings": [x.to_dict() for x in findings],
            "by_severity": {
                sev: len([x for x in findings if x.severity == sev])
                for sev in ("high", "medium", "low")
            },
        }
