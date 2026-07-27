"""Workflow 1 — Spatial Git conflict resolution."""

from devsphere.git.merge import (
    ConflictBlock,
    MergeConflictFile,
    parse_conflicts,
    resolve_conflicts,
)

__all__ = [
    "ConflictBlock",
    "MergeConflictFile",
    "parse_conflicts",
    "resolve_conflicts",
]
