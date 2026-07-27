"""Tests for the dev-sphere CLI via Click's test runner."""

from __future__ import annotations

import json

from click.testing import CliRunner

from devsphere import __version__
from devsphere.cli import main


def _run(args, **kw):
    return CliRunner().invoke(main, args, **kw)


def test_version():
    r = _run(["--version"])
    assert r.exit_code == 0
    assert __version__ in r.output


def test_help_lists_groups():
    r = _run(["--help"])
    assert r.exit_code == 0
    for grp in (
        "parse",
        "render",
        "telemetry",
        "analyze",
        "git",
        "copilot",
        "export",
        "config",
        "serve",
        "console",
    ):
        assert grp in r.output


def test_parse(sample_project):
    r = _run(["parse", str(sample_project)])
    assert r.exit_code == 0
    assert "Parsed" in r.output


def test_parse_json(sample_project):
    r = _run(["parse", str(sample_project), "--json"])
    assert r.exit_code == 0
    data = json.loads(r.output)
    assert data["total_files"] >= 1


def test_render(sample_project, tmp_path):
    out = tmp_path / "scene.json"
    r = _run(["render", str(sample_project), "--out", str(out)])
    assert r.exit_code == 0
    assert out.exists()
    scene = json.loads(out.read_text())
    assert "nodes" in scene


def test_render_json_stats(sample_project, tmp_path):
    r = _run(["render", str(sample_project), "--out", str(tmp_path / "s.json"), "--json"])
    assert r.exit_code == 0
    assert json.loads(r.output)["buildings"] >= 1


def test_telemetry_connect_json():
    r = _run(["telemetry", "connect", "--limit", "2", "--json"])
    assert r.exit_code == 0
    assert json.loads(r.output)["trace_count"] == 2


def test_telemetry_connect_human():
    r = _run(["telemetry", "connect", "--limit", "2"])
    assert r.exit_code == 0
    assert "Collected" in r.output


def test_analyze_ripple(sample_project):
    r = _run(["analyze", "ripple", "used_everywhere", "--path", str(sample_project), "--json"])
    assert r.exit_code == 0
    assert "blast_radius" in json.loads(r.output)


def test_analyze_ripple_with_report(sample_project, tmp_path):
    r = _run(
        [
            "analyze",
            "ripple",
            "used_everywhere",
            "--path",
            str(sample_project),
            "--json",
            "--report",
            "json",
            "--out",
            str(tmp_path / "rip"),
        ]
    )
    assert r.exit_code == 0
    assert (tmp_path / "rip.json").exists()


def test_analyze_ripple_unknown(sample_project):
    r = _run(["analyze", "ripple", "zzz_missing", "--path", str(sample_project)])
    assert r.exit_code != 0


def test_git_merge_view(tmp_path):
    f = tmp_path / "c.py"
    f.write_text("<<<<<<< HEAD\na\n=======\nb\n>>>>>>> x\n", encoding="utf-8")
    r = _run(["git", "merge-view", str(f)])
    assert r.exit_code == 0
    assert "conflict" in r.output.lower()


def test_git_merge_resolve(tmp_path):
    f = tmp_path / "c.py"
    f.write_text("<<<<<<< HEAD\na\n=======\nb\n>>>>>>> x\n", encoding="utf-8")
    r = _run(["git", "merge-view", str(f), "--resolve", "theirs", "--write"])
    assert r.exit_code == 0
    assert "<<<<<<<" not in f.read_text()


def test_copilot_ask(sample_project):
    r = _run(
        ["copilot", "ask", "what touches the database", "--path", str(sample_project), "--json"]
    )
    assert r.exit_code == 0
    assert "answer" in json.loads(r.output)


def test_copilot_review(sample_project):
    r = _run(["copilot", "review", "--path", str(sample_project), "--json"])
    assert r.exit_code == 0
    assert "findings" in json.loads(r.output)


def test_export_html(sample_project, tmp_path):
    r = _run(["export", "html", "--path", str(sample_project), "--out", str(tmp_path / "city")])
    assert r.exit_code == 0
    assert (tmp_path / "city.html").exists()


def test_config_show(sample_project):
    r = _run(["config", "--path", str(sample_project)])
    assert r.exit_code == 0
    assert "project_name" in r.output


def test_config_init(tmp_path):
    r = _run(["config", "--init", "--path", str(tmp_path)])
    assert r.exit_code == 0
    assert (tmp_path / ".devsphere.yml").exists()
