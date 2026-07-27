"""Tests for ripple impact analysis + report engine."""

from __future__ import annotations

import json

import pytest

from devsphere.analysis.report import ReportEngine
from devsphere.analysis.ripple import RippleAnalyzer
from devsphere.core.exceptions import AnalysisError
from devsphere.renderer.ast_parser import CodebaseParser


@pytest.fixture()
def chain_project(tmp_path):
    # a <- b <- c   (c imports b, b imports a)
    (tmp_path / "a.py").write_text("def core():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("import a\n", encoding="utf-8")
    (tmp_path / "c.py").write_text("import b\n", encoding="utf-8")
    return CodebaseParser().parse(tmp_path)


def test_ripple_direct_and_transitive(chain_project):
    analyzer = RippleAnalyzer(chain_project)
    report = analyzer.analyze("a")
    assert any(d.endswith("b.py") for d in report.direct)
    assert any(t.endswith("c.py") for t in report.transitive)
    assert report.blast_radius == 2


def test_ripple_depth_map(chain_project):
    report = RippleAnalyzer(chain_project).analyze("a")
    b = [d for d in report.direct if d.endswith("b.py")][0]
    c = [t for t in report.transitive if t.endswith("c.py")][0]
    assert report.depth_map[b] == 1
    assert report.depth_map[c] == 2


def test_ripple_by_symbol(chain_project):
    report = RippleAnalyzer(chain_project).analyze("core")
    assert report.origin_file.endswith("a.py")


def test_ripple_unknown_target(chain_project):
    with pytest.raises(AnalysisError):
        RippleAnalyzer(chain_project).analyze("does_not_exist")


def test_ripple_scene_highlight(chain_project):
    analyzer = RippleAnalyzer(chain_project)
    report = analyzer.analyze("a")
    hl = analyzer.scene_highlight(report)
    assert hl["origin"].startswith("file::")
    assert hl["blast_radius"] == 2


def test_report_json():
    engine = ReportEngine()
    out = engine.to_json({"a": 1, "b": [1, 2]})
    assert json.loads(out)["a"] == 1


def test_report_html():
    html = ReportEngine("T").to_html({"blast_radius": 3, "nested": {"x": 1}})
    assert "<html" in html and "blast_radius" in html and "nested.x" in html


def test_report_export_json(tmp_path):
    p = ReportEngine().export({"x": 1}, "json", tmp_path / "r.json")
    assert p.exists() and json.loads(p.read_text())["x"] == 1


def test_report_export_html(tmp_path):
    p = ReportEngine().export({"x": 1}, "html", tmp_path / "r.html")
    assert p.exists() and "<html" in p.read_text()


def test_report_export_pdf_fallback(tmp_path):
    # reportlab not installed -> falls back to .html
    p = ReportEngine().export({"x": 1}, "pdf", tmp_path / "r.pdf")
    assert p.exists()


def test_report_unknown_format(tmp_path):
    with pytest.raises(ValueError):
        ReportEngine().export({}, "xml", tmp_path / "r.xml")
