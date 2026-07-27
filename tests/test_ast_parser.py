"""Tests for the AST parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from devsphere.core.exceptions import ParseError
from devsphere.renderer.ast_parser import (
    CodebaseParser,
    LanguageRegistry,
    detect_language,
)


def test_detect_language():
    assert detect_language("a.py") == "python"
    assert detect_language("a.ts") == "typescript"
    assert detect_language("a.rs") == "rust"
    assert detect_language("a.unknown") is None


def test_language_registry_extra():
    reg = LanguageRegistry(extra={".vue": "vue"})
    assert reg.language_for("x.vue") == "vue"
    assert "vue" in reg.languages()
    assert ".py" in reg.supported_extensions()


def test_parse_python_symbols(parsed):
    py = [f for f in parsed.files if f.path.endswith("widget.py")][0]
    names = {s.name for s in py.symbols}
    assert "top_level" in names
    assert "Widget" in names
    widget = [s for s in py.symbols if s.name == "Widget"][0]
    method_names = {c.name for c in widget.children}
    assert "render" in method_names
    assert all(c.kind == "method" for c in widget.children)


def test_parse_python_imports(parsed):
    py = [f for f in parsed.files if f.path.endswith("widget.py")][0]
    assert "os" in py.imports
    assert "collections" in py.imports


def test_parse_js_symbols(parsed):
    js = [f for f in parsed.files if f.path.endswith("app.js")][0]
    names = {s.name for s in js.symbols}
    assert "doStuff" in names
    assert "Gadget" in names
    assert "arrow" in names
    assert "util" in "".join(js.imports) or "./util" in js.imports


def test_parse_totals(parsed):
    assert parsed.total_lines > 0
    assert parsed.languages.get("python") == 2
    assert parsed.languages.get("javascript") == 1


def test_parse_missing_path():
    with pytest.raises(ParseError):
        CodebaseParser().parse("/nonexistent/path/xyz")


def test_parse_single_file(sample_project: Path):
    result = CodebaseParser().parse(sample_project / "pkg" / "widget.py")
    assert len(result.files) == 1


def test_parse_ignores(sample_project: Path):
    result = CodebaseParser(ignores={"pkg"}).parse(sample_project)
    assert all("pkg/" not in f.path and not f.path.endswith("widget.py") for f in result.files)


def test_language_filter(sample_project: Path):
    result = CodebaseParser(languages={"python"}).parse(sample_project)
    assert {f.language for f in result.files} == {"python"}


def test_python_syntax_error_falls_back(tmp_path: Path):
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(:\n    pass\n", encoding="utf-8")
    result = CodebaseParser().parse(tmp_path)
    # should not raise; falls back to regex extraction
    assert len(result.files) == 1


def test_to_dict_roundtrip(parsed):
    d = parsed.to_dict()
    assert d["total_files"] == len(parsed.files)
    assert "files" in d and isinstance(d["files"], list)
