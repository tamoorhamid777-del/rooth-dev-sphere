"""Tests for core config, datastore, logging, exceptions."""

from __future__ import annotations

from pathlib import Path

import pytest

from devsphere.core.config import Config, find_config, load_config
from devsphere.core.datastore import DataStore
from devsphere.core.exceptions import ConfigError, DevSphereError
from devsphere.core.logging import get_logger


def test_default_config():
    cfg = Config()
    assert cfg.port == 8420
    assert "python" in cfg.languages
    assert cfg.render.building_scale == 1.0


def test_config_roundtrip_yaml():
    cfg = Config(project_name="demo", port=9000)
    text = cfg.to_yaml()
    reload = Config.from_dict(__import__("yaml").safe_load(text))
    assert reload.project_name == "demo"
    assert reload.port == 9000


def test_config_unknown_key():
    with pytest.raises(ConfigError):
        Config.from_dict({"nope": 1})


def test_load_config_file(tmp_path: Path):
    cfg_file = tmp_path / ".devsphere.yml"
    cfg_file.write_text("project_name: myproj\nport: 1234\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.project_name == "myproj"
    assert cfg.port == 1234


def test_load_config_nested(tmp_path: Path):
    cfg_file = tmp_path / ".devsphere.yml"
    cfg_file.write_text(
        "render:\n  building_scale: 2.0\ncopilot:\n  backend: mock\n", encoding="utf-8"
    )
    cfg = load_config(tmp_path)
    assert cfg.render.building_scale == 2.0
    assert cfg.copilot.backend == "mock"


def test_load_config_missing_returns_default(tmp_path: Path):
    cfg = load_config(tmp_path)
    assert cfg.project_name == "untitled"


def test_load_config_invalid_yaml(tmp_path: Path):
    cfg_file = tmp_path / ".devsphere.yml"
    cfg_file.write_text("::: not yaml :::\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(tmp_path)


def test_load_config_non_mapping(tmp_path: Path):
    cfg_file = tmp_path / ".devsphere.yml"
    cfg_file.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(tmp_path)


def test_find_config_walks_up(tmp_path: Path):
    (tmp_path / ".devsphere.yml").write_text("project_name: root\n", encoding="utf-8")
    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    found = find_config(sub)
    assert found is not None and found.name == ".devsphere.yml"


def test_datastore_projects_and_scenes(tmp_path: Path):
    db = DataStore(tmp_path / "meta.db")
    pid = db.upsert_project("proj", str(tmp_path))
    assert db.get_project("proj")["id"] == pid
    # upsert again updates, not duplicates
    pid2 = db.upsert_project("proj", "/new/root")
    assert pid == pid2
    assert db.get_project("proj")["root"] == "/new/root"

    sid = db.save_scene(pid, {"nodes": [{"id": "a"}, {"id": "b"}]})
    assert sid > 0
    latest = db.latest_scene(pid)
    assert latest is not None and len(latest["nodes"]) == 2

    db.save_report(pid, "ripple", {"blast_radius": 3})
    assert len(db.list_projects()) == 1
    db.close()


def test_datastore_memory_context_manager():
    with DataStore(":memory:") as db:
        pid = db.upsert_project("x", ".")
        assert db.latest_scene(pid) is None


def test_logger():
    log = get_logger("devsphere.test")
    assert log.name == "devsphere.test"
    log.info("hello")


def test_exception_hierarchy():
    assert issubclass(ConfigError, DevSphereError)
