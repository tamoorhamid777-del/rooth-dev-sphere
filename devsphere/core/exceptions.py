"""Exception hierarchy for Rooth Dev-Sphere."""

from __future__ import annotations


class DevSphereError(Exception):
    """Base class for all Rooth Dev-Sphere errors."""


class ConfigError(DevSphereError):
    """Raised when configuration is invalid or cannot be loaded."""


class ParseError(DevSphereError):
    """Raised when a codebase or file cannot be parsed into an AST."""


class RenderError(DevSphereError):
    """Raised when scene generation or rendering fails."""


class TelemetryError(DevSphereError):
    """Raised when a telemetry collector fails."""


class CopilotError(DevSphereError):
    """Raised when the AI co-pilot backend fails."""


class AnalysisError(DevSphereError):
    """Raised when impact analysis fails."""


class GitConflictError(DevSphereError):
    """Raised when git conflict parsing or resolution fails."""
