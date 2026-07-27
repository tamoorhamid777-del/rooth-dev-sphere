"""Tests for the Code City generator."""

from __future__ import annotations

from devsphere.renderer.code_city import (
    DEFAULT_COLOR,
    LANGUAGE_COLORS,
    CodeCityGenerator,
    generate_scene,
)


def test_generate_basic(parsed):
    scene = CodeCityGenerator().generate(parsed)
    assert scene.node_count == len(parsed.files)
    assert scene.stats["total_files"] == len(parsed.files)
    assert scene.stats["buildings"] == scene.node_count


def test_buildings_have_geometry(parsed):
    scene = CodeCityGenerator().generate(parsed)
    for n in scene.nodes:
        assert n["type"] == "building"
        assert n["height"] >= 1.0
        assert "x" in n and "y" in n and "z" in n
        assert n["color"].startswith("#")


def test_language_colors(parsed):
    scene = CodeCityGenerator().generate(parsed)
    py = [n for n in scene.nodes if n["language"] == "python"][0]
    assert py["color"] == LANGUAGE_COLORS["python"]


def test_heat_coloring(parsed):
    scene = CodeCityGenerator(color_by="heat").generate(parsed)
    assert all(n["color"].startswith("#") for n in scene.nodes)


def test_bridges_from_imports(parsed):
    scene = CodeCityGenerator().generate(parsed)
    # widget.py imports nothing local, util is imported by nobody here,
    # but the edge list must be well-formed
    for e in scene.edges:
        assert e["type"] == "import"
        assert e["source"].startswith("file::")
        assert e["target"].startswith("file::")


def test_no_bridges_when_disabled(parsed):
    scene = CodeCityGenerator(show_bridges=False).generate(parsed)
    assert scene.edges == []


def test_lod_truncation(parsed):
    scene = CodeCityGenerator(max_lod_nodes=1).generate(parsed)
    assert scene.node_count <= 1
    assert scene.stats["lod_truncated"] is True


def test_districts_present(parsed):
    scene = CodeCityGenerator().generate(parsed)
    assert len(scene.districts) >= 1
    assert scene.stats["districts"] == len(scene.districts)


def test_scene_to_dict(parsed):
    scene = generate_scene(parsed)
    d = scene.to_dict()
    assert set(d) >= {"project", "nodes", "edges", "districts", "stats"}


def test_unknown_language_default_color():
    from devsphere.renderer.ast_parser import FileNode, ParseResult

    pr = ParseResult(root=".", files=[FileNode(path="x.vue", language="vue", lines=10)])
    scene = CodeCityGenerator().generate(pr)
    assert scene.nodes[0]["color"] == DEFAULT_COLOR
