"""LLM backends for the co-pilot.

``LlamaBackend`` uses llama-cpp-python for a local model when available;
``MockBackend`` produces deterministic, useful answers derived from the AST
so the co-pilot is fully testable and works with no model downloaded.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from devsphere.core.exceptions import CopilotError


def _as_list(value: Any) -> Iterable[Any]:
    """Coerce a context value into an iterable (empty when None/not iterable)."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return value
    return [value]


class LLMBackend:
    """Base backend interface."""

    name = "base"

    def generate(self, prompt: str, context: Optional[Dict[str, object]] = None) -> str:
        raise NotImplementedError


class MockBackend(LLMBackend):
    """Deterministic backend that reasons over provided AST context."""

    name = "mock"

    def generate(self, prompt: str, context: Optional[Dict[str, object]] = None) -> str:
        context = context or {}
        symbols: List[str] = [str(s) for s in _as_list(context.get("symbols"))]
        files: List[str] = [str(f) for f in _as_list(context.get("files"))]
        p = prompt.lower()

        if "explain" in p:
            focus = context.get("focus")
            if focus:
                return (
                    f"'{focus}' is a {context.get('focus_kind', 'symbol')} defined in "
                    f"{context.get('focus_file', 'the codebase')}. It participates in "
                    f"{len(symbols)} sibling symbols within its module."
                )
            return "Point at a specific node to get a focused explanation."

        if "database" in p or "db" in p:
            hits = [
                s
                for s in symbols
                if any(k in s.lower() for k in ("db", "sql", "query", "store", "repo", "model"))
            ]
            if hits:
                return "Functions likely touching the database: " + ", ".join(hits[:15])
            return "No obvious database-touching symbols found by name heuristics."

        if "test" in p:
            hits = [s for s in symbols if "test" in s.lower()]
            return "Test symbols: " + (", ".join(hits[:15]) if hits else "none found")

        # Generic answer
        return (
            f"The codebase exposes {len(symbols)} symbols across {len(files)} files. "
            "Ask about the database, tests, or 'explain <symbol>' for detail."
        )


class LlamaBackend(LLMBackend):
    """Local llama.cpp backend (requires llama-cpp-python + a GGUF model)."""

    name = "llama"

    def __init__(self, model_path: str, max_tokens: int = 512, temperature: float = 0.2) -> None:
        self.model_path = model_path
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._llm = None

    def _load(self) -> None:  # pragma: no cover - requires model binary
        if self._llm is not None:
            return
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise CopilotError(
                "llama-cpp-python not installed. Install extras: "
                "pip install 'rooth-dev-sphere[ai]'"
            ) from exc
        self._llm = Llama(model_path=self.model_path, verbose=False)

    def generate(
        self, prompt: str, context: Optional[Dict[str, object]] = None
    ) -> str:  # pragma: no cover
        self._load()
        assert self._llm is not None  # nosec B101 - post-load invariant, not a runtime check
        ctx = ""
        if context and context.get("symbols"):
            ctx = "Symbols: " + ", ".join(list(context["symbols"])[:40]) + "\n\n"  # type: ignore[index]
        out = self._llm(
            f"{ctx}Question: {prompt}\nAnswer:",
            max_tokens=self.max_tokens,
            temperature=self.temperature,
        )
        return out["choices"][0]["text"].strip()


def make_backend(
    backend: str = "mock",
    model_path: Optional[str] = None,
    max_tokens: int = 512,
    temperature: float = 0.2,
) -> LLMBackend:
    """Factory selecting a backend by name."""
    backend = (backend or "mock").lower()
    if backend == "mock":
        return MockBackend()
    if backend in {"llama", "llama-cpp", "local"}:
        if not model_path:
            raise CopilotError("model_path is required for the llama backend")
        return LlamaBackend(model_path, max_tokens=max_tokens, temperature=temperature)
    raise CopilotError(f"Unknown copilot backend: {backend}")
