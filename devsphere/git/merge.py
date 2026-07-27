"""Spatial Git merge-conflict model.

Parses standard Git conflict markers into two translucent "layers" (ours vs
theirs) that the 3D viewer stacks and flashes, then resolves a chosen side
and writes the merged content back to disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal

from devsphere.core.exceptions import GitConflictError

Side = Literal["ours", "theirs", "both"]

_START = "<<<<<<<"
_MID = "======="
_END = ">>>>>>>"


@dataclass
class ConflictBlock:
    """A single conflict hunk."""

    index: int
    ours: List[str]
    theirs: List[str]
    ours_label: str = "HEAD"
    theirs_label: str = "incoming"

    def resolve(self, side: Side) -> List[str]:
        if side == "ours":
            return list(self.ours)
        if side == "theirs":
            return list(self.theirs)
        if side == "both":
            return list(self.ours) + list(self.theirs)
        raise GitConflictError(f"Invalid resolution side: {side}")

    def to_dict(self) -> Dict[str, object]:
        return {
            "index": self.index,
            "ours_label": self.ours_label,
            "theirs_label": self.theirs_label,
            "ours": self.ours,
            "theirs": self.theirs,
        }


@dataclass
class MergeConflictFile:
    """A file containing conflict blocks, modeled as two spatial layers."""

    path: str
    segments: List[object] = field(default_factory=list)  # str (clean) | ConflictBlock
    blocks: List[ConflictBlock] = field(default_factory=list)

    @property
    def has_conflicts(self) -> bool:
        return len(self.blocks) > 0

    def layers(self) -> Dict[str, object]:
        """Return the spatial-layer representation for the viewer."""
        return {
            "path": self.path,
            "conflict_count": len(self.blocks),
            "blocks": [b.to_dict() for b in self.blocks],
        }

    def render(self, side: Side) -> str:
        """Render the resolved file content choosing ``side`` for every block."""
        out: List[str] = []
        for seg in self.segments:
            if isinstance(seg, ConflictBlock):
                out.extend(seg.resolve(side))
            else:
                out.append(str(seg))
        return "\n".join(out)

    def render_per_block(self, choices: Dict[int, Side]) -> str:
        """Render resolving each block by an explicit per-index choice."""
        out: List[str] = []
        for seg in self.segments:
            if isinstance(seg, ConflictBlock):
                side = choices.get(seg.index, "ours")
                out.extend(seg.resolve(side))
            else:
                out.append(str(seg))
        return "\n".join(out)


def parse_conflicts(text: str, path: str = "<memory>") -> MergeConflictFile:
    """Parse conflict markers in ``text`` into a :class:`MergeConflictFile`."""
    lines = text.split("\n")
    mcf = MergeConflictFile(path=path)
    clean: List[str] = []
    i = 0
    idx = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(_START):
            if clean:
                mcf.segments.append("\n".join(clean))
                clean = []
            ours_label = line[len(_START) :].strip() or "HEAD"
            ours: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith(_MID):
                if lines[i].startswith(_END) or lines[i].startswith(_START):
                    raise GitConflictError(f"Malformed conflict in {path}: missing '======='")
                ours.append(lines[i])
                i += 1
            if i >= len(lines):
                raise GitConflictError(f"Malformed conflict in {path}: missing '======='")
            i += 1  # skip =======
            theirs: List[str] = []
            while i < len(lines) and not lines[i].startswith(_END):
                theirs.append(lines[i])
                i += 1
            if i >= len(lines):
                raise GitConflictError(f"Malformed conflict in {path}: missing '>>>>>>>'")
            theirs_label = lines[i][len(_END) :].strip() or "incoming"
            block = ConflictBlock(
                index=idx,
                ours=ours,
                theirs=theirs,
                ours_label=ours_label,
                theirs_label=theirs_label,
            )
            mcf.blocks.append(block)
            mcf.segments.append(block)
            idx += 1
            i += 1
        else:
            clean.append(line)
            i += 1
    if clean:
        mcf.segments.append("\n".join(clean))
    return mcf


def resolve_conflicts(
    path: str | Path,
    side: Side = "ours",
    write: bool = False,
    choices: Dict[int, Side] | None = None,
) -> str:
    """Resolve conflicts in a file on disk. Returns the resolved content."""
    p = Path(path)
    if not p.is_file():
        raise GitConflictError(f"File not found: {p}")
    mcf = parse_conflicts(p.read_text(encoding="utf-8"), path=str(p))
    if not mcf.has_conflicts:
        return p.read_text(encoding="utf-8")
    resolved = mcf.render_per_block(choices) if choices else mcf.render(side)
    if write:
        p.write_text(resolved, encoding="utf-8")
    return resolved
