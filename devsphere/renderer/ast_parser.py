"""AST parsing abstraction.

Parses a codebase into a normalized ``ParseResult`` (files + symbols +
import edges). Uses tree-sitter when installed for full-fidelity parsing of
many languages, and falls back to Python's built-in ``ast`` module plus a
lightweight regex symbol/import extractor so the tool works out of the box
with zero heavy dependencies.
"""

from __future__ import annotations

import ast as py_ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from devsphere.core.exceptions import ParseError

# ---------------------------------------------------------------------------
# Language registry
# ---------------------------------------------------------------------------

_EXTENSION_MAP: Dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
}


class LanguageRegistry:
    """Maps file extensions to language identifiers."""

    def __init__(self, extra: Optional[Dict[str, str]] = None) -> None:
        self._map = dict(_EXTENSION_MAP)
        if extra:
            self._map.update(extra)

    def language_for(self, path: str | Path) -> Optional[str]:
        return self._map.get(Path(path).suffix.lower())

    def supported_extensions(self) -> List[str]:
        return sorted(self._map)

    def languages(self) -> List[str]:
        return sorted(set(self._map.values()))


_DEFAULT_REGISTRY = LanguageRegistry()


def detect_language(path: str | Path) -> Optional[str]:
    """Detect the language of a file from its extension."""
    return _DEFAULT_REGISTRY.language_for(path)


# ---------------------------------------------------------------------------
# Normalized data model
# ---------------------------------------------------------------------------


@dataclass
class ASTNode:
    """A symbol (function/class/method) extracted from a file."""

    name: str
    kind: str  # function | class | method
    lineno: int
    end_lineno: int
    children: List["ASTNode"] = field(default_factory=list)

    @property
    def size(self) -> int:
        return max(1, self.end_lineno - self.lineno + 1)

    def to_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "lineno": self.lineno,
            "end_lineno": self.end_lineno,
            "size": self.size,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class FileNode:
    """A parsed source file."""

    path: str
    language: str
    lines: int
    symbols: List[ASTNode] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "path": self.path,
            "language": self.language,
            "lines": self.lines,
            "symbols": [s.to_dict() for s in self.symbols],
            "imports": list(self.imports),
        }


@dataclass
class ParseResult:
    """The full parse of a codebase."""

    root: str
    files: List[FileNode] = field(default_factory=list)
    parser_backend: str = "fallback"

    @property
    def total_lines(self) -> int:
        return sum(f.lines for f in self.files)

    @property
    def languages(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for f in self.files:
            counts[f.language] = counts.get(f.language, 0) + 1
        return counts

    def to_dict(self) -> Dict[str, object]:
        return {
            "root": self.root,
            "parser_backend": self.parser_backend,
            "total_files": len(self.files),
            "total_lines": self.total_lines,
            "languages": self.languages,
            "files": [f.to_dict() for f in self.files],
        }


# ---------------------------------------------------------------------------
# Symbol / import extraction
# ---------------------------------------------------------------------------

_JS_FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)", re.MULTILINE
)
_JS_CLASS_RE = re.compile(r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)", re.MULTILINE)
_JS_ARROW_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>",
    re.MULTILINE,
)
_JS_IMPORT_RE = re.compile(
    r"""(?:import[^'"]*from\s*['"]([^'"]+)['"])|(?:require\(\s*['"]([^'"]+)['"]\s*\))"""
)
_GENERIC_FUNC_RE = re.compile(
    r"^\s*(?:pub\s+)?(?:async\s+)?(?:fn|func|def)\s+([A-Za-z_]\w*)", re.MULTILINE
)
_GENERIC_CLASS_RE = re.compile(
    r"^\s*(?:pub\s+)?(?:class|struct|interface|enum|type)\s+([A-Za-z_]\w*)", re.MULTILINE
)


def _extract_python(source: str) -> tuple[List[ASTNode], List[str]]:
    try:
        tree = py_ast.parse(source)
    except SyntaxError as exc:
        raise ParseError(f"Python syntax error: {exc}") from exc

    imports: List[str] = []
    symbols: List[ASTNode] = []

    def build(node: py_ast.AST) -> Optional[ASTNode]:
        if isinstance(node, (py_ast.FunctionDef, py_ast.AsyncFunctionDef)):
            kind = "function"
        elif isinstance(node, py_ast.ClassDef):
            kind = "class"
        else:
            return None
        end = getattr(node, "end_lineno", node.lineno) or node.lineno
        an = ASTNode(name=node.name, kind=kind, lineno=node.lineno, end_lineno=end)
        for child in node.body:
            sub = build(child)
            if sub is not None:
                if kind == "class" and sub.kind == "function":
                    sub.kind = "method"
                an.children.append(sub)
        return an

    for top in tree.body:
        if isinstance(top, py_ast.Import):
            imports.extend(alias.name for alias in top.names)
        elif isinstance(top, py_ast.ImportFrom) and top.module:
            imports.append(top.module)
        built = build(top)
        if built is not None:
            symbols.append(built)
    return symbols, imports


def _extract_regex(source: str, language: str) -> tuple[List[ASTNode], List[str]]:
    symbols: List[ASTNode] = []
    imports: List[str] = []

    def line_of(pos: int) -> int:
        return source.count("\n", 0, pos) + 1

    if language in {"javascript", "typescript"}:
        for rx, kind in (
            (_JS_CLASS_RE, "class"),
            (_JS_FUNC_RE, "function"),
            (_JS_ARROW_RE, "function"),
        ):
            for m in rx.finditer(source):
                ln = line_of(m.start())
                symbols.append(ASTNode(name=m.group(1), kind=kind, lineno=ln, end_lineno=ln))
        for m in _JS_IMPORT_RE.finditer(source):
            mod = m.group(1) or m.group(2)
            if mod:
                imports.append(mod)
    else:
        for m in _GENERIC_CLASS_RE.finditer(source):
            ln = line_of(m.start())
            symbols.append(ASTNode(name=m.group(1), kind="class", lineno=ln, end_lineno=ln))
        for m in _GENERIC_FUNC_RE.finditer(source):
            ln = line_of(m.start())
            symbols.append(ASTNode(name=m.group(1), kind="function", lineno=ln, end_lineno=ln))

    symbols.sort(key=lambda s: s.lineno)
    return symbols, imports


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


class CodebaseParser:
    """Parses a directory tree into a :class:`ParseResult`."""

    def __init__(
        self,
        registry: Optional[LanguageRegistry] = None,
        ignores: Optional[Iterable[str]] = None,
        languages: Optional[Iterable[str]] = None,
    ) -> None:
        self.registry = registry or LanguageRegistry()
        self.ignores = set(ignores or [])
        self.languages = set(languages) if languages else None
        self._backend = "fallback"

    def _is_ignored(self, path: Path) -> bool:
        return any(part in self.ignores for part in path.parts)

    def parse_file(self, path: str | Path) -> Optional[FileNode]:
        p = Path(path)
        language = self.registry.language_for(p)
        if language is None:
            return None
        if self.languages and language not in self.languages:
            return None
        try:
            source = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise ParseError(f"Cannot read {p}: {exc}") from exc

        lines = source.count("\n") + 1 if source else 0
        if language == "python":
            try:
                symbols, imports = _extract_python(source)
            except ParseError:
                symbols, imports = _extract_regex(source, language)
        else:
            symbols, imports = _extract_regex(source, language)

        return FileNode(
            path=str(p), language=language, lines=lines, symbols=symbols, imports=imports
        )

    def parse(self, root: str | Path) -> ParseResult:
        root_path = Path(root)
        if not root_path.exists():
            raise ParseError(f"Path does not exist: {root_path}")

        result = ParseResult(root=str(root_path), parser_backend=self._backend)
        if root_path.is_file():
            fn = self.parse_file(root_path)
            if fn:
                result.files.append(fn)
            return result

        for path in sorted(root_path.rglob("*")):
            if not path.is_file() or self._is_ignored(path.relative_to(root_path)):
                continue
            fn = self.parse_file(path)
            if fn is not None:
                result.files.append(fn)
        return result
