"""Tests for the web server app and interactive console."""

from __future__ import annotations

import pytest

from devsphere.console import DevSphereConsole


def test_build_app_and_endpoints(parsed):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from devsphere.renderer.code_city import CodeCityGenerator
    from devsphere.web.server import build_app

    scene = CodeCityGenerator().generate(parsed).to_dict()
    app = build_app(scene)
    client = TestClient(app)

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r = client.get("/api/scene")
    assert r.status_code == 200
    assert "nodes" in r.json()

    r = client.get("/")
    assert r.status_code == 200
    assert "Rooth Dev-Sphere" in r.text


def test_post_scene(parsed):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from devsphere.web.server import build_app

    app = build_app()
    client = TestClient(app)
    r = client.post("/api/scene", json={"nodes": [{"id": "x"}]})
    assert r.status_code == 200
    assert r.json()["nodes"] == 1


def test_console_commands(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_parse("")
    out = capsys.readouterr().out
    assert "Parsed" in out

    con.do_show("stats")
    assert "files" in capsys.readouterr().out

    con.do_show("symbols")
    assert capsys.readouterr().out  # some symbols listed

    con.do_use("Widget")
    assert "Focused" in capsys.readouterr().out
    assert con.selected == "Widget"

    con.do_back("")
    assert con.selected is None

    con.do_ask("database")
    assert capsys.readouterr().out

    con.do_review("")
    assert "findings" in capsys.readouterr().out

    con.do_version("")
    assert "0.1.0" in capsys.readouterr().out


def test_console_ripple(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_ripple("used_everywhere")
    assert "Blast radius" in capsys.readouterr().out


def test_console_use_unknown(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_use("nope_symbol")
    assert "not found" in capsys.readouterr().out


def test_console_completion(sample_project):
    con = DevSphereConsole(root=str(sample_project))
    assert "files" in con.complete_show("f", "show f", 0, 0)
    matches = con.complete_use("Wid", "use Wid", 0, 0)
    assert any(m.startswith("Wid") for m in matches)


def test_console_exit(sample_project):
    con = DevSphereConsole(root=str(sample_project))
    assert con.do_exit("") is True
    assert con.emptyline() is False


def test_console_render(sample_project, tmp_path, capsys):
    con = DevSphereConsole(root=str(sample_project))
    out = tmp_path / "scene.json"
    con.do_render(str(out))
    assert "Scene written" in capsys.readouterr().out
    assert out.exists()


def test_console_parse_new_path(sample_project, capsys):
    con = DevSphereConsole(root=".")
    con.do_parse(str(sample_project))
    assert "Parsed" in capsys.readouterr().out


def test_console_show_files_and_bad(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_show("files")
    assert ".py" in capsys.readouterr().out
    con.do_show("garbage")
    assert "usage" in capsys.readouterr().out


def test_console_ripple_no_target(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_ripple("")
    assert "usage" in capsys.readouterr().out


def test_console_ripple_error(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_ripple("no_such_symbol_xyz")
    assert "error" in capsys.readouterr().out


def test_console_use_empty_and_ask_empty(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_use("")
    assert "usage" in capsys.readouterr().out
    con.do_ask("")
    assert "usage" in capsys.readouterr().out


def test_console_default(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.default("bogus")
    assert "Unknown command" in capsys.readouterr().out


def test_console_selected_ripple(sample_project, capsys):
    con = DevSphereConsole(root=str(sample_project))
    con.do_use("used_everywhere")
    capsys.readouterr()
    con.do_ripple("")  # uses selected
    assert "Blast radius" in capsys.readouterr().out
