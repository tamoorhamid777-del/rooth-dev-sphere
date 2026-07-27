"""Tests for the co-pilot pillar."""

from __future__ import annotations

import pytest

from devsphere.copilot.backend import (
    LlamaBackend,
    MockBackend,
    make_backend,
)
from devsphere.copilot.copilot import Copilot, RefactorFinding
from devsphere.core.exceptions import CopilotError
from devsphere.renderer.ast_parser import ASTNode, FileNode, ParseResult


def test_mock_backend_explain():
    out = MockBackend().generate("explain foo", {"focus": "foo", "symbols": ["foo", "bar"]})
    assert "foo" in out


def test_mock_backend_database():
    out = MockBackend().generate("database", {"symbols": ["db_query", "helper"]})
    assert "db_query" in out


def test_mock_backend_generic():
    out = MockBackend().generate("hello", {"symbols": ["a"], "files": ["x.py"]})
    assert "symbols" in out


def test_make_backend_mock():
    assert isinstance(make_backend("mock"), MockBackend)


def test_make_backend_llama_requires_path():
    with pytest.raises(CopilotError):
        make_backend("llama")


def test_make_backend_unknown():
    with pytest.raises(CopilotError):
        make_backend("gpt5")


def test_llama_backend_missing_dep():
    be = LlamaBackend(model_path="/no/model.gguf")
    with pytest.raises(CopilotError):
        be.generate("hi")


def test_copilot_ask_and_explain(parsed):
    cp = Copilot(parsed)
    assert isinstance(cp.ask("what touches the database"), str)
    assert isinstance(cp.explain("Widget"), str)


def test_copilot_query_nodes(parsed):
    cp = Copilot(parsed)
    matches = cp.query_nodes("render")
    assert any("render" in m for m in matches)


def test_detect_god_class():
    methods = [ASTNode(name=f"m{i}", kind="method", lineno=i, end_lineno=i) for i in range(20)]
    cls = ASTNode(name="God", kind="class", lineno=1, end_lineno=500, children=methods)
    pr = ParseResult(
        root=".", files=[FileNode(path="g.py", language="python", lines=500, symbols=[cls])]
    )
    findings = Copilot(pr).detect_refactors()
    assert any(f.kind == "god_class" for f in findings)


def test_detect_circular_dependency(tmp_path):
    (tmp_path / "a.py").write_text("import b\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("import a\n", encoding="utf-8")
    from devsphere.renderer.ast_parser import CodebaseParser

    pr = CodebaseParser().parse(tmp_path)
    findings = Copilot(pr).detect_refactors()
    assert any(f.kind == "circular_dependency" for f in findings)


def test_review_payload(parsed):
    review = Copilot(parsed).review()
    assert "findings" in review
    assert "by_severity" in review
    assert review["backend"] == "mock"


def test_refactor_finding_to_dict():
    f = RefactorFinding(kind="dead_code", severity="low", message="m", locations=["x"])
    assert f.to_dict()["kind"] == "dead_code"


def test_mock_backend_test_query():
    out = MockBackend().generate("show me the tests", {"symbols": ["test_foo", "bar"]})
    assert "test_foo" in out


def test_mock_backend_explain_no_focus():
    out = MockBackend().generate("explain something", {"symbols": ["a"]})
    assert "Point at" in out


def test_mock_backend_database_none():
    out = MockBackend().generate("database", {"symbols": ["plain", "value"]})
    assert "No obvious" in out


def test_detect_dead_code(tmp_path):
    from devsphere.renderer.ast_parser import CodebaseParser

    (tmp_path / "m.py").write_text(
        "def _unused_helper():\n    return 1\n\n\ndef public():\n    return 2\n",
        encoding="utf-8",
    )
    pr = CodebaseParser().parse(tmp_path)
    findings = Copilot(pr).detect_refactors()
    assert any(f.kind == "dead_code" for f in findings)


def test_no_dead_code_when_referenced(tmp_path):
    from devsphere.renderer.ast_parser import CodebaseParser

    (tmp_path / "m.py").write_text(
        "def _helper():\n    return 1\n\n\ndef public():\n    return _helper()\n",
        encoding="utf-8",
    )
    pr = CodebaseParser().parse(tmp_path)
    findings = Copilot(pr).detect_refactors()
    assert not any(f.kind == "dead_code" for f in findings)
