"""Configuration loading for Rooth Dev-Sphere.

Loads per-project ``.devsphere.yml`` with sensible defaults. Config is a
plain dataclass so it is trivially serializable and testable.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from devsphere.core.exceptions import ConfigError

CONFIG_FILENAME = ".devsphere.yml"

DEFAULT_IGNORES: List[str] = [
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    "htmlcov",
]


@dataclass
class RenderConfig:
    """Rendering preferences for the Code City."""

    building_scale: float = 1.0
    max_lod_nodes: int = 5000
    color_by: str = "language"  # language | heat | complexity
    show_bridges: bool = True
    webxr: bool = False


@dataclass
class TelemetryConfig:
    """Telemetry / observability preferences."""

    endpoint: Optional[str] = None
    protocol: str = "otlp"  # otlp | mock
    sample_rate: float = 1.0


@dataclass
class CopilotConfig:
    """AI co-pilot preferences."""

    backend: str = "mock"  # mock | llama
    model_path: Optional[str] = None
    max_tokens: int = 512
    temperature: float = 0.2


@dataclass
class Config:
    """Top-level project configuration."""

    project_name: str = "untitled"
    root: str = "."
    languages: List[str] = field(default_factory=lambda: ["python", "javascript", "typescript"])
    ignores: List[str] = field(default_factory=lambda: list(DEFAULT_IGNORES))
    host: str = "127.0.0.1"
    port: int = 8420
    render: RenderConfig = field(default_factory=RenderConfig)
    telemetry: TelemetryConfig = field(default_factory=TelemetryConfig)
    copilot: CopilotConfig = field(default_factory=CopilotConfig)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        data = dict(data or {})
        render = RenderConfig(**(data.pop("render", {}) or {}))
        telemetry = TelemetryConfig(**(data.pop("telemetry", {}) or {}))
        copilot = CopilotConfig(**(data.pop("copilot", {}) or {}))
        allowed = {
            "project_name",
            "root",
            "languages",
            "ignores",
            "host",
            "port",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ConfigError(f"Unknown config keys: {', '.join(sorted(unknown))}")
        return cls(render=render, telemetry=telemetry, copilot=copilot, **data)


def find_config(start: str | os.PathLike[str] = ".") -> Optional[Path]:
    """Walk up from ``start`` looking for a ``.devsphere.yml`` file."""
    current = Path(start).resolve()
    for candidate in [current, *current.parents]:
        cfg = candidate / CONFIG_FILENAME
        if cfg.is_file():
            return cfg
    return None


def load_config(path: str | os.PathLike[str] | None = None) -> Config:
    """Load configuration.

    If ``path`` points to a file, load it directly. Otherwise treat ``path``
    (or CWD) as a directory and search upward for ``.devsphere.yml``. Falls
    back to defaults when nothing is found.
    """
    cfg_path: Optional[Path]
    if path is not None:
        p = Path(path)
        cfg_path = p if p.is_file() else find_config(p)
    else:
        cfg_path = find_config(".")

    if cfg_path is None:
        return Config()

    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {cfg_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"Config root must be a mapping in {cfg_path}")
    return Config.from_dict(raw)
