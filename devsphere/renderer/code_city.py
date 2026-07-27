"""Code City generator.

Transforms a :class:`ParseResult` into a serializable 3D scene graph:

* directories  -> districts (grid-packed platforms)
* files        -> buildings (height = lines of code, color = language)
* functions    -> rooms (stacked floors within a building)
* imports      -> luminescent bridges between buildings

The scene is a plain JSON-serializable dict consumed by the Three.js viewer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Dict, List, Optional

from devsphere.renderer.ast_parser import ParseResult

LANGUAGE_COLORS: Dict[str, str] = {
    "python": "#3572A5",
    "javascript": "#F1E05A",
    "typescript": "#3178C6",
    "java": "#B07219",
    "go": "#00ADD8",
    "rust": "#DEA584",
    "c": "#555555",
    "cpp": "#F34B7D",
}
DEFAULT_COLOR = "#9CA3AF"


@dataclass
class Scene:
    """Serializable 3D scene."""

    project: str
    nodes: List[Dict[str, object]] = field(default_factory=list)
    edges: List[Dict[str, object]] = field(default_factory=list)
    districts: List[Dict[str, object]] = field(default_factory=list)
    stats: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "project": self.project,
            "nodes": self.nodes,
            "edges": self.edges,
            "districts": self.districts,
            "stats": self.stats,
        }

    @property
    def node_count(self) -> int:
        return len(self.nodes)


class CodeCityGenerator:
    """Builds a :class:`Scene` from a :class:`ParseResult`."""

    def __init__(
        self,
        building_scale: float = 1.0,
        max_lod_nodes: int = 5000,
        color_by: str = "language",
        show_bridges: bool = True,
        spacing: float = 4.0,
    ) -> None:
        self.building_scale = building_scale
        self.max_lod_nodes = max_lod_nodes
        self.color_by = color_by
        self.show_bridges = show_bridges
        self.spacing = spacing

    def _district_of(self, file_path: str, root: str) -> str:
        try:
            rel = PurePosixPath(PurePosixPath(file_path).as_posix())
            root_p = PurePosixPath(PurePosixPath(root).as_posix())
            rel = rel.relative_to(root_p)
        except ValueError:
            return "."
        parent = rel.parent.as_posix()
        return parent if parent not in ("", ".") else "."

    def _color(self, language: str, lines: int) -> str:
        if self.color_by == "heat":
            # deeper red for larger files
            intensity = min(1.0, lines / 500.0)
            r = int(120 + 135 * intensity)
            return f"#{r:02x}3b3b"
        return LANGUAGE_COLORS.get(language, DEFAULT_COLOR)

    def generate(self, parse_result: ParseResult) -> Scene:
        scene = Scene(project=PurePosixPath(parse_result.root).name or "project")

        # Group files by district
        districts: Dict[str, List] = {}
        for f in parse_result.files:
            d = self._district_of(f.path, parse_result.root)
            districts.setdefault(d, []).append(f)

        # Layout districts on a grid
        district_names = sorted(districts)
        grid = max(1, math.ceil(math.sqrt(len(district_names))))
        district_span = 24.0

        path_to_node: Dict[str, str] = {}
        node_budget = self.max_lod_nodes

        for di, dname in enumerate(district_names):
            dx = (di % grid) * district_span
            dz = (di // grid) * district_span
            files = districts[dname]
            inner = max(1, math.ceil(math.sqrt(len(files))))

            scene.districts.append(
                {
                    "id": f"district::{dname}",
                    "name": dname,
                    "x": dx,
                    "z": dz,
                    "file_count": len(files),
                }
            )

            for fi, f in enumerate(files):
                if node_budget <= 0:
                    break
                node_budget -= 1
                bx = dx + (fi % inner) * self.spacing
                bz = dz + (fi // inner) * self.spacing
                height = max(1.0, math.log2(f.lines + 1) * self.building_scale)
                node_id = f"file::{f.path}"
                path_to_node[f.path] = node_id
                rooms = [
                    {
                        "name": s.name,
                        "kind": s.kind,
                        "lineno": s.lineno,
                        "size": s.size,
                    }
                    for s in f.symbols
                ]
                scene.nodes.append(
                    {
                        "id": node_id,
                        "type": "building",
                        "path": f.path,
                        "district": dname,
                        "language": f.language,
                        "lines": f.lines,
                        "x": round(bx, 3),
                        "y": round(height / 2, 3),
                        "z": round(bz, 3),
                        "height": round(height, 3),
                        "color": self._color(f.language, f.lines),
                        "rooms": rooms,
                        "symbol_count": len(f.symbols),
                    }
                )

        # Bridges from imports (resolve to known files by suffix match)
        if self.show_bridges:
            by_stem: Dict[str, str] = {}
            for f in parse_result.files:
                stem = PurePosixPath(f.path).stem
                by_stem.setdefault(stem, path_to_node.get(f.path, ""))
            seen = set()
            for f in parse_result.files:
                src = path_to_node.get(f.path)
                if not src:
                    continue
                for imp in f.imports:
                    target_stem = PurePosixPath(imp.replace(".", "/")).name
                    dst = by_stem.get(target_stem)
                    if dst and dst != src and (src, dst) not in seen:
                        seen.add((src, dst))
                        scene.edges.append({"source": src, "target": dst, "type": "import"})

        scene.stats = {
            "total_files": len(parse_result.files),
            "total_lines": parse_result.total_lines,
            "languages": parse_result.languages,
            "districts": len(district_names),
            "buildings": len(scene.nodes),
            "bridges": len(scene.edges),
            "lod_truncated": node_budget <= 0,
        }
        return scene


def generate_scene(parse_result: ParseResult, **kwargs: object) -> Scene:
    """Convenience wrapper."""
    gen = CodeCityGenerator(**kwargs)  # type: ignore[arg-type]
    return gen.generate(parse_result)
