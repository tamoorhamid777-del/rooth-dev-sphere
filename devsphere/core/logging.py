"""Centralized logging using rich when available."""

from __future__ import annotations

import logging
from typing import Optional

_CONFIGURED = False


def _configure(level: int = logging.INFO) -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    handler: logging.Handler
    try:
        from rich.logging import RichHandler

        handler = RichHandler(rich_tracebacks=True, show_path=False)
        fmt = "%(message)s"
    except Exception:  # pragma: no cover - rich always installed, defensive
        handler = logging.StreamHandler()
        fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=fmt, handlers=[handler])
    _CONFIGURED = True


def get_logger(name: str = "devsphere", level: Optional[int] = None) -> logging.Logger:
    """Return a configured logger."""
    _configure(level if level is not None else logging.INFO)
    logger = logging.getLogger(name)
    if level is not None:
        logger.setLevel(level)
    return logger
